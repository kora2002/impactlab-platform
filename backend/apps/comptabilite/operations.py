"""Recettes (C3), missions (C4), trésorerie (C5) et états (C6) : règles métier, contrôlées côté serveur."""
import csv
import io
from datetime import date, datetime

from django.db import transaction
from django.db.models import Q, Sum

from .models import (Compte, CompteTresorerie, Ecriture, Encaissement, Exercice, LigneEcriture, LigneReleve, Mission, Recette,
                     Schema, Ventilation)
from .regles import JOURNAL_A_NOUVEAUX, RegleNonRespectee, exercice_de

FINANCES, DIRECTION = 'finances', 'direction'


def _exiger(condition, message):
    if not condition:
        raise RegleNonRespectee(message)


def _entier(valeur, quoi):
    try:
        nombre = int(str(valeur).replace(' ', ''))
    except (TypeError, ValueError):
        raise RegleNonRespectee(f"Indiquez {quoi} en FCFA, sans décimales.")
    _exiger(nombre >= 0, f"{quoi.capitalize()} ne peut pas être négatif.")
    return nombre


def _date(valeur, quoi):
    if isinstance(valeur, date):
        return valeur
    try:
        return date.fromisoformat(str(valeur))
    except ValueError:
        raise RegleNonRespectee(f"Indiquez {quoi} au format AAAA-MM-JJ.")


# ─── C3 : recettes ───────────────────────────────────────────────────────────

def situation_recette(recette):
    """Attendu (accordé, facturé ou appelé), encaissé et reste : trois notions jamais confondues (CDC §22.1)."""
    encaisse = sum(e.montant for e in recette.encaissements.all())
    reste = recette.montant - encaisse
    etat = 'encaissee' if reste <= 0 else 'en_retard' if recette.echeance < date.today() else 'partielle' if encaisse else 'attendue'
    return {'encaisse': encaisse, 'reste': max(reste, 0), 'etat': etat}


@transaction.atomic
def encaisser(recette, utilisateur, date_encaissement, montant, compte_tresorerie, reference):
    _exiger(utilisateur.role == FINANCES, "L'enregistrement des encaissements est réservé à l'équipe Finances.")
    montant = _entier(montant, "le montant encaissé")
    _exiger(montant > 0, "Le montant encaissé doit être positif.")
    reste = situation_recette(recette)['reste']
    _exiger(montant <= reste, f"Le montant dépasse le reste à recevoir ({reste:,} FCFA) : vérifiez la recette attendue.".replace(',', ' '))
    _exiger((reference or '').strip(), "La référence de la preuve d'encaissement (avis de crédit, reçu, transaction) est obligatoire.")
    _exiger(compte_tresorerie.actif, "Ce compte de trésorerie est désactivé.")
    encaissement = Encaissement.objects.create(recette=recette, date=_date(date_encaissement, "la date d'encaissement"), montant=montant,
                                               compte_tresorerie=compte_tresorerie, reference=reference.strip(), auteur=utilisateur)
    if recette.tranche_id:
        # La tranche de la convention reste la vue « projet » des fonds reçus : elle suit les encaissements
        tranche = recette.tranche
        tranche.montant_recu = Encaissement.objects.filter(recette__tranche=tranche).aggregate(t=Sum('montant'))['t'] or 0
        tranche.date_reception = encaissement.date
        tranche.save(update_fields=['montant_recu', 'date_reception'])
    return encaissement


# ─── C4 : missions ───────────────────────────────────────────────────────────

S = Mission.Statut


def actions_mission(mission, utilisateur):
    """Ce que la personne peut faire maintenant ; le missionnaire n'approuve ni ne régularise sa propre mission."""
    soi, role, actions = mission.missionnaire_id == utilisateur.pk, utilisateur.role, []
    if mission.statut == S.SOUMISE and role == DIRECTION and not soi:
        actions += ['approuver', 'rejeter']
    if mission.statut == S.APPROUVEE and role == FINANCES and not soi and mission.avance:
        actions.append('verser')
    if mission.statut in (S.AVANCE,) or (mission.statut == S.APPROUVEE and not mission.avance):
        if soi or role == FINANCES:
            actions.append('justifier')
    if mission.statut == S.JUSTIFIEE and role == FINANCES and not soi:
        actions.append('regulariser')
    return actions


