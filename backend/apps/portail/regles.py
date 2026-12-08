"""Règles du portail et des intégrations (M24) : clés d'API, webhooks signés, dédoublonnage et fusion du registre des
bénéficiaires, contenu des espaces du portail, paiements en ligne simulés, import et export."""
import csv
import hashlib
import hmac
import io
import ipaddress
import json
import logging
import re
import secrets
import socket
import urllib.error
import urllib.request
from collections import defaultdict
from urllib.parse import urlparse

from django.core.exceptions import ValidationError
from django.core.serializers.json import DjangoJSONEncoder
from django.db import IntegrityError, transaction
from django.db.models import F, OuterRef, Q, Subquery
from django.utils import timezone

from apps.beneficiaires.models import Beneficiaire
from apps.benevoles.models import Benevole
from apps.comptabilite.models import CompteTresorerie, LigneReleve
from apps.consultants.models import Intervenant
from apps.decaissements.models import numero_suivant
from apps.dons import calculs as calculs_dons
from apps.dons.models import Don, Donateur
from apps.financements.models import Financement
from apps.membres import calculs as calculs_membres
from apps.membres.models import Membre, Paiement as PaiementMembre
from apps.notifications.services import notifier
from apps.partenariats.models import Partenaire
from apps.projets.models import Projet
from apps.users.models import Utilisateur

from .models import Abonnement, Consentement, Envoi, Fusion, Identifiant, PaiementEnLigne

P = PaiementEnLigne
journal = logging.getLogger(__name__)


# ─── Clés d'API (M24-01) ──────────────────────────────────────────────────────

def nouvelle_cle():
    return "il_" + secrets.token_urlsafe(32)


def hacher(cle):
    # Clé aléatoire de 256 bits : une empreinte SHA-256 suffit, sans sel ni étirement
    return hashlib.sha256(cle.encode()).hexdigest()


# ─── Webhooks (M24-02) ────────────────────────────────────────────────────────

def signer(secret, corps):
    return hmac.new(secret.encode(), corps, hashlib.sha256).hexdigest()


def adresse_interdite(url):
    """Motif du refus si l'adresse résout vers le serveur ou son réseau (IP privée, de bouclage, lien-local, réservée),
    sinon None. Contrôlée à la saisie de l'abonnement et avant chaque envoi."""
    # shortcut: urllib résout le nom une seconde fois après ce contrôle (rebond DNS possible) ; épingler l'IP contrôlée si ce risque compte
    try:
        adresses = {info[4][0] for info in socket.getaddrinfo(urlparse(url).hostname, None)}
    except (OSError, ValueError):  # nom introuvable ou mal formé
        return "Adresse introuvable : vérifiez le nom du serveur."
    if any(not ipaddress.ip_address(a.split("%")[0]).is_global for a in adresses):  # « %15 » : zone d'une IPv6 lien-local
        return "Adresse refusée : elle vise le réseau interne du serveur (adresse privée, locale ou réservée)."
    return None


class SansRedirection(urllib.request.HTTPRedirectHandler):
    """Une redirection pourrait mener au réseau interne : elle n'est pas suivie, et le code 3xx s'inscrit au journal."""

    def redirect_request(self, *args, **kwargs):
        return None


OUVREUR = urllib.request.build_opener(SansRedirection)


def envoyer(abonnement, evenement, donnees):
    """Un appel signé ; le résultat va au journal. Jamais d'exception : une plateforme en panne, une adresse refusée ou
    un journal indisponible ne bloquent ni la saisie ni les autres abonnements."""
    envoi = Envoi(abonnement=abonnement, evenement=evenement)
    try:
        corps = json.dumps({"evenement": evenement, "date": timezone.now(), "donnees": donnees},
                           cls=DjangoJSONEncoder, ensure_ascii=False).encode()
        envoi.corps = corps.decode()
        motif = adresse_interdite(abonnement.url)
        if motif:
            raise ValueError(motif)
        requete = urllib.request.Request(abonnement.url, data=corps, method="POST", headers={
            "Content-Type": "application/json", "X-Impactlab-Evenement": evenement,
            "X-Impactlab-Signature": "sha256=" + signer(abonnement.secret, corps)})
        with OUVREUR.open(requete, timeout=5) as reponse:
            envoi.code_http = reponse.status
            envoi.reussi = 200 <= reponse.status < 300
    except urllib.error.HTTPError as erreur:  # réponse 3xx (redirection non suivie), 4xx ou 5xx
        envoi.code_http, envoi.erreur = erreur.code, str(erreur.reason)[:300]
    except Exception as erreur:  # adresse refusée ou injoignable, délai dépassé, certificat refusé, données illisibles
        envoi.erreur = str(erreur)[:300] or erreur.__class__.__name__
    try:
        with transaction.atomic():  # point de sauvegarde : un journal en échec ne casse pas la transaction appelante
            envoi.save()
    except Exception:
        journal.exception("Webhook %s (%s) : envoi non inscrit au journal.", abonnement.pk, evenement)
    return envoi


