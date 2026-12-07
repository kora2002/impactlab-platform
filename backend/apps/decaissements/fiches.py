"""Fiche de suivi et de justification des dépenses (CDC trésorerie §8.5).

Le bénéficiaire y détaille les dépenses du décaissement initial, demande un complément
lorsque le montant ne suffit pas, déclare le retour du reliquat non utilisé ; la
trésorerie confirme le retour, ce qui propose l'écriture de crédit du compte, puis
clôture la fiche. La clôture est refusée tant qu'un reliquat subsiste, sauf dérogation
motivée de la Direction.
"""
from datetime import date

from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from apps.comptabilite.models import CompteTresorerie, Ecriture, LigneEcriture, Schema
from apps.comptabilite.regles import exercice_de
from apps.notifications.models import Notification
from apps.notifications.services import fcfa, notifier, par_role

from .models import Complement, FicheDepense, LigneBesoin, LigneDepense, Requisition, RetourMonnaie

S = FicheDepense.Statut
FINANCES, DIRECTION = 'finances', 'direction'
GERANTS = (FINANCES, DIRECTION)
EDITION = (S.A_RENSEIGNER, S.A_REGULARISER)


def _exiger(condition, message):
    if not condition:
        raise ValidationError(message)


def _entier(valeur, quoi):
    try:
        return int(str(valeur).replace(' ', ''))
    except (TypeError, ValueError):
        raise ValidationError(f"Indiquez {quoi} en FCFA, sans décimales.")


def _date(valeur, defaut):
    if not valeur:
        return defaut
    if isinstance(valeur, date):
        return valeur
    try:
        return date.fromisoformat(str(valeur))
    except ValueError:
        raise ValidationError("Indiquez la date au format AAAA-MM-JJ.")


def _paye(requisition):
    """Montant effectivement décaissé pour une demande : son ordre de paiement exécuté, sinon rien."""
    paiement = getattr(requisition, 'paiement', None)
    return paiement.montant if paiement is not None and paiement.date_execution else 0


# ─── Calculs du récapitulatif ─────────────────────────────────────────────────

def cumul_decaisse(fiche):
    """Décaissement initial et compléments effectivement payés (CDC §8.5.d)."""
    return _paye(fiche.requisition) + sum(_paye(complement.requisition)
                                          for complement in fiche.complements.select_related('requisition__paiement'))


def resume(fiche):
    depenses = sum(ligne.montant for ligne in fiche.lignes.all())
    decaisse = cumul_decaisse(fiche)
    retours = list(fiche.retours.all())
    confirmes = sum(r.montant for r in retours if r.statut == RetourMonnaie.Statut.CONFIRME)
    en_attente = sum(r.montant for r in retours if r.statut == RetourMonnaie.Statut.DECLARE)
    solde = decaisse - depenses
    reliquat = solde - confirmes
    return {
        'decaisse': decaisse, 'depenses_justifiees': depenses, 'solde_non_utilise': solde,
        'retours_confirmes': confirmes, 'retours_en_attente': en_attente,
        'reliquat': reliquat, 'reste_a_declarer': max(reliquat - en_attente, 0),
    }


# ─── Ce que la personne peut faire ────────────────────────────────────────────

def actions(fiche, utilisateur):
    """Actions ouvertes sur la fiche, pour l'affichage des boutons ; le serveur les revérifie."""
    if fiche.statut == S.CLOTUREE:
        return []
    gerant = utilisateur.role in GERANTS
    beneficiaire = fiche.beneficiaire_id == utilisateur.pk
    peut_ecrire = fiche.statut in EDITION and (beneficiaire or gerant)
    liste = []
    if peut_ecrire:
        liste.append('renseigner')
        if beneficiaire and fiche.lignes.exists():
            liste.append('soumettre')
    if fiche.statut == S.SOUMISE and gerant:
        liste.append('verifier')
    if beneficiaire or gerant:
        liste += ['complement', 'retour']
    if fiche.statut in (S.EN_VERIFICATION, S.A_REGULARISER) and gerant:
        liste.append('cloturer')
    return liste