@transaction.atomic
def agir_mission(mission, action, utilisateur, donnees):
    _exiger(action in actions_mission(mission, utilisateur), "Cette action n'est pas possible pour vous à cette étape de la mission.")
    if action == 'approuver':
        mission.statut, mission.approuve_par = S.APPROUVEE, utilisateur
    elif action == 'rejeter':
        _exiger((donnees.get('motif') or '').strip(), "Le motif du rejet est obligatoire.")
        mission.statut, mission.motif_rejet = S.REJETEE, donnees['motif'].strip()
    elif action == 'verser':
        compte = CompteTresorerie.objects.filter(pk=donnees.get('compte_tresorerie'), actif=True).first()
        _exiger(compte, "Choisissez le compte de trésorerie qui verse l'avance.")
        mission.statut, mission.compte_avance, mission.avance_le = S.AVANCE, compte, _date(donnees.get('date') or date.today(), "la date")
    elif action == 'justifier':
        _exiger((donnees.get('rapport') or '').strip(), "Le rapport de mission est obligatoire pour justifier l'avance.")
        mission.depenses, mission.rapport, mission.statut = _entier(donnees.get('depenses'), "les dépenses justifiées"), donnees['rapport'].strip(), S.JUSTIFIEE
    elif action == 'regulariser':
        ecart = mission.avance - mission.depenses
        compte = CompteTresorerie.objects.filter(pk=donnees.get('compte_tresorerie'), actif=True).first()
        _exiger(compte or not ecart, "Choisissez le compte de trésorerie du reliquat reversé ou du complément payé.")
        mission.compte_regularisation, mission.regularise_le, mission.statut = compte, _date(donnees.get('date') or date.today(), "la date"), S.REGULARISEE
    mission.save()
    return mission


# ─── C5 : trésorerie ─────────────────────────────────────────────────────────

def _exercice_courant():
    return exercice_de(date.today()) or Exercice.objects.first()


def solde(compte_tresorerie):
    """Solde comptable validé dans l'exercice courant (à-nouveaux compris) et montant encore en brouillard."""
    exercice = _exercice_courant()
    lignes = LigneEcriture.objects.filter(compte=compte_tresorerie.compte, ecriture__exercice=exercice)
    def net(qs):
        t = qs.aggregate(d=Sum('debit'), c=Sum('credit'))
        return (t['d'] or 0) - (t['c'] or 0)
    return {'valide': net(lignes.filter(ecriture__statut=Ecriture.Statut.VALIDEE)),
            'brouillard': net(lignes.filter(ecriture__statut=Ecriture.Statut.BROUILLARD)),
            'releve': compte_tresorerie.releve.aggregate(t=Sum('montant'))['t'] or 0}


@transaction.atomic
def transferer(utilisateur, source, destination, montant, jour, piece, journal):
    """Virement interne : une seule écriture, débit destination et crédit source ; ni recette ni dépense (CDC §40)."""
    _exiger(utilisateur.role == FINANCES, "Les transferts sont saisis par l'équipe Finances.")
    _exiger(source.pk != destination.pk, "Choisissez deux comptes différents.")
    _exiger(source.actif and destination.actif, "Un des comptes de trésorerie est désactivé.")
    montant = _entier(montant, "le montant du transfert")
    _exiger(montant > 0, "Le montant du transfert doit être positif.")
    jour = _date(jour, "la date du transfert")
    exercice = exercice_de(jour)
    _exiger(exercice and not exercice.cloture, "Aucun exercice ouvert à cette date.")
    _exiger((piece or '').strip(), "La référence de la pièce (ordre de virement, bordereau) est obligatoire.")
    ecriture = Ecriture.objects.create(journal=journal, exercice=exercice, date=jour, piece=piece.strip()[:50],
                                       libelle=f"Transfert {source} vers {destination}"[:255], auteur=utilisateur)
    LigneEcriture.objects.bulk_create([
        LigneEcriture(ecriture=ecriture, compte=destination.compte, libelle=f"Transfert depuis {source}"[:255], debit=montant),
        LigneEcriture(ecriture=ecriture, compte=source.compte, libelle=f"Transfert vers {destination}"[:255], credit=montant)])
    return ecriture