def publier(evenement, donnees):
    """Envoie l'événement aux abonnements actifs qui l'ont choisi, une fois la transaction validée. Jamais d'exception :
    la donnée est déjà enregistrée, et un abonnement en échec n'arrête pas les suivants."""
    # shortcut: envoi synchrone après validation (5 s au plus par abonnement), à confier à une file de tâches si les abonnés se multiplient
    def envoyer_tous():
        for abonnement in Abonnement.objects.filter(actif=True):
            try:
                if evenement in abonnement.evenements:
                    envoyer(abonnement, evenement, donnees)
            except Exception:
                journal.exception("Webhook %s (%s) : envoi interrompu.", abonnement.pk, evenement)
    transaction.on_commit(envoyer_tous, robust=True)  # robust : une erreur de lecture des abonnements est consignée, pas levée


# ─── Registre des bénéficiaires : dédoublonnage, fusion, consentement (M24-03) ─

CRITERES = {"telephone": "Téléphone", "email": "E-mail", "identifiant": "Identifiant"}


def cles(telephone, email, identifiants):
    """Clés de dédoublonnage d'une fiche : téléphone sans indicatif, e-mail en minuscules, identifiants sans espaces."""
    chiffres = re.sub(r"\D", "", telephone or "")
    resultat = [("telephone", chiffres[-10:])] if len(chiffres) >= 8 else []
    if (email or "").strip():
        resultat.append(("email", email.strip().lower()))
    return resultat + [("identifiant", re.sub(r"\s", "", v).upper()) for v in identifiants if v and v.strip()]


def index():
    """Clé de dédoublonnage → numéros des fiches qui la portent."""
    idents = defaultdict(list)
    for beneficiaire, valeur in Identifiant.objects.values_list('beneficiaire', 'valeur'):
        idents[beneficiaire].append(valeur)
    resultat = defaultdict(set)
    for b in Beneficiaire.objects.values('id', 'telephone', 'email'):
        for cle in cles(b['telephone'], b['email'], idents[b['id']]):
            resultat[cle].add(b['id'])
    return resultat


def consenti():
    """Sous-requête : dernière décision de consentement de chaque bénéficiaire (None si jamais recueilli)."""
    return Subquery(Consentement.objects.filter(beneficiaire=OuterRef('pk')).order_by('-date', '-id').values('accorde')[:1])


def fiches(ids):
    """Fiches résumées du registre, avec identifiants et consentement."""
    lignes = {f['id']: {**f, "identifiants": []} for f in Beneficiaire.objects.filter(id__in=ids).annotate(consentement=consenti())
              .values('id', 'nom', 'prenom', 'telephone', 'email', 'localite', 'created_at', 'consentement')}
    for i in Identifiant.objects.filter(beneficiaire__in=lignes).order_by('id'):
        lignes[i.beneficiaire_id]["identifiants"].append({"id": i.id, "nature": i.nature, "valeur": i.valeur})
    return sorted(lignes.values(), key=lambda f: f['id'])


def doublons():
    """Groupes de fiches qui partagent un téléphone, un e-mail ou un identifiant, avec les critères en commun."""
    groupes = defaultdict(list)
    for (critere, _), ids in index().items():
        if len(ids) > 1:
            groupes[frozenset(ids)].append(CRITERES[critere])
    detail = {f['id']: f for f in fiches(set().union(*groupes))}
    return [{"criteres": sorted(set(criteres)), "fiches": [detail[i] for i in sorted(ids)]} for ids, criteres in groupes.items()]