def _exiger_action(fiche, utilisateur, action):
    if action not in actions(fiche, utilisateur):
        raise ValidationError("Cette action n'est pas possible pour vous à cette étape de la fiche.")


def peut_voir(fiche, utilisateur):
    return (utilisateur.role in GERANTS or fiche.beneficiaire_id == utilisateur.pk
            or fiche.requisition.demandeur_id == utilisateur.pk)


# ─── Création et lignes de dépense ────────────────────────────────────────────

@transaction.atomic
def creer(requisition, utilisateur, donnees):
    """Ouvre la fiche d'un décaissement payé ; une seule fiche par demande."""
    if FicheDepense.objects.filter(requisition=requisition).exists():
        raise ValidationError("Cette demande a déjà sa fiche de suivi des dépenses.")
    paiement = getattr(requisition, 'paiement', None)
    _exiger(paiement is not None and paiement.date_execution is not None,
            "La fiche de dépenses s'ouvre après l'exécution du paiement de la demande.")
    _exiger(utilisateur.pk == requisition.demandeur_id or utilisateur.role in GERANTS,
            "Seul le bénéficiaire de la demande ou l'équipe finance ouvre la fiche.")
    return FicheDepense.objects.create(
        requisition=requisition, paiement=paiement, beneficiaire=requisition.demandeur,
        service=(donnees.get('service') or '').strip()[:100],
        periode=(donnees.get('periode') or '').strip()[:100],
        lieu=(donnees.get('lieu') or '').strip()[:200])


@transaction.atomic
def ajouter_ligne(fiche, utilisateur, donnees):
    _exiger_action(fiche, utilisateur, 'renseigner')
    designation = (donnees.get('designation') or '').strip()
    _exiger(designation, "Indiquez la désignation de la dépense.")
    quantite = _entier(donnees.get('quantite') or 1, "la quantité")
    _exiger(quantite >= 1, "La quantité doit être au moins de 1.")
    cout_unitaire = _entier(donnees.get('cout_unitaire'), "le coût unitaire")
    _exiger(cout_unitaire > 0, "Le coût unitaire doit être positif.")
    return LigneDepense.objects.create(
        fiche=fiche, designation=designation[:200], quantite=quantite, cout_unitaire=cout_unitaire,
        fournisseur=(donnees.get('fournisseur') or '').strip()[:200],
        date=_date(donnees.get('date'), date.today()),
        justificatif=(donnees.get('justificatif') or '').strip()[:200])


@transaction.atomic
def supprimer_ligne(ligne, utilisateur):
    fiche = ligne.fiche
    _exiger(fiche.statut in EDITION, "La fiche n'est plus modifiable : ses dépenses sont soumises.")
    _exiger(utilisateur.pk == fiche.beneficiaire_id or utilisateur.role in GERANTS,
            "Seul le bénéficiaire ou l'équipe finance retire une ligne de dépense.")
    ligne.delete()


# ─── Soumission, vérification, clôture ────────────────────────────────────────

@transaction.atomic
def soumettre(fiche, utilisateur):
    _exiger_action(fiche, utilisateur, 'soumettre')
    _exiger(fiche.lignes.exists(), "Saisissez au moins une ligne de dépense avant de soumettre la fiche.")
    fiche.statut = S.SOUMISE
    fiche.save(update_fields=['statut'])
    notifier(par_role(FINANCES, DIRECTION), "Fiche de dépenses à vérifier",
             f"{fiche.reference} · {fiche.requisition.objet}", f"/finances/justifications/{fiche.pk}",
             Notification.Categorie.JUSTIFICATION, sauf=utilisateur)
    return fiche


@transaction.atomic
def verifier(fiche, utilisateur):
    """Contrôle de la trésorerie : la fiche passe en vérification, ou revient à régulariser."""
    _exiger_action(fiche, utilisateur, 'verifier')
    donnees = resume(fiche)
    fiche.statut = S.EN_VERIFICATION if donnees['reliquat'] <= 0 and not donnees['retours_en_attente'] else S.A_REGULARISER
    fiche.save(update_fields=['statut'])
    return fiche