def lire_releve(contenu):
    """CSV séparé par des points-virgules : date (JJ/MM/AAAA ou AAAA-MM-JJ) ; libellé ; montant (négatif = sortie)."""
    lignes, erreurs = [], []
    for n, ligne in enumerate(csv.reader(io.StringIO(contenu.lstrip('﻿')), delimiter=';'), 1):
        if not ligne or not any(c.strip() for c in ligne) or (n == 1 and not ligne[0].strip()[:1].isdigit()):
            continue  # ligne vide ou en-tête
        try:
            jour = (datetime.strptime(ligne[0].strip(), '%d/%m/%Y').date() if '/' in ligne[0] else date.fromisoformat(ligne[0].strip()))
            montant = int(round(float(ligne[2].replace(' ', '').replace(' ', '').replace(',', '.'))))
            lignes.append((jour, ligne[1].strip()[:255], montant))
        except (IndexError, ValueError):
            erreurs.append(f"Ligne {n} illisible : {';'.join(ligne)[:60]}")
    return lignes, erreurs


@transaction.atomic
def importer_releve(compte_tresorerie, contenu):
    lignes, erreurs = lire_releve(contenu)
    _exiger(not erreurs, "Import refusé. " + " ".join(erreurs[:5]))
    _exiger(lignes, "Aucune ligne de relevé trouvée : colonnes attendues date ; libellé ; montant.")
    existantes = set(compte_tresorerie.releve.values_list('date', 'libelle', 'montant'))
    nouvelles = [LigneReleve(compte_tresorerie=compte_tresorerie, date=j, libelle=l, montant=m) for j, l, m in lignes if (j, l, m) not in existantes]
    LigneReleve.objects.bulk_create(nouvelles)
    return {'importees': len(nouvelles), 'ignorees': len(lignes) - len(nouvelles), 'rapprochees': rapprocher_auto(compte_tresorerie)}


def rapprocher_auto(compte_tresorerie, tolerance=10):
    """Associe chaque ligne de relevé à une ligne validée du même montant et du même sens, à la date la plus proche (± 10 jours)."""
    libres = list(LigneEcriture.objects.filter(compte=compte_tresorerie.compte, ecriture__statut=Ecriture.Statut.VALIDEE,
                                               releve__isnull=True).select_related('ecriture'))
    faits = 0
    for releve in compte_tresorerie.releve.filter(ligne_ecriture__isnull=True):
        candidates = [l for l in libres if l.debit - l.credit == releve.montant and abs((l.ecriture.date - releve.date).days) <= tolerance]
        if candidates:
            choisie = min(candidates, key=lambda l: abs((l.ecriture.date - releve.date).days))
            releve.ligne_ecriture = choisie
            releve.save(update_fields=['ligne_ecriture'])
            libres.remove(choisie)
            faits += 1
    return faits


def etat_rapprochement(compte_tresorerie):
    """État de rapprochement (CDC §9) : opérations du relevé absentes de la comptabilité, et l'inverse."""
    non_releve = LigneEcriture.objects.filter(compte=compte_tresorerie.compte, ecriture__statut=Ecriture.Statut.VALIDEE,
                                              releve__isnull=True).exclude(ecriture__journal__code=JOURNAL_A_NOUVEAUX).select_related('ecriture')
    return {
        'releve_non_rapproche': [{'id': r.id, 'date': r.date, 'libelle': r.libelle, 'montant': r.montant}
                                 for r in compte_tresorerie.releve.filter(ligne_ecriture__isnull=True)],
        'comptable_non_rapproche': [{'id': l.id, 'date': l.ecriture.date, 'libelle': l.libelle or l.ecriture.libelle, 'piece': l.ecriture.piece,
                                     'numero': l.ecriture.numero, 'ecriture': l.ecriture_id, 'montant': l.debit - l.credit} for l in non_releve],
        'rapproches': compte_tresorerie.releve.filter(ligne_ecriture__isnull=False).count(),
    }