@transaction.atomic
def fusionner(principal, doublon, utilisateur):
    """Rattache à la fiche gardée tout ce qui visait le doublon, complète ses champs vides, puis supprime le doublon.
    Rien n'est changé, et aucune ligne n'est perdue, si : c'est la même fiche ou une ligne du doublon heurte une unicité
    sur la fiche gardée (ValueError qui nomme la ligne) ; une ligne protégée ne peut pas suivre (ProtectedError)."""
    if principal.pk == doublon.pk:
        raise ValueError("Choisissez deux fiches différentes.")
    champs = Beneficiaire._meta.concrete_fields
    copie = {f.name: str(getattr(doublon, f.attname)) for f in champs if getattr(doublon, f.attname) not in (None, '')}
    for f in champs:
        if not getattr(principal, f.attname) and getattr(doublon, f.attname):
            setattr(principal, f.attname, getattr(doublon, f.attname))
    for relation in Beneficiaire._meta.related_objects:
        if relation.many_to_many:
            continue  # Structure.membres passe par MembreStructure, rattaché ci-dessous comme toute clé étrangère
        modele, champ = relation.related_model, relation.field.name
        for ligne in list(modele.objects.filter(**{champ: doublon})):
            try:
                with transaction.atomic():
                    modele.objects.filter(pk=ligne.pk).update(**{champ: principal})
            except IntegrityError:  # même cohorte, même structure, même profil… : la ligne ne peut pas suivre
                raise ValueError(f"Fusion impossible : la fiche gardée a déjà l'équivalent de « {ligne} » ({modele._meta.verbose_name}). "
                                 "Rien n'a été changé : réglez cette ligne en double, puis relancez la fusion.") from None
    principal.save()
    ancien = doublon.pk
    doublon.delete()
    Fusion.objects.create(principal=principal, doublon=copie, par=utilisateur)
    publier("beneficiaire.fusionne", {"id": principal.pk, "fusionne": ancien})
    return principal


# ─── Import et export (M24-06) ────────────────────────────────────────────────

EXPORTS = {
    'beneficiaires': (Beneficiaire, ['id', 'nom', 'prenom', 'genre', 'date_naissance', 'telephone', 'email', 'localite', 'quartier',
                                     'niveau_etudes', 'statut_pro', 'created_at'], {}),
    'membres': (Membre, ['id', 'numero', 'type', 'nom', 'prenom', 'categorie', 'statut', 'email', 'telephone', 'date_adhesion'], {}),
    'projets': (Projet, ['id', 'code', 'intitule', 'phase', 'type_financement', 'date_debut', 'date_fin', 'budget'],
                {'programme_nom': F('programme__nom')}),
    'dons': (Don, ['id', 'numero', 'date', 'forme', 'mode', 'montant', 'statut'],
             {'donateur_nom': F('donateur__nom'), 'projet_code': F('projet__code')}),
}


def lignes(objet, externe=False):
    """Lignes d'un objet principal. Pour une plateforme (externe), seuls les bénéficiaires qui ont consenti au partage."""
    modele, champs, calcules = EXPORTS[objet]
    requete = modele.objects.all()
    if externe and objet == 'beneficiaires':
        requete = requete.annotate(consentement=consenti()).filter(consentement=True)
    return requete.order_by('id').values(*champs, **calcules)


FORMULE = ("=", "+", "-", "@", "\t", "\r")


def _cellule(valeur):
    """Un texte qui commence comme une formule serait exécuté par Excel : l'apostrophe le garde en texte."""
    return "'" + valeur if isinstance(valeur, str) and valeur.startswith(FORMULE) else valeur


def en_csv(objet):
    """CSV séparé par des points-virgules, avec la marque BOM : Excel l'ouvre avec ses accents."""
    _, champs, calcules = EXPORTS[objet]
    tampon = io.StringIO()
    tampon.write("﻿")
    ecrivain = csv.DictWriter(tampon, fieldnames=champs + list(calcules), delimiter=";")
    ecrivain.writeheader()
    ecrivain.writerows({cle: _cellule(valeur) for cle, valeur in ligne.items()} for ligne in lignes(objet))
    return tampon.getvalue()


def _texte(contenu):
    try:
        return contenu.decode("utf-8-sig")
    except UnicodeDecodeError:
        return contenu.decode("cp1252", errors="replace")  # CSV enregistré par Excel sous Windows


OUI = {"oui", "o", "1", "vrai", "true", "yes"}


