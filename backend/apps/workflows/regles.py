"""Règles du moteur de circuits (M20-02 à M20-08) : version de procédure applicable, étapes selon le montant, droit d'agir
(rôle, délégation ou intérim, escalade après le délai), signature par empreinte SHA-256, retards et indicateurs."""
import hashlib
import json
import re

from django.utils import timezone
from rest_framework.exceptions import PermissionDenied, ValidationError

from apps.ethique.regles import jours_ouvres, nom
from apps.notifications.services import fcfa, notifier, par_role

from .models import Delegation, Demande, Procedure, Validation

ATTENTE, APPROUVEE, REJETEE = Validation.Decision.ATTENTE, Validation.Decision.APPROUVEE, Validation.Decision.REJETEE
EN_COURS = Demande.Statut.EN_COURS
CHAMP = re.compile(r'\{\{\s*(\w+)\s*\}\}')


def lien(demande):
    return f"/procedures/demandes/{demande.id}"


# ─── Manuel versionné (M20-06) ────────────────────────────────────────────────

def procedure_applicable(code, jour):
    """La version en vigueur à cette date : la plus récente déjà entrée en vigueur."""
    if not code:
        return None
    return Procedure.objects.filter(code=code, date_effet__lte=jour).order_by('-date_effet', '-version').first()


def en_vigueur(versions, jour):
    """{code: id de la version en vigueur à cette date} parmi les versions données."""
    actuelles = {}
    for p in sorted(versions, key=lambda p: (p.date_effet, p.version)):
        if p.date_effet <= jour:
            actuelles[p.code] = p.pk
    return actuelles


# ─── Demandes et étapes (M20-02) ──────────────────────────────────────────────

def creer_demande(circuit, demandeur, objet, montant=0, description=''):
    """Crée la demande avec les étapes du circuit qui s'appliquent à son montant, et la version de procédure du jour."""
    if circuit.module:
        raise ValidationError(f"Ce circuit est exécuté par le module « {circuit.module} » : passez par son écran.")
    if not circuit.actif:
        raise ValidationError("Ce circuit est désactivé.")
    etapes = [e for e in circuit.etapes.all() if e.seuil is None or montant > e.seuil]
    if not etapes:
        raise ValidationError("Ce circuit n'a aucune étape pour ce montant : complétez son paramétrage.")
    maintenant = timezone.now().replace(microsecond=0)
    demande = Demande.objects.create(circuit=circuit, procedure=procedure_applicable(circuit.procedure, timezone.localdate()),
                                     objet=objet, montant=montant, description=description, demandeur=demandeur)
    Validation.objects.bulk_create([
        Validation(demande=demande, ordre=i, libelle=e.libelle, role=e.role, delai=e.delai, role_escalade=e.role_escalade,
                   debut=maintenant if i == 1 else None) for i, e in enumerate(etapes, 1)])
    notifier(par_role(etapes[0].role), f"Demande {demande.reference} à valider", objet, lien(demande), sauf=demandeur)
    return demande


def en_cours(demande):
    """L'étape qui attend une décision, ou None si la demande est close."""
    if demande.statut != EN_COURS:
        return None
    return next((v for v in demande.validations.all() if v.decision == ATTENTE), None)


def echeance(v):
    return jours_ouvres(timezone.localdate(v.debut), v.delai) if v.debut else None


def en_retard(v, jour=None):
    return v.decision == ATTENTE and v.debut is not None and (jour or timezone.localdate()) > echeance(v)


def droit(compte, v, jour=None):
    """(autorisé, titulaire remplacé) : le rôle de l'étape, un remplaçant désigné pour ce rôle, ou le rôle d'escalade
    une fois le délai dépassé. La délégation du demandeur ne donne aucun droit sur sa propre demande."""
    jour = jour or timezone.localdate()
    if compte.role == v.role:
        return True, None
    delegation = (Delegation.objects.filter(remplacant=compte, debut__lte=jour, fin__gte=jour, titulaire__role=v.role,
                                            titulaire__is_active=True)
                  .exclude(titulaire_id=v.demande.demandeur_id).select_related('titulaire').first())
    if delegation:
        return True, delegation.titulaire
    return en_retard(v, jour) and compte.role == v.role_escalade, None


