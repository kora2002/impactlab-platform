"""Règles du module Logistique (M19) : registre du courrier, droits sur les archives et durées de conservation, frais de
mission au barème et visa d'accueil, soldes de stock."""
import codecs
import html
import os
import re
import zipfile
import zlib
from datetime import date

from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import F, Q, Sum
from django.db.models.functions import Coalesce
from rest_framework.exceptions import ValidationError

from apps.comptabilite.models import Mission
from apps.decaissements.models import numero_suivant
from apps.notifications.services import notifier

from .models import Archive, Article, Courrier, FraisMission, Mouvement, Rubrique

SECRETARIAT = ('direction', 'finances')  # courrier, plan de classement, barème, stocks, biens et ressources
ENCADREMENT = ('direction', 'responsable', 'merl', 'finances')
TEXTE_MAX = 200_000  # caractères gardés pour la recherche plein texte
XML_MAX = 20 * 1024 * 1024  # au-delà, le texte d'un .docx n'est pas lu : un fichier très compressé saturerait la mémoire
C, A = Courrier.Statut, Archive.Acces


def nom(compte):
    return (compte.get_full_name() or compte.username) if compte else ''


def du_secretariat(compte):
    return compte.role in SECRETARIAT


def _texte(donnees, cle):
    return str(donnees.get(cle) or '').strip()


# ─── Courrier (M19-01) ────────────────────────────────────────────────────────

def courriers_visibles(compte):
    """Le secrétariat (Direction, Finances) tient tout le registre ; chacun voit les courriers qui lui sont imputés."""
    courriers = Courrier.objects.select_related('impute_a', 'traite_par', 'enregistre_par', 'en_reponse_a')
    return courriers if du_secretariat(compte) else courriers.filter(impute_a=compte)


def en_retard(courrier, jour=None):
    return bool(courrier.sens == Courrier.Sens.ARRIVEE and courrier.statut != C.TRAITE and courrier.echeance
                and (jour or date.today()) > courrier.echeance)


@transaction.atomic
def enregistrer(serializer, compte):
    """Numéro chronologique de l'année à l'enregistrement ; un départ qui répond à une arrivée la marque traitée."""
    depart = serializer.validated_data['sens'] == Courrier.Sens.DEPART
    courrier = serializer.save(numero=numero_suivant(Courrier, 'numero', 'CD' if depart else 'CA'), enregistre_par=compte,
                               statut=C.TRAITE if depart else C.ENREGISTRE)
    repondre(courrier, compte)
    return courrier


def repondre(depart, compte):
    """Le départ marque traitée l'arrivée à laquelle il répond, qu'il y soit relié à l'enregistrement ou après coup."""
    arrivee = depart.en_reponse_a
    if arrivee and arrivee.statut != C.TRAITE:
        arrivee.statut, arrivee.traite_le, arrivee.traite_par = C.TRAITE, date.today(), compte
        arrivee.suite = f"Réponse envoyée : {depart.numero}"
        arrivee.save()


def _exiger_arrivee_ouverte(courrier):
    if courrier.sens != Courrier.Sens.ARRIVEE:
        raise ValidationError("Seul un courrier arrivé s'impute et se traite.")
    if courrier.statut == C.TRAITE:
        raise ValidationError("Ce courrier est déjà traité.")


def imputer(courrier, compte, donnees):
    if not du_secretariat(compte):
        raise ValidationError("L'imputation revient à la Direction ou au secrétariat.")
    _exiger_arrivee_ouverte(courrier)
    choisi = str(donnees.get('impute_a') or '')
    destinataire = choisi.isdigit() and get_user_model().objects.filter(pk=choisi, is_active=True).first()
    if not destinataire:
        raise ValidationError("Choisissez la personne chargée du traitement.")
    echeance = donnees.get('echeance') or None
    try:
        echeance = echeance and date.fromisoformat(str(echeance))
    except ValueError:
        raise ValidationError("Indiquez l'échéance au format AAAA-MM-JJ.")
    if echeance and echeance < courrier.date:
        raise ValidationError("L'échéance ne peut pas précéder la réception du courrier.")
    courrier.impute_a, courrier.instructions, courrier.echeance = destinataire, _texte(donnees, 'instructions'), echeance
    courrier.statut, courrier.impute_le = C.IMPUTE, date.today()
    courrier.save()
    notifier([destinataire], f"Courrier {courrier.numero} à traiter", f"{courrier.correspondant} : {courrier.objet}",
             lien=f"/logistique/courriers/{courrier.pk}", sauf=compte)
    return f"Courrier imputé à {nom(destinataire)}"