@transaction.atomic
def importer(contenu, utilisateur):
    """Import CSV des bénéficiaires. Une ligne invalide ou en doublon (téléphone, e-mail ou identifiant déjà dans le
    registre ou plus haut dans le fichier) n'est pas créée ; le rapport dit pourquoi. ValueError si le fichier est illisible."""
    texte = _texte(contenu)
    entete = texte.split("\n", 1)[0]
    lecteur = csv.DictReader(io.StringIO(texte), delimiter=";" if entete.count(";") >= entete.count(",") else ",")
    colonnes = {(c or "").strip().lower() for c in lecteur.fieldnames or []}
    if not {"nom", "prenom", "genre", "telephone"} <= colonnes:
        raise ValueError("Colonnes obligatoires : nom, prenom, genre, telephone (facultatives : email, localite, identifiant, consentement).")
    connues = index()
    rapport, a_creer = {"crees": 0, "doublons": [], "erreurs": []}, []
    for numero, brute in enumerate(lecteur, start=2):
        ligne = {(k or "").strip().lower(): v.strip() for k, v in brute.items() if isinstance(v, str)}
        if not any(ligne.values()):
            continue
        fiche = Beneficiaire(nom=ligne.get("nom", ""), prenom=ligne.get("prenom", ""), genre=ligne.get("genre", "").lower(),
                             telephone=ligne.get("telephone", ""), email=ligne.get("email", ""), localite=ligne.get("localite", ""))
        nom = f"{fiche.nom} {fiche.prenom}".strip()
        try:
            fiche.full_clean()
        except ValidationError as erreur:
            motif = " ".join(f"{champ} : {' '.join(messages)}" for champ, messages in erreur.message_dict.items())
            rapport["erreurs"].append({"ligne": numero, "nom": nom, "motif": motif})
            continue
        identifiant = ligne.get("identifiant", "")[:64]
        cles_ligne = cles(fiche.telephone, fiche.email, [identifiant])
        deja = sorted({x for cle in cles_ligne for x in connues.get(cle, ())}, key=str)
        if deja:
            avec = ", ".join(f"la fiche n° {x}" if isinstance(x, int) else x for x in deja)
            rapport["doublons"].append({"ligne": numero, "nom": nom, "motif": f"Doublon de {avec}."})
            continue
        for cle in cles_ligne:
            connues[cle].add(f"la ligne {numero}")
        a_creer.append((fiche, identifiant, ligne.get("consentement", "").lower() in OUI))
    # Création groupée : pas un webhook par ligne, un seul événement pour tout l'import
    creees = Beneficiaire.objects.bulk_create([fiche for fiche, _, _ in a_creer])
    Identifiant.objects.bulk_create([Identifiant(beneficiaire=f, valeur=i) for f, (_, i, _) in zip(creees, a_creer) if i])
    Consentement.objects.bulk_create([Consentement(beneficiaire=f, accorde=True, source=Consentement.Source.IMPORT, saisi_par=utilisateur)
                                      for f, (_, _, oui) in zip(creees, a_creer) if oui])
    rapport["crees"] = len(creees)
    if creees:
        publier("beneficiaires.importes", {"ids": [f.pk for f in creees]})
    return rapport


# ─── Espaces du portail (M24-04) ──────────────────────────────────────────────

FICHES = {'membre': Membre, 'benevole': Benevole, 'consultant': Intervenant, 'partenaire': Partenaire, 'donateur': Donateur}


def _membre(m):
    jour = timezone.localdate()
    du, paye = calculs_membres.montant_du(m, jour.year), calculs_membres.paye(m, jour.year)
    return {
        "fiche": {"Nom": str(m), "Numéro de membre": m.numero, "Catégorie": m.get_categorie_display(), "Statut": m.get_statut_display(),
                  "Adhésion": m.date_adhesion, "E-mail": m.email, "Téléphone": m.telephone},
        "cotisation": {"annee": jour.year, "du": du, "paye": paye, "reste": max(du - paye, 0), "a_jour": calculs_membres.a_jour(m, jour)},
        "paiements": [{"date": p.date, "nature": p.get_nature_display(), "annee": p.annee, "montant": p.montant,
                       "mode": p.get_mode_display(), "recu": p.numero_recu} for p in m.paiements.all()],
    }