@transaction.atomic
def cloturer(fiche, utilisateur, derogation=False, motif=''):
    """Clôture la fiche ; un reliquat non retourné ne se clôture que par dérogation de la Direction."""
    _exiger_action(fiche, utilisateur, 'cloturer')
    _exiger(fiche.lignes.exists(), "La fiche ne justifie aucune dépense : saisissez les lignes dépensées.")
    donnees = resume(fiche)
    if donnees['reliquat'] != 0:
        _exiger(donnees['reliquat'] > 0,
                f"Les dépenses justifiées dépassent le décaissement de {abs(donnees['reliquat']):,} FCFA : corrigez les lignes avant de clôturer.".replace(',', ' '))
        _exiger(bool(derogation), f"Reliquat de {donnees['reliquat']:,} FCFA non retourné : la clôture est bloquée. "
                                  "Déclarez le retour de monnaie, ou demandez une dérogation motivée à la Direction.".replace(',', ' '))
        _exiger(utilisateur.role == DIRECTION, "La dérogation à la clôture est réservée à la Direction.")
        _exiger((motif or '').strip(), "Le motif de la dérogation est obligatoire pour clôturer avec un reliquat.")
    fiche.derogation = bool(derogation and donnees['reliquat'] != 0)
    fiche.motif_derogation = (motif or '').strip() if fiche.derogation else ''
    fiche.statut, fiche.cloturee_par, fiche.cloturee_le = S.CLOTUREE, utilisateur, timezone.now()
    fiche.save(update_fields=['statut', 'derogation', 'motif_derogation', 'cloturee_par', 'cloturee_le'])
    notifier([fiche.beneficiaire], "Fiche de dépenses clôturée",
             f"{fiche.reference} · {fiche.requisition.objet}", f"/finances/justifications/{fiche.pk}",
             Notification.Categorie.JUSTIFICATION, sauf=utilisateur)
    return fiche


# ─── Décaissement complémentaire ──────────────────────────────────────────────

@transaction.atomic
def demander_complement(fiche, utilisateur, donnees):
    """Crée une nouvelle demande, rattachée à la fiche, qui suit le circuit habituel (CDC §8.5.b)."""
    _exiger(fiche.statut != S.CLOTUREE, "La fiche est clôturée : ouvrez une nouvelle demande de décaissement.")
    _exiger(utilisateur.pk == fiche.beneficiaire_id or utilisateur.role in GERANTS,
            "Seul le bénéficiaire de la fiche ou l'équipe finance demande un complément.")
    justification = (donnees.get('justification') or '').strip()
    _exiger(justification, "Expliquez pourquoi le premier décaissement est insuffisant.")
    montant = _entier(donnees.get('montant'), "le montant supplémentaire")
    _exiger(montant > 0, "Le montant supplémentaire doit être positif.")
    # La référence de la fiche reste dans l'objet de la demande : le lien de suivi est visible dès la liste
    objet = (donnees.get('objet') or f"Complément — {fiche.requisition.objet}").strip()
    objet = f"{objet} ({fiche.reference})"[:200]
    requisition = Requisition.objects.create(
        projet=fiche.requisition.projet, activite=fiche.requisition.activite, demandeur=fiche.beneficiaire,
        objet=objet, justification=f"Complément de la fiche {fiche.reference} : {justification}")
    LigneBesoin.objects.create(requisition=requisition, designation=objet, quantite=1, prix_unitaire=montant,
                               premier_mois=date.today().replace(day=1), nb_mois=1)
    complement = Complement.objects.create(fiche=fiche, requisition=requisition, justification=justification,
                                           auteur=utilisateur)
    notifier([fiche.beneficiaire], "Décaissement complémentaire à soumettre",
             f"{requisition.reference} ({fiche.reference}) · {fcfa(montant)} : complétez puis soumettez la demande.",
             f"/finances/requisitions/{requisition.pk}", Notification.Categorie.JUSTIFICATION, sauf=utilisateur)
    return complement