def traiter(courrier, compte, donnees):
    if not (du_secretariat(compte) or courrier.impute_a_id == compte.pk):
        raise ValidationError("Seule la personne chargée du courrier, ou le secrétariat, le marque traité.")
    _exiger_arrivee_ouverte(courrier)
    suite = _texte(donnees, 'suite')
    if not suite:
        raise ValidationError("Indiquez la suite donnée au courrier.")
    courrier.suite, courrier.statut, courrier.traite_le, courrier.traite_par = suite, C.TRAITE, date.today(), compte
    courrier.save()
    return "Courrier traité"


ACTIONS_COURRIER = {'imputer': imputer, 'traiter': traiter}


# ─── Archives (M19-03) ────────────────────────────────────────────────────────

def archives_visibles(compte):
    """Tout le personnel : documents internes ; l'encadrement : aussi les restreints ; la Direction : tout.
    Le déposant voit toujours ses propres documents."""
    archives = Archive.objects.select_related('rubrique', 'depose_par').prefetch_related('versions__deposee_par')
    if compte.role == 'direction':
        return archives
    niveaux = [A.INTERNE, A.RESTREINT] if compte.role in ENCADREMENT else [A.INTERNE]
    return archives.filter(Q(acces__in=niveaux) | Q(depose_par=compte))


def peut_modifier(archive, compte):
    return du_secretariat(compte) or archive.depose_par_id == compte.pk


def rechercher(archives, requete):
    """Recherche plein texte : chaque mot doit figurer dans les métadonnées ou dans le texte du document."""
    for mot in str(requete or '').split():
        archives = archives.filter(Q(titre__icontains=mot) | Q(reference__icontains=mot) | Q(mots_cles__icontains=mot)
                                   | Q(description__icontains=mot) | Q(auteur__icontains=mot) | Q(texte__icontains=mot)
                                   | Q(rubrique__intitule__icontains=mot))
    return archives


def fin_conservation(archive):
    debut = archive.date_document
    annee = debut.year + archive.rubrique.duree
    if annee > date.max.year:  # terme au-delà du calendrier (durée saisie avant la borne de 200 ans) : jamais échu
        return date.max
    try:
        return debut.replace(year=annee)
    except ValueError:  # 29 février
        return debut.replace(year=annee, day=28)


def eliminable(archive, jour=None):
    """Une archive ne s'élimine qu'une fois sa durée de conservation écoulée, et si sa rubrique prévoit la destruction."""
    return archive.rubrique.sort_final == Rubrique.Sort.DETRUIRE and (jour or date.today()) > fin_conservation(archive)


def extraire_texte(fichier):
    """Texte d'un fichier texte ou Word (.docx) pour la recherche ; rien pour les autres formats (PDF, images). Un fichier
    illisible ou démesuré se dépose quand même, sans texte."""
    extension, texte = os.path.splitext(fichier.name)[1].lower(), ''
    try:
        fichier.seek(0)
        if extension in ('.txt', '.csv', '.md'):
            brut = fichier.read()
            utf16 = brut[:2] in (codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE)
            texte = brut.decode('utf-16' if utf16 else 'utf-8', errors='ignore')
        elif extension == '.docx':
            with zipfile.ZipFile(fichier) as docx:
                # la lecture s'arrête à la taille annoncée (au-delà, CRC faux et BadZipFile) : ce contrôle borne la mémoire
                if docx.getinfo('word/document.xml').file_size <= XML_MAX:
                    xml = docx.read('word/document.xml').decode('utf-8', errors='ignore')
                    # un mot peut être coupé entre deux segments : on retire les balises sans insérer d'espace, sauf en fin de paragraphe
                    brut = re.sub(r'<[^>]+>', '', xml.replace('</w:p>', ' '))
                    texte = re.sub(r'\s+', ' ', html.unescape(brut)).strip()
    except (zipfile.BadZipFile, zlib.error, KeyError, OSError):
        pass
    finally:
        fichier.seek(0)
    return texte.replace('\x00', '')[:TEXTE_MAX]  # PostgreSQL refuse l'octet nul dans un texte


# ─── Missions (M19-06) ────────────────────────────────────────────────────────

def frais(debut, fin, indemnite_jour, hebergement_nuit, transport=0, autres_frais=0):
    """Frais au barème : jours comptés départ et retour inclus, une nuit de moins que de jours."""
    jours = (fin - debut).days + 1
    nuits = jours - 1
    indemnites, hebergement = jours * indemnite_jour, nuits * hebergement_nuit
    return {'jours': jours, 'nuits': nuits, 'indemnites': indemnites, 'hebergement': hebergement,
            'transport': transport, 'autres_frais': autres_frais,
            'total': indemnites + hebergement + transport + autres_frais}


def frais_de(fm):
    m = fm.mission
    return frais(m.debut, m.fin, fm.indemnite_jour, fm.hebergement_nuit, fm.transport, fm.autres_frais)