def _benevole(b):
    pointages = b.pointages.order_by('-date', '-id')
    return {
        "fiche": {"Nom": str(b), "Statut": b.get_statut_display(), "Engagement signé le": b.date_engagement,
                  "Charte signée le": b.date_charte, "Compétences": b.competences, "Disponibilités": b.disponibilites},
        "affectations": [{"projet": a.projet.intitule, "activite": a.activite.libelle if a.activite else "", "role": a.role,
                          "debut": a.debut, "fin": a.fin} for a in b.affectations.select_related('projet', 'activite')],
        "heures": float(sum(p.heures for p in pointages)),
        "pointages": [{"date": p.date, "heures": float(p.heures), "description": p.description} for p in pointages[:50]],
    }


def _consultant(i):
    missions = i.missions.select_related('projet').prefetch_related('livrables')
    return {
        "fiche": {"Nom": i.nom, "Statut": i.get_statut_display(), "Expertises": i.expertises,
                  "Attestation CNPS valable jusqu'au": i.cnps_validite},
        "missions": [{"intitule": m.intitule, "projet": m.projet.intitule if m.projet else "", "debut": m.debut, "fin": m.fin,
                      "honoraires": m.honoraires, "statut": m.get_statut_display(),
                      "livrables": [{"libelle": l.libelle, "echeance": l.echeance, "statut": l.get_statut_display(), "remis_le": l.date_remise}
                                    for l in m.livrables.all()]} for m in missions],
    }


def _partenaire(p):
    conventions = p.conventions.exclude(statut='brouillon')
    filtre = Q(conventions_partenaires__in=conventions)
    if p.bailleur_id:
        filtre |= Q(financements__bailleur=p.bailleur_id)
    projets = Projet.objects.filter(filtre).distinct().prefetch_related('activites')
    financements = Financement.objects.filter(bailleur=p.bailleur_id).select_related('projet', 'programme') if p.bailleur_id else []
    return {
        "fiche": {"Nom": f"{p.nom} ({p.sigle})" if p.sigle else p.nom, "Catégorie": p.get_categorie_display(),
                  "Étape du partenariat": p.get_etape_display()},
        "conventions": [{"reference": c.reference, "objet": c.objet, "type": c.get_type_display(), "montant": c.montant,
                         "debut": c.date_debut, "fin": c.date_fin, "statut": c.get_statut_display()} for c in conventions],
        "financements": [{"projet": str(f.projet or f.programme), "prevu": float(f.montant_prevu), "realise": float(f.montant_realise),
                          "taux": float(f.taux_execution), "statut": f.get_statut_display()} for f in financements],
        "projets": [_projet(pr) for pr in projets],
    }


def _projet(pr):
    activites = list(pr.activites.all())
    return {"code": pr.code, "intitule": pr.intitule, "phase": pr.get_phase_display(), "debut": pr.date_debut, "fin": pr.date_fin,
            "budget": pr.budget, "avancement": sum(a.avancement for a in activites) / len(activites) if activites else None,
            "activites": [{"libelle": a.libelle, "statut": a.get_statut_display(), "avancement": a.avancement, "fin": a.date_fin}
                          for a in activites]}


def _donateur(d):
    return {
        "fiche": {"Nom": str(d), "Type": d.get_type_display(), "E-mail": d.email, "Téléphone": d.telephone},
        "dons": [{"numero": x.numero, "date": x.date, "forme": x.get_forme_display(), "montant": x.montant,
                  "projet": x.projet.intitule if x.projet else "", "statut": x.get_statut_display()}
                 for x in d.dons.select_related('projet')],
        # dons orientés : seuls les projets lancés se proposent
        "projets": list(Projet.objects.filter(phase__in=('demarrage', 'execution')).values('id', 'intitule')),
    }


CONTENU = {'membre': _membre, 'benevole': _benevole, 'consultant': _consultant, 'partenaire': _partenaire, 'donateur': _donateur}


def espace(compte):
    """Ce que voit un compte du portail : sa fiche et ses propres données. DoesNotExist si la fiche a disparu."""
    fiche = FICHES[compte.espace].objects.get(pk=compte.fiche)
    return {"espace": compte.espace, "libelle": compte.get_espace_display(), **CONTENU[compte.espace](fiche)}


# ─── Paiements en ligne simulés (M24-05) ──────────────────────────────────────