# ─── C6 : états financiers et rapports ───────────────────────────────────────

def _rubriques():
    return dict(Compte.objects.filter(numero__regex=r'^\d{2}$').values_list('numero', 'intitule'))


def _soldes(exercice, au, classes, du=None):
    lignes = LigneEcriture.objects.filter(ecriture__exercice=exercice, ecriture__statut=Ecriture.Statut.VALIDEE, ecriture__date__lte=au,
                                          compte__classe__in=classes)
    if du:
        lignes = lignes.filter(ecriture__date__gte=du)
    return [(r['compte__numero'], (r['d'] or 0) - (r['c'] or 0))
            for r in lignes.values('compte__numero').annotate(d=Sum('debit'), c=Sum('credit'))]


def _est_charge(numero):
    # Classe 8 : rubriques impaires = charges, paires = produits (convention du plan OHADA)
    return numero[0] == '6' or (numero[0] == '8' and int(numero[1]) % 2 == 1)


def compte_de_resultat(exercice, du, au):
    """Présentation par rubrique du plan (2 chiffres) ; le modèle officiel sera paramétré une fois le régime validé (CDC §13.3)."""
    rubriques, groupes = _rubriques(), {}
    for numero, net in _soldes(exercice, au, [6, 7, 8], du):
        cote = 'charges' if _est_charge(numero) else 'produits'
        cle = (cote, numero[:2])
        groupes[cle] = groupes.get(cle, 0) + (net if cote == 'charges' else -net)
    etat = {cote: [{'rubrique': r, 'intitule': rubriques.get(r, ''), 'montant': m} for (c, r), m in sorted(groupes.items()) if c == cote and m]
            for cote in ['charges', 'produits']}
    total = {cote: sum(l['montant'] for l in etat[cote]) for cote in etat}
    return {**etat, 'total_charges': total['charges'], 'total_produits': total['produits'], 'resultat': total['produits'] - total['charges']}


def bilan(exercice, au):
    """Actif et passif par rubrique ; un compte de tiers ou de trésorerie va du côté de son solde. Résultat de l'exercice au passif."""
    rubriques, actif, passif = _rubriques(), {}, {}
    for numero, net in _soldes(exercice, au, [1, 2, 3, 4, 5]):
        if not net:
            continue
        cote = actif if (numero[0] in '23' or (numero[0] in '45' and net > 0)) else passif
        cote[numero[:2]] = cote.get(numero[:2], 0) + (net if cote is actif else -net)
    resultat = compte_de_resultat(exercice, exercice.debut, au)['resultat']
    lignes = lambda d: [{'rubrique': r, 'intitule': rubriques.get(r, ''), 'montant': m} for r, m in sorted(d.items())]
    total_actif, total_passif = sum(actif.values()), sum(passif.values()) + resultat
    return {'actif': lignes(actif), 'passif': lignes(passif), 'resultat': resultat,
            'total_actif': total_actif, 'total_passif': total_passif, 'equilibre': total_actif == total_passif}