def missions_visibles(compte):
    """Même règle que la comptabilité : chacun ses missions ; la Direction et les Finances toutes."""
    missions = Mission.objects.select_related('missionnaire', 'projet', 'ligne', 'approuve_par', 'compte_avance', 'frais__visa_par')
    return missions if du_secretariat(compte) else missions.filter(missionnaire=compte)


@transaction.atomic
def demander_mission(mission_serializer, bareme, demande, compte):
    """Crée la mission de la comptabilité avec l'avance au barème (ou moins), puis la fiche des frais."""
    d = mission_serializer.validated_data
    detail = frais(d['debut'], d['fin'], bareme.indemnite_jour, bareme.hebergement_nuit, demande['transport'], demande['autres_frais'])
    avance = demande.get('avance')
    if avance is None:
        avance = detail['total']
    elif avance > detail['total']:
        raise ValidationError({'avance': f"L'avance ne peut pas dépasser les frais au barème ({detail['total']:,} FCFA).".replace(',', ' ')})
    mission = mission_serializer.save(missionnaire=compte, avance=avance)
    FraisMission.objects.create(mission=mission, zone=bareme.zone, indemnite_jour=bareme.indemnite_jour,
                                hebergement_nuit=bareme.hebergement_nuit, transport=demande['transport'],
                                autres_frais=demande['autres_frais'], structure_accueil=demande.get('structure_accueil', ''))
    return mission


def viser(fm, compte, donnees, fichier):
    """Visa de la structure d'accueil, noté par le missionnaire ou le secrétariat, daté pendant la mission."""
    m, S = fm.mission, Mission.Statut
    if m.statut in (S.SOUMISE, S.REJETEE):
        raise ValidationError("Le visa d'accueil se note une fois la mission approuvée.")
    if m.statut == S.REGULARISEE:
        raise ValidationError("La mission est régularisée : son dossier est clos.")
    structure, signataire = _texte(donnees, 'structure_accueil') or fm.structure_accueil, _texte(donnees, 'visa_nom')
    if not structure or not signataire:
        raise ValidationError("Indiquez la structure d'accueil et le nom de la personne qui a visé l'ordre de mission.")
    try:
        jour = date.fromisoformat(_texte(donnees, 'visa_date'))
    except ValueError:
        raise ValidationError("Indiquez la date du visa au format AAAA-MM-JJ.")
    if not m.debut <= jour <= m.fin:
        raise ValidationError(f"Le visa se date pendant la mission, du {m.debut:%d/%m/%Y} au {m.fin:%d/%m/%Y}.")
    fm.structure_accueil, fm.visa_nom, fm.visa_date, fm.visa_par = structure[:200], signataire[:200], jour, compte
    fm.visa_observations = _texte(donnees, 'visa_observations')
    if fichier:
        fm.visa_fichier.delete(save=False)
        fm.visa_fichier = fichier
    fm.save()


def fonction(compte):
    """Poste du dernier contrat de l'agent lié au compte (module Personnel), pour l'ordre de mission."""
    agent = getattr(compte, 'agent', None)
    contrat = agent and agent.contrats.order_by('-debut').first()
    return contrat.poste if contrat else ''


# ─── Stocks (M19-04) ──────────────────────────────────────────────────────────

def articles():
    """Les fiches de stock avec leurs entrées, sorties et solde."""
    entrees = Coalesce(Sum('mouvements__quantite', filter=Q(mouvements__sens=Mouvement.Sens.ENTREE)), 0)
    sorties = Coalesce(Sum('mouvements__quantite', filter=Q(mouvements__sens=Mouvement.Sens.SORTIE)), 0)
    return Article.objects.annotate(entrees=entrees, sorties=sorties).annotate(solde=F('entrees') - F('sorties'))


@transaction.atomic
def mouvementer(serializer, compte):
    """Une sortie ne dépasse jamais le solde ; elle reçoit un numéro de bon de sortie. Passer sous le seuil prévient le
    secrétariat."""
    d = serializer.validated_data
    article = Article.objects.select_for_update().get(pk=d['article'].pk)  # deux sorties simultanées ne vident pas deux fois
    solde = articles().get(pk=article.pk).solde
    sortie = d['sens'] == Mouvement.Sens.SORTIE
    if sortie and d['quantite'] > solde:
        raise ValidationError({'quantite': f"Stock insuffisant : {solde} {article.unite} disponible(s)."})
    mouvement = serializer.save(auteur=compte, numero=numero_suivant(Mouvement, 'numero', 'BS') if sortie else '')
    reste = solde - d['quantite'] if sortie else solde + d['quantite']
    if sortie and reste <= article.seuil < solde:
        notifier(get_user_model().objects.filter(role__in=SECRETARIAT), f"Stock bas : {article.designation}",
                 f"Il reste {reste} {article.unite} (seuil d'alerte : {article.seuil}).", lien="/logistique?onglet=stocks",
                 sauf=compte)
    return mouvement