OBJET_DE = {'membre': P.Objet.COTISATION, 'donateur': P.Objet.DON}
PLAFOND = 2_000_000  # FCFA par paiement en ligne, à confirmer avec le client et l'agrégateur (spec, questions ouvertes)


def payer(compte, operateur, telephone, montant, projet=None):
    """Intention de paiement : référence PL-AAAA-NNN, en attente du retour de l'opérateur. Une cotisation ne dépasse pas
    le reste dû de l'année (ValueError)."""
    objet = OBJET_DE.get(compte.espace)
    if not objet:
        raise ValueError("Le paiement en ligne est ouvert aux espaces membre et donateur.")
    annee = timezone.localdate().year if objet == P.Objet.COTISATION else None
    if annee:
        membre = Membre.objects.filter(pk=compte.fiche).first()
        reste = calculs_membres.montant_du(membre, annee) - calculs_membres.paye(membre, annee) if membre else 0
        if montant > reste:
            raise ValueError(f"Le paiement dépasse le reste dû sur la cotisation {annee} : {max(reste, 0)} FCFA.")
    return P.objects.create(reference=numero_suivant(P, 'reference', 'PL'), compte=compte, objet=objet, operateur=operateur,
                            telephone=telephone, montant=montant, annee=annee, projet=projet if objet == P.Objet.DON else None)


@transaction.atomic
def confirmer(paiement, reussi, reference_operateur):
    """Retour de l'opérateur. Un succès crée la cotisation ou le don (contrôle éthique compris), puis une ligne sur le
    relevé du portefeuille Mobile Money pour le rapprochement. ValueError si le paiement a déjà sa réponse."""
    paiement = P.objects.select_for_update().select_related('compte__utilisateur').get(pk=paiement.pk)
    if paiement.statut != P.Statut.ATTENTE:
        raise ValueError("Ce paiement a déjà reçu la réponse de l'opérateur.")
    paiement.reference_operateur, paiement.confirme_le = reference_operateur[:100], timezone.now()
    if not reussi:
        paiement.statut = P.Statut.ECHOUE
        paiement.save()
        return paiement
    jour, compte = timezone.localdate(), paiement.compte
    libelle = f"Paiement en ligne {paiement.reference} · {paiement.get_operateur_display()} · {reference_operateur}"[:255]
    if paiement.objet == P.Objet.COTISATION:
        paiement.cotisation = PaiementMembre.objects.create(
            membre_id=compte.fiche, nature=PaiementMembre.Nature.COTISATION, annee=paiement.annee, montant=paiement.montant,
            date=jour, mode=PaiementMembre.Mode.MOBILE_MONEY, reference=paiement.reference_operateur)
    else:
        don = Don.objects.create(donateur_id=compte.fiche, date=jour, forme=Don.Forme.FINANCIER, mode=Don.Mode.MOBILE_MONEY,
                                 montant=paiement.montant, projet=paiement.projet, description=libelle, auteur=compte.utilisateur)
        paiement.don = calculs_dons.enregistrer(don, compte.utilisateur)
    # shortcut: le premier portefeuille Mobile Money actif reçoit tous les opérateurs ; un portefeuille par opérateur si les relevés sont séparés
    portefeuille = CompteTresorerie.objects.filter(type=CompteTresorerie.Type.MOBILE, actif=True).first()
    if portefeuille:
        paiement.ligne_releve = LigneReleve.objects.create(compte_tresorerie=portefeuille, date=jour, libelle=libelle, montant=paiement.montant)
    paiement.statut = P.Statut.CONFIRME
    paiement.save()
    notifier(Utilisateur.objects.filter(role='finances', compte_portail__isnull=True), "Paiement en ligne à rapprocher",
             f"{paiement.reference} : {paiement.montant} FCFA ({paiement.get_objet_display().lower()}, {paiement.get_operateur_display()}).",
             lien="/integrations?onglet=paiements")
    publier("paiement.confirme", {"reference": paiement.reference, "objet": paiement.objet, "montant": paiement.montant,
                                  "operateur": paiement.operateur, "date": jour})
    return paiement


def simuler_retour(paiement, reussi=True):
    """Retour simulé de l'agrégateur, en attendant le vrai (voir la spec) : référence d'opérateur fictive."""
    return confirmer(paiement, reussi, f"SIM-{secrets.token_hex(4).upper()}")