def autoriser(demande, compte, v):
    """Le titulaire remplacé (ou None) si ce compte peut décider de l'étape v ; sinon PermissionDenied. Une même personne
    ne signe qu'une étape de la demande, elle-même ou par un remplaçant."""
    if compte.pk == demande.demandeur_id:
        raise PermissionDenied("Le demandeur ne valide pas sa propre demande.")
    autorise, titulaire = droit(compte, v)
    if not autorise:
        raise PermissionDenied(f"Cette étape revient au rôle « {v.get_role_display()} » ou à son remplaçant désigné.")
    signataires = {c for w in demande.validations.all() if w.decision != ATTENTE for c in (w.auteur_id, w.pour_compte_de_id)}
    if compte.pk in signataires or (titulaire and titulaire.pk in signataires):
        raise PermissionDenied("Une même personne ne signe qu'une étape de la demande, elle-même ou par un remplaçant.")
    return titulaire


def peut_decider(demande, compte):
    v = en_cours(demande)
    if v is None:
        return False
    try:
        autoriser(demande, compte, v)
    except PermissionDenied:
        return False
    return True


# ─── Signature simple (M20-04) ────────────────────────────────────────────────

def contenu_signe(v):
    """Le contenu validé, figé en JSON : la demande, son nombre d'étapes, l'étape, la décision, son auteur, sa date,
    l'empreinte précédente et le statut de la demande après la décision. Seule la dernière décision porte le statut réel :
    les précédentes ont été signées quand la demande était encore en cours."""
    d = v.demande
    precedente = (d.validations.filter(ordre__lt=v.ordre).exclude(empreinte='').order_by('-ordre')
                  .values_list('empreinte', flat=True).first() or '')
    derniere = not d.validations.filter(ordre__gt=v.ordre).exclude(decision=ATTENTE).exists()
    return json.dumps({
        'demande': d.reference, 'circuit': d.circuit.code, 'objet': d.objet, 'montant': d.montant, 'description': d.description,
        'procedure': f"{d.procedure.code} v{d.procedure.version}" if d.procedure else None,
        'etapes': d.validations.count(), 'statut': d.statut if derniere else EN_COURS,
        'etape': v.ordre, 'libelle': v.libelle, 'decision': v.decision, 'commentaire': v.commentaire,
        'auteur': v.auteur_id, 'pour_compte_de': v.pour_compte_de_id, 'date': v.date.isoformat(), 'precedente': precedente,
    }, sort_keys=True, ensure_ascii=False)


def empreinte(v):
    return hashlib.sha256(contenu_signe(v).encode()).hexdigest()


def signature_intacte(v):
    """Une étape en attente n'a pas d'empreinte ; une décision prise sans empreinte, ou dont le contenu a changé, est altérée."""
    if v.decision == ATTENTE:
        return not v.empreinte
    return bool(v.empreinte and v.date) and v.empreinte == empreinte(v)