# ─── Retour de monnaie ────────────────────────────────────────────────────────

@transaction.atomic
def declarer_retour(fiche, utilisateur, donnees):
    """Déclare un reliquat reversé ; il ne compte qu'après confirmation de la trésorerie (CDC §8.5.c)."""
    _exiger(fiche.statut != S.CLOTUREE, "La fiche est clôturée : aucun retour ne peut plus être déclaré.")
    _exiger(utilisateur.pk == fiche.beneficiaire_id or utilisateur.role in GERANTS,
            "Seul le bénéficiaire de la fiche ou l'équipe finance déclare un retour de monnaie.")
    montant = _entier(donnees.get('montant'), "le montant retourné")
    _exiger(montant > 0, "Le montant retourné doit être positif.")
    donnees_fiche = resume(fiche)
    _exiger(montant <= donnees_fiche['reste_a_declarer'],
            f"Le montant dépasse le reliquat restant à retourner ({donnees_fiche['reste_a_declarer']:,} FCFA).".replace(',', ' '))
    mode = donnees.get('mode') or RetourMonnaie.Mode.CAISSE
    _exiger(mode in RetourMonnaie.Mode.values, "Choisissez le mode du retour (caisse, virement, mobile money ou autre).")
    compte = CompteTresorerie.objects.filter(pk=donnees.get('compte_tresorerie'), actif=True).first()
    _exiger(compte is not None, "Choisissez le compte de trésorerie actif qui reçoit les fonds.")
    reference = (donnees.get('reference') or '').strip()
    _exiger(reference, "Indiquez la référence de la transaction ou du reçu du retour.")
    retour = RetourMonnaie.objects.create(
        fiche=fiche, date=_date(donnees.get('date'), date.today()), montant=montant, mode=mode,
        compte_tresorerie=compte, reference=reference[:100], preuve=donnees.get('preuve') or '',
        declare_par=utilisateur)
    notifier(par_role(FINANCES, DIRECTION), "Retour de monnaie à confirmer",
             f"{fiche.reference} · {fcfa(montant)} reçus sur {compte.libelle}, réf. {reference[:60]}",
             f"/finances/justifications/{fiche.pk}", Notification.Categorie.JUSTIFICATION, sauf=utilisateur)
    return retour


def _crediter(retour, utilisateur):
    """Propose l'écriture du retour en brouillard : débit du compte de trésorerie, crédit de la contrepartie."""
    schema = Schema.objects.filter(evenement=Schema.Evenement.RETOUR_MONNAIE).select_related('journal', 'compte_credit').first()
    if schema is None or schema.compte_credit is None:
        raise ValidationError("Le schéma comptable « Retour de monnaie » n'est pas paramétré : le RAF doit choisir "
                              "le compte de contrepartie dans Comptabilité, Schémas comptables.")
    exercice = exercice_de(retour.date)
    if exercice is None or exercice.cloture:
        raise ValidationError(f"Aucun exercice comptable ouvert au {retour.date:%d/%m/%Y} : le retour ne peut pas être crédité.")
    ecriture = Ecriture.objects.create(
        journal=schema.journal, exercice=exercice, date=retour.date,
        piece=f"{retour.fiche.reference}-R{retour.pk}"[:50],
        libelle=f"Retour de monnaie {retour.fiche.reference} · {retour.fiche.requisition.objet}"[:255],
        auteur=utilisateur)
    LigneEcriture.objects.bulk_create([
        LigneEcriture(ecriture=ecriture, compte=retour.compte_tresorerie.compte, libelle="Retour de monnaie non utilisé",
                      debit=retour.montant),
        LigneEcriture(ecriture=ecriture, compte=schema.compte_credit, libelle="Retour de monnaie non utilisé",
                      credit=retour.montant)])
    return ecriture