def rapport_projet(projet):
    """Rapport financier projet (CDC §13.2) : budget, engagé, payé, réalisé comptable, financement accordé et reçu."""
    from apps.decaissements.regles import situation
    # Réalisé comptable : charges validées ventilées sur la ligne (factures et missions), avoirs et contrepassations déduits
    realise = {r['ligne_budgetaire']: (r['d'] or 0) - (r['c'] or 0) for r in Ventilation.objects.filter(
        projet=projet, ligne_ecriture__ecriture__statut=Ecriture.Statut.VALIDEE, ligne_ecriture__compte__classe=6).values(
        'ligne_budgetaire').annotate(d=Sum('montant', filter=Q(ligne_ecriture__debit__gt=0)), c=Sum('montant', filter=Q(ligne_ecriture__credit__gt=0)))}
    lignes = []
    for ligne in projet.lignes_budgetaires.all():
        s = situation(ligne)
        reel = realise.get(ligne.id, 0)
        lignes.append({'code': ligne.code, 'libelle': ligne.libelle, 'prevu': s['prevu'], 'engage': s['engage'], 'paye': s['paye'],
                       'realise': reel, 'ecart': s['prevu'] - reel,
                       'taux': round(reel / s['prevu'], 4) if s['prevu'] else None})
    recettes = [{'reference': r.reference, 'libelle': r.libelle, 'tiers': r.tiers, 'echeance': r.echeance, 'attendu': r.montant,
                 **situation_recette(r)} for r in projet.recettes.prefetch_related('encaissements')]
    avances = [{'reference': m.reference, 'missionnaire': m.missionnaire.get_full_name() or m.missionnaire.username, 'avance': m.avance}
               for m in projet.missions.filter(statut__in=[S.AVANCE, S.JUSTIFIEE]).select_related('missionnaire')]
    totaux = {c: sum(l[c] for l in lignes) for c in ['prevu', 'engage', 'paye', 'realise']}
    return {'projet': {'id': projet.id, 'code': projet.code, 'intitule': projet.intitule}, 'lignes': lignes, 'totaux': totaux,
            'taux_execution': round(totaux['realise'] / totaux['prevu'], 4) if totaux['prevu'] else None,
            'recettes': recettes, 'accorde': sum(r['attendu'] for r in recettes), 'recu': sum(r['encaisse'] for r in recettes),
            'avances_non_regularisees': avances}


@transaction.atomic
def generer_a_nouveaux(exercice, suivant, utilisateur):
    """Report des soldes de bilan (classes 1 à 5) et du résultat dans le journal AN du nouvel exercice, en brouillard."""
    from apps.comptabilite.models import Journal
    _exiger(utilisateur.role == FINANCES, "Les à-nouveaux sont générés par l'équipe Finances.")
    _exiger(exercice.cloture, "Clôturez d'abord l'exercice dont les soldes sont reportés.")
    _exiger(not suivant.cloture and suivant.debut > exercice.fin, "Choisissez un exercice suivant, ouvert.")
    _exiger(not Ecriture.objects.filter(exercice=suivant, journal__code=JOURNAL_A_NOUVEAUX, piece=f"AN-{exercice.code}").exists(),
            "Les à-nouveaux de cet exercice ont déjà été générés.")
    schema = Schema.objects.filter(evenement=Schema.Evenement.A_NOUVEAUX).first()
    _exiger(schema, "Le schéma « À-nouveaux » n'est pas paramétré : le RAF doit choisir les comptes de report de l'excédent et du déficit.")
    resultat = compte_de_resultat(exercice, exercice.debut, exercice.fin)['resultat']
    soldes = [(n, net) for n, net in _soldes(exercice, exercice.fin, [1, 2, 3, 4, 5]) if net]
    comptes = {c.numero: c for c in Compte.objects.filter(numero__in=[n for n, _ in soldes])}
    ecriture = Ecriture.objects.create(journal=Journal.objects.get(code=JOURNAL_A_NOUVEAUX), exercice=suivant, date=suivant.debut,
                                       piece=f"AN-{exercice.code}", libelle=f"À-nouveaux de l'exercice {exercice.code}", auteur=utilisateur)
    lignes = [LigneEcriture(ecriture=ecriture, compte=comptes[n], libelle="Report à nouveau", debit=max(net, 0), credit=max(-net, 0))
              for n, net in soldes]
    if resultat:
        lignes.append(LigneEcriture(ecriture=ecriture, compte=schema.compte_credit if resultat > 0 else schema.compte_debit,
                                    libelle="Résultat de l'exercice " + exercice.code, debit=max(-resultat, 0), credit=max(resultat, 0)))
    LigneEcriture.objects.bulk_create(lignes)
    return ecriture