def decider(demande, compte, decision, commentaire='', etape=None):
    """Approuve ou rejette l'étape visée par l'écran (son ordre), si elle est toujours en cours ; signe la décision, puis
    ouvre l'étape suivante ou clôt la demande."""
    v = en_cours(demande)
    if v is None:
        raise ValidationError("Cette demande est close.")
    if str(etape) != str(v.ordre):  # ordre reçu en nombre ou en texte ; un second clic vise une étape déjà décidée
        raise ValidationError("L'étape visée n'est plus l'étape en cours : rechargez la demande.")
    titulaire = autoriser(demande, compte, v)
    if decision == REJETEE and not commentaire:
        raise ValidationError("Dites pourquoi la demande est rejetée.")
    v.decision, v.auteur, v.pour_compte_de, v.commentaire = decision, compte, titulaire, commentaire
    v.date = timezone.now().replace(microsecond=0)
    suivante = None if decision == REJETEE else next((e for e in demande.validations.all() if e.ordre > v.ordre), None)
    if suivante is None:  # le statut de clôture entre dans l'empreinte de cette dernière décision
        demande.statut, demande.cloturee_le = (REJETEE if decision == REJETEE else APPROUVEE), v.date
    v.demande = demande  # l'empreinte lit le statut posé ci-dessus, pas encore enregistré
    v.empreinte = empreinte(v)
    v.save()
    if suivante:
        suivante.debut = v.date
        suivante.save(update_fields=['debut'])
        notifier(par_role(suivante.role), f"Demande {demande.reference} à valider", demande.objet, lien(demande), sauf=compte)
    else:
        demande.save(update_fields=['statut', 'cloturee_le'])
        notifier([demande.demandeur], f"Demande {demande.reference} {demande.get_statut_display().lower()}",
                 commentaire or demande.objet, lien(demande))
    return v


# ─── Escalade, modèles, indicateurs ───────────────────────────────────────────

def escalader(jour=None):
    """Prévient une fois le rôle d'escalade de chaque étape en retard (commande escalader_circuits, à lancer chaque jour)."""
    jour, nombre = jour or timezone.localdate(), 0
    for v in Validation.objects.filter(decision=ATTENTE, debut__isnull=False, escalade_le__isnull=True,
                                       demande__statut=EN_COURS).select_related('demande'):
        if en_retard(v, jour):
            notifier(par_role(v.role_escalade), f"Demande {v.demande.reference} en retard",
                     f"L'étape « {v.libelle} » a dépassé son délai de {v.delai} jours ouvrés.", lien(v.demande))
            v.escalade_le = timezone.now()
            v.save(update_fields=['escalade_le'])
            nombre += 1
    return nombre


def champs(corps):
    """Les champs à remplir d'un modèle, dans l'ordre, sans doublon."""
    return list(dict.fromkeys(CHAMP.findall(corps)))


def valeurs_demande(d):
    """Ce que la plateforme sait déjà d'une demande, pour pré-remplir un modèle."""
    valeurs = {'reference': d.reference, 'objet': d.objet, 'montant': fcfa(d.montant), 'description': d.description,
               'demandeur': nom(d.demandeur), 'date': timezone.localdate(d.created_at).strftime('%d/%m/%Y'),
               'circuit': d.circuit.libelle, 'statut': d.get_statut_display(),
               'procedure': f"{d.procedure.titre} (version {d.procedure.version})" if d.procedure else ''}
    for v in d.validations.all():
        if v.auteur_id:
            valeurs[f'signataire_{v.ordre}'] = f"{nom(v.auteur)}, le {timezone.localtime(v.date):%d/%m/%Y à %H:%M}"
    return valeurs


def indicateurs(circuits, jour=None):
    """Par circuit du moteur : demandes, en cours, délai moyen de traitement (jours), rejets et dossiers bloqués."""
    jour, lignes = jour or timezone.localdate(), []
    for c in circuits:
        demandes = list(c.demandes.all())
        delais = [(d.cloturee_le - d.created_at).total_seconds() / 86400 for d in demandes if d.cloturee_le]
        lignes.append({
            'circuit': c.id, 'libelle': c.libelle, 'demandes': len(demandes),
            'en_cours': sum(d.statut == EN_COURS for d in demandes),
            'delai_moyen': round(sum(delais) / len(delais), 1) if delais else None,
            'rejets': sum(d.statut == Demande.Statut.REJETEE for d in demandes),
            'bloquees': sum(1 for d in demandes if (v := en_cours(d)) and en_retard(v, jour)),
        })
    return lignes