@transaction.atomic
def confirmer_retour(retour, utilisateur):
    _exiger(retour.declare_par_id != utilisateur.pk,
            "La personne qui déclare le retour ne peut pas le confirmer : une autre personne habilitée contrôle l'encaissement.")
    _exiger(utilisateur.role in GERANTS, "La confirmation du retour de monnaie est réservée à l'équipe finance.")
    _exiger(retour.statut == RetourMonnaie.Statut.DECLARE, "Ce retour de monnaie est déjà confirmé.")
    retour.ecriture = _crediter(retour, utilisateur)
    retour.statut, retour.confirme_par, retour.confirme_le = RetourMonnaie.Statut.CONFIRME, utilisateur, timezone.now()
    retour.save(update_fields=['statut', 'confirme_par', 'confirme_le', 'ecriture'])
    notifier([retour.fiche.beneficiaire], "Retour de monnaie confirmé",
             f"{retour.fiche.reference} · {fcfa(retour.montant)} encaissés sur {retour.compte_tresorerie.libelle}.",
             f"/finances/justifications/{retour.fiche_id}", Notification.Categorie.JUSTIFICATION, sauf=utilisateur)
    return retour


# ─── État de justification des décaissements (CDC §14) ────────────────────────

CLES_ETAT = ('decaisse_initial', 'decaisse_complements', 'decaisse', 'depenses_justifiees',
             'retours_confirmes', 'retours_en_attente', 'reliquat')


def detail_decaisse(fiche):
    """Part du décaissement initial et part des compléments effectivement payés."""
    initial = _paye(fiche.requisition)
    return initial, cumul_decaisse(fiche) - initial


def _nom(utilisateur):
    return utilisateur.get_full_name() or utilisateur.username


def _ligne_etat(fiche):
    total = resume(fiche)
    initial, complements = detail_decaisse(fiche)
    return {
        'fiche': fiche.id, 'reference': fiche.reference, 'statut': fiche.statut,
        'statut_libelle': fiche.get_statut_display(),
        'requisition': fiche.requisition_id, 'requisition_reference': fiche.requisition.reference,
        'objet': fiche.requisition.objet,
        'projet': fiche.requisition.projet_id, 'projet_code': fiche.requisition.projet.code,
        'projet_intitule': fiche.requisition.projet.intitule,
        'beneficiaire': fiche.beneficiaire_id, 'beneficiaire_nom': _nom(fiche.beneficiaire),
        'decaisse_initial': initial, 'decaisse_complements': complements,
        'decaisse': total['decaisse'], 'depenses_justifiees': total['depenses_justifiees'],
        'retours_confirmes': total['retours_confirmes'], 'retours_en_attente': total['retours_en_attente'],
        'reliquat': total['reliquat'],
    }


def _grouper(lignes, cle, entete, tri):
    """Somme les lignes par bénéficiaire ou par projet, sans perdre le nombre de fiches."""
    groupes = {}
    for ligne in lignes:
        groupe = groupes.setdefault(ligne[cle], {**entete(ligne), 'nb_fiches': 0, **{c: 0 for c in CLES_ETAT}})
        groupe['nb_fiches'] += 1
        for c in CLES_ETAT:
            groupe[c] += ligne[c]
    return sorted(groupes.values(), key=tri)


def etat_justifications(requetes):
    """État de justification (CDC §14) : une ligne par fiche, puis les mêmes montants par bénéficiaire et par projet."""
    lignes = [_ligne_etat(fiche) for fiche in requetes]
    return {
        'lignes': lignes,
        'par_beneficiaire': _grouper(
            lignes, 'beneficiaire',
            lambda l: {'beneficiaire': l['beneficiaire'], 'nom': l['beneficiaire_nom']},
            lambda g: g['nom']),
        'par_projet': _grouper(
            lignes, 'projet',
            lambda l: {'projet': l['projet'], 'code': l['projet_code'], 'intitule': l['projet_intitule']},
            lambda g: (g['code'], g['intitule'])),
        'totaux': {**_somme(lignes), 'nb_fiches': len(lignes)},
    }


def _somme(lignes):
    return {cle: sum(ligne[cle] for ligne in lignes) for cle in CLES_ETAT}
