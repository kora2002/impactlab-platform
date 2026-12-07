"""Règles de la comptabilité générale SYCEBNL (lot C1) : import du plan, contrôle et validation des écritures, éditions."""
import hashlib
from datetime import date

from django.core.files.base import ContentFile
from django.db import transaction
from django.db.models import Q, Sum
from django.utils import timezone

from .models import Compte, Ecriture, Encaissement, Exercice, ImportPlan, LigneEcriture, Mission, Schema, Ventilation

VALIDENT = ['direction', 'finances']
JOURNAL_A_NOUVEAUX = 'AN'
CLASSES_ANALYTIQUES = [6, 7]  # charges et produits : chaque ligne est ventilée (CDC §11.2)


class RegleNonRespectee(Exception):
    """Refus métier : le message dit la règle et comment la respecter."""


# ─── Plan comptable ──────────────────────────────────────────────────────────

def lire_plan(contenu):
    """Lit le classeur SYCEBNL : (numéro, intitulé) depuis la feuille « Plan comptable », colonnes Classe | Numéro | Intitulé."""
    from io import BytesIO
    import openpyxl
    feuille = openpyxl.load_workbook(BytesIO(contenu), read_only=True, data_only=True).worksheets[0]
    comptes, entete_vue = [], False
    for ligne in feuille.iter_rows(values_only=True):
        if not entete_vue:
            entete_vue = bool(ligne) and len(ligne) >= 3 and str(ligne[1]).strip() == 'Numéro'
            continue
        if ligne and ligne[1] is not None:
            comptes.append((str(ligne[1]).strip(), '' if ligne[2] is None else str(ligne[2])))
    return comptes


def controler_plan(comptes):
    """Erreurs bloquantes avant activation : doublons, intitulés vides, numéros non numériques, hiérarchie rompue."""
    numeros = [n for n, _ in comptes]
    vus, erreurs = set(), []
    for numero, intitule in comptes:
        if numero in vus:
            erreurs.append(f"Compte {numero} en double.")
        vus.add(numero)
        if not numero.isdigit():
            erreurs.append(f"Numéro « {numero} » non numérique.")
        if not intitule.strip():
            erreurs.append(f"Compte {numero} sans intitulé.")
        if len(numero) > 2 and not any(numero[:k] in vus or numero[:k] in numeros for k in range(2, len(numero))):
            erreurs.append(f"Compte {numero} sans compte parent dans le plan.")
    if not comptes:
        erreurs.append("Aucun compte trouvé : la feuille doit contenir l'en-tête Classe | Numéro | Intitulé.")
    return erreurs


@transaction.atomic
def importer_plan(contenu, nom_fichier, auteur):
    """Importe ou met à jour le plan ; ne supprime jamais un compte, désactive ceux qui ont disparu du fichier."""
    comptes = lire_plan(contenu)
    erreurs = controler_plan(comptes)
    if erreurs:
        raise RegleNonRespectee("Import refusé : " + " ".join(erreurs[:10]))
    numeros = {n for n, _ in comptes}
    existants = {c.numero: c for c in Compte.objects.all()}
    rapport = []
    for numero, intitule in comptes:
        imputable = not any(m != numero and m.startswith(numero) for m in numeros)
        compte = existants.get(numero)
        if compte is None:
            Compte.objects.create(numero=numero, intitule=intitule, classe=int(numero[0]), imputable=imputable)
            if existants:
                rapport.append(f"Ajout {numero} {intitule}")
            continue
        if compte.intitule != intitule:
            rapport.append(f"Intitulé {numero} : « {compte.intitule} » devient « {intitule} »")
        if (compte.intitule, compte.imputable, compte.actif) != (intitule, imputable, True):
            compte.intitule, compte.imputable, compte.actif = intitule, imputable, True
            compte.save()
    for numero, compte in existants.items():
        if numero not in numeros and compte.actif:
            compte.actif = False
            compte.save()
            rapport.append(f"Désactivation {numero} {compte.intitule} (absent du fichier)")
    trace = ImportPlan(nom_fichier=nom_fichier, empreinte=hashlib.sha256(contenu).hexdigest(), nb_comptes=len(comptes),
                       rapport="\n".join(rapport) or ("Premier import." if not existants else "Aucun changement."), auteur=auteur)
    trace.fichier.save(nom_fichier, ContentFile(contenu), save=False)
    trace.save()
    return trace


# ─── Écritures ───────────────────────────────────────────────────────────────

def exercice_de(jour):
    return Exercice.objects.filter(debut__lte=jour, fin__gte=jour).first()


def controler(ecriture):
    """Liste des règles non respectées par une écriture (CDC §40) ; vide si elle peut être validée."""
    erreurs, lignes = [], list(ecriture.lignes.select_related('compte'))
    if len(lignes) < 2:
        erreurs.append("Il faut au moins deux lignes, une au débit et une au crédit.")
    for i, ligne in enumerate(lignes, 1):
        if (ligne.debit > 0) == (ligne.credit > 0):
            erreurs.append(f"Ligne {i} : saisissez un montant soit au débit, soit au crédit.")
        if not (ligne.compte.imputable and ligne.compte.actif):
            erreurs.append(f"Ligne {i} : le compte {ligne.compte.numero} n'est pas imputable ; choisissez un sous-compte.")
    for i, ligne in enumerate(lignes, 1):
        parts = [v.montant for v in ligne.ventilations.all()]
        if ligne.compte.classe in CLASSES_ANALYTIQUES and parts and sum(parts) != ligne.debit + ligne.credit:
            erreurs.append(f"Ligne {i} : la ventilation analytique ({sum(parts):,}) ne correspond pas au montant de la ligne ({ligne.debit + ligne.credit:,}).".replace(',', ' '))
    debit, credit = sum(l.debit for l in lignes), sum(l.credit for l in lignes)
    if debit != credit:
        erreurs.append(f"Écriture déséquilibrée : débit {debit:,} et crédit {credit:,} FCFA (écart {abs(debit - credit):,}).".replace(',', ' '))
    if not ecriture.piece.strip():
        erreurs.append("La référence de la pièce justificative est obligatoire.")
    if not (ecriture.exercice.debut <= ecriture.date <= ecriture.exercice.fin):
        erreurs.append(f"La date n'appartient pas à l'exercice {ecriture.exercice}.")
    if ecriture.exercice.cloture:
        erreurs.append(f"L'exercice {ecriture.exercice} est clôturé : aucune écriture ne peut y être validée.")
    if ecriture.origine_id is None and debit and Ecriture.objects.filter(
            statut=Ecriture.Statut.VALIDEE, journal=ecriture.journal, exercice=ecriture.exercice,
            piece=ecriture.piece, origine__isnull=True).exclude(pk=ecriture.pk).annotate(
            total=Sum('lignes__debit')).filter(total=debit).exists():
        erreurs.append(f"Doublon probable : la pièce {ecriture.piece} est déjà comptabilisée pour ce montant dans ce journal.")
    return erreurs


def numero_suivant(ecriture):
    """JOURNAL-EXERCICE-NNNN, séquentiel par journal et exercice, jamais réutilisé."""
    debut = f"{ecriture.journal.code}-{ecriture.exercice.code}-"
    dernier = Ecriture.objects.filter(numero__startswith=debut).order_by('-numero').values_list('numero', flat=True).first()
    return f"{debut}{(int(dernier.rsplit('-', 1)[1]) + 1) if dernier else 1:04d}"


@transaction.atomic
def valider(ecriture, utilisateur):
    if ecriture.statut != Ecriture.Statut.BROUILLARD:
        raise RegleNonRespectee("Cette écriture est déjà validée.")
    if utilisateur.role not in VALIDENT:
        raise RegleNonRespectee("La validation est réservée à la Direction et aux Finances.")
    if utilisateur.pk == ecriture.auteur_id:
        raise RegleNonRespectee("Vous avez saisi cette écriture : une autre personne habilitée doit la valider.")
    erreurs = controler(ecriture)
    if erreurs:
        raise RegleNonRespectee(" ".join(erreurs))
    for ligne in ecriture.lignes.filter(compte__classe__in=CLASSES_ANALYTIQUES, ventilations__isnull=True):
        Ventilation.objects.create(ligne_ecriture=ligne, montant=ligne.debit + ligne.credit)
    ecriture.numero = numero_suivant(ecriture)
    ecriture.statut, ecriture.valideur, ecriture.valide_le = Ecriture.Statut.VALIDEE, utilisateur, timezone.now()
    ecriture.save()
    return ecriture


@transaction.atomic
def contrepasser(ecriture, utilisateur, motif):
    """Corrige une écriture validée par son inverse, en brouillard, liée à l'origine ; l'origine n'est jamais modifiée."""
    if ecriture.statut != Ecriture.Statut.VALIDEE:
        raise RegleNonRespectee("Un brouillard se corrige directement ; seule une écriture validée se contrepasse.")
    if ecriture.contrepassations.exists():
        raise RegleNonRespectee("Cette écriture a déjà été contrepassée.")
    if not motif.strip():
        raise RegleNonRespectee("Le motif de la contrepassation est obligatoire.")
    jour = date.today()
    exercice = exercice_de(jour)
    if exercice is None or exercice.cloture:
        raise RegleNonRespectee("Aucun exercice ouvert à la date du jour pour enregistrer la contrepassation.")
    inverse = Ecriture.objects.create(journal=ecriture.journal, exercice=exercice, date=jour, piece=ecriture.piece,
                                      libelle=f"Contrepassation de {ecriture.numero} : {motif.strip()}"[:255],
                                      auteur=utilisateur, origine=ecriture, motif=motif.strip())
    for l in ecriture.lignes.prefetch_related('ventilations'):
        copie = LigneEcriture.objects.create(ecriture=inverse, compte=l.compte, libelle=l.libelle, tiers=l.tiers, debit=l.credit, credit=l.debit)
        Ventilation.objects.bulk_create(Ventilation(ligne_ecriture=copie, projet_id=v.projet_id, ligne_budgetaire_id=v.ligne_budgetaire_id,
                                                    montant=v.montant) for v in l.ventilations.all())
    return inverse


@transaction.atomic
def cloturer(exercice, utilisateur):
    if utilisateur.role not in VALIDENT:
        raise RegleNonRespectee("La clôture est réservée à la Direction et aux Finances.")
    if exercice.cloture:
        raise RegleNonRespectee("Cet exercice est déjà clôturé.")
    restants = exercice.ecritures.filter(statut=Ecriture.Statut.BROUILLARD).count()
    if restants:
        raise RegleNonRespectee(f"{restants} écriture(s) en brouillard : validez-les ou supprimez-les avant la clôture.")
    exercice.cloture, exercice.cloture_par, exercice.cloture_le = True, utilisateur, timezone.now()
    exercice.save()


# ─── Éditions ────────────────────────────────────────────────────────────────

def _lignes_validees(exercice):
    return LigneEcriture.objects.filter(ecriture__exercice=exercice, ecriture__statut=Ecriture.Statut.VALIDEE)


def _a_nouveau(du):
    """À-nouveaux : journal AN, plus tout mouvement de l'exercice antérieur au début de la période."""
    return Q(ecriture__journal__code=JOURNAL_A_NOUVEAUX) | Q(ecriture__date__lt=du)


def _soldes(debit, credit):
    return (debit - credit, 0) if debit >= credit else (0, credit - debit)


def balance(exercice, du, au):
    """Balance par compte : à-nouveaux, mouvements de la période, soldes de clôture, et totaux (CDC §12.1-12.2)."""
    lignes = _lignes_validees(exercice).filter(ecriture__date__lte=au)
    an = {r['compte']: r for r in lignes.filter(_a_nouveau(du)).values('compte').annotate(d=Sum('debit'), c=Sum('credit'))}
    mvt = {r['compte']: r for r in lignes.exclude(_a_nouveau(du)).values('compte').annotate(d=Sum('debit'), c=Sum('credit'))}
    comptes = Compte.objects.filter(pk__in=set(an) | set(mvt))
    resultat = []
    for compte in comptes:
        an_d, an_c = _soldes(an.get(compte.pk, {}).get('d') or 0, an.get(compte.pk, {}).get('c') or 0)
        m_d, m_c = mvt.get(compte.pk, {}).get('d') or 0, mvt.get(compte.pk, {}).get('c') or 0
        s_d, s_c = _soldes(an_d + m_d, an_c + m_c)
        resultat.append({'compte': compte.numero, 'intitule': compte.intitule, 'an_debit': an_d, 'an_credit': an_c,
                         'debit': m_d, 'credit': m_c, 'solde_debit': s_d, 'solde_credit': s_c})
    cles = ['an_debit', 'an_credit', 'debit', 'credit', 'solde_debit', 'solde_credit']
    totaux = {cle: sum(r[cle] for r in resultat) for cle in cles}
    equilibre = all(totaux[d] == totaux[c] for d, c in [('an_debit', 'an_credit'), ('debit', 'credit'), ('solde_debit', 'solde_credit')])
    return {'lignes': resultat, 'totaux': totaux, 'equilibre': equilibre}


def grand_livre(exercice, du, au, prefixe=''):
    """Grand livre par compte : report à nouveau, lignes de la période avec solde progressif, totaux (CDC §12.3-12.4)."""
    lignes = _lignes_validees(exercice).filter(ecriture__date__lte=au, compte__numero__startswith=prefixe)
    reports = {r['compte']: (r['d'] or 0) - (r['c'] or 0)
               for r in lignes.filter(_a_nouveau(du)).values('compte').annotate(d=Sum('debit'), c=Sum('credit'))}
    detail = lignes.exclude(_a_nouveau(du)).select_related('ecriture__journal', 'compte').order_by('compte__numero', 'ecriture__date', 'ecriture__numero', 'id')
    comptes, par_compte = Compte.objects.filter(pk__in=set(reports) | set(detail.values_list('compte', flat=True))), {}
    for ligne in detail:
        par_compte.setdefault(ligne.compte_id, []).append(ligne)
    resultat = []
    for compte in comptes:
        solde = report = reports.get(compte.pk, 0)
        mouvements = []
        for l in par_compte.get(compte.pk, []):
            solde += l.debit - l.credit
            mouvements.append({'date': l.ecriture.date, 'journal': l.ecriture.journal.code, 'piece': l.ecriture.piece,
                               'numero': l.ecriture.numero, 'ecriture': l.ecriture_id, 'libelle': l.libelle or l.ecriture.libelle,
                               'debit': l.debit, 'credit': l.credit, 'solde': solde})
        resultat.append({'compte': compte.numero, 'intitule': compte.intitule, 'report': report, 'mouvements': mouvements,
                         'debit': sum(m['debit'] for m in mouvements), 'credit': sum(m['credit'] for m in mouvements), 'solde': solde})
    return resultat


# ─── Lot C2 : moteur comptable ───────────────────────────────────────────────

E = Schema.Evenement
# (débit, crédit) : 'requis', ou None quand le compte vient de l'opération (ligne budgétaire, compte de trésorerie)
COMPTES_DU_SCHEMA = {
    E.FACTURE: (None, 'requis'), E.PAIEMENT_ESPECES: ('requis', 'requis'), E.PAIEMENT_CHEQUE: ('requis', 'requis'),
    E.PAIEMENT_VIREMENT: ('requis', 'requis'), E.AVANCE_MISSION: ('requis', None), E.A_NOUVEAUX: ('requis', 'requis'),
    E.RETOUR_MONNAIE: (None, 'requis'),
    **{e: (None, 'requis') for e in E.values if e.startswith('recette_')},
}
AIDE_SCHEMA = {
    E.FACTURE: "Débit : compte de charge de chaque ligne budgétaire. Crédit : dette fournisseur.",
    E.AVANCE_MISSION: "Débit : compte d'avance à justifier. Crédit : compte de trésorerie choisi au versement.",
    E.RETOUR_MONNAIE: "Débit : compte de trésorerie qui reçoit le retour. Crédit : compte d'avance ou de tiers à solder.",
    E.A_NOUVEAUX: "Débit : report du déficit. Crédit : report de l'excédent.",
    **{e: "Débit : compte de trésorerie de l'encaissement. Crédit : compte de produit ou de créance." for e in E.values if e.startswith('recette_')},
}

SCHEMA_DU_PAIEMENT = {'especes': Schema.Evenement.PAIEMENT_ESPECES, 'cheque': Schema.Evenement.PAIEMENT_CHEQUE,
                      'virement': Schema.Evenement.PAIEMENT_VIREMENT}


def _actives():
    """Écritures qui comptabilisent encore leur source : brouillard ou validée, mais pas contrepassée."""
    return Ecriture.objects.filter(origine__isnull=True, contrepassations__isnull=True)


def a_comptabiliser():
    """Factures liquidées et paiements exécutés des réquisitions sans écriture active (CDC §35)."""
    from apps.decaissements.models import Facture, Paiement
    actives = _actives()
    factures = Facture.objects.exclude(id__in=actives.filter(facture__isnull=False).values('facture')).select_related(
        'requisition__bon_commande__fournisseur')
    paiements = Paiement.objects.filter(date_execution__isnull=False).exclude(
        id__in=actives.filter(paiement__isnull=False).values('paiement')).select_related('requisition__bon_commande__fournisseur')
    return ([{'type': 'facture', 'id': f.id, 'date': f.date, 'montant': f.montant, 'requisition': f.requisition_id,
              'reference': f.requisition.reference, 'libelle': f"Facture {f.numero} · {f.requisition.bon_commande.fournisseur.nom}"}
             for f in factures]
            + [{'type': 'paiement', 'id': p.id, 'date': p.date_execution, 'montant': p.montant, 'requisition': p.requisition_id,
                'reference': p.requisition.reference,
                'libelle': f"Paiement {p.get_mode_display().lower()} · {p.requisition.bon_commande.fournisseur.nom}"}
               for p in paiements]
            + [{'type': 'encaissement', 'id': e.id, 'date': e.date, 'montant': e.montant, 'reference': e.recette.reference,
                'libelle': f"Encaissement · {e.recette.tiers} · {e.recette.libelle}"}
               for e in Encaissement.objects.exclude(id__in=actives.filter(encaissement__isnull=False).values('encaissement')).select_related('recette')]
            + [{'type': 'avance', 'id': m.id, 'date': m.avance_le, 'montant': m.avance, 'reference': m.reference,
                'libelle': f"Avance de mission · {m.missionnaire.get_full_name() or m.missionnaire.username} · {m.destination}"}
               for m in Mission.objects.filter(avance_le__isnull=False, avance__gt=0).exclude(
                   id__in=actives.filter(mission_avance__isnull=False).values('mission_avance')).select_related('missionnaire')]
            + [{'type': 'regularisation', 'id': m.id, 'date': m.regularise_le, 'montant': m.depenses or 0, 'reference': m.reference,
                'libelle': f"Régularisation de mission · {m.missionnaire.get_full_name() or m.missionnaire.username} · {m.destination}"}
               for m in Mission.objects.filter(statut=Mission.Statut.REGULARISEE).exclude(
                   id__in=actives.filter(mission_regularisation__isnull=False).values('mission_regularisation')).select_related('missionnaire')])


def _schema(evenement):
    schema = Schema.objects.filter(evenement=evenement).select_related('journal').first()
    if schema is None:
        raise RegleNonRespectee(f"Le schéma « {Schema.Evenement(evenement).label} » n'est pas paramétré : "
                                "le RAF doit le renseigner dans Comptabilité, Schémas comptables.")
    return schema


def _nouvelle(schema, jour, piece, libelle, utilisateur, **source):
    exercice = exercice_de(jour)
    if exercice is None or exercice.cloture:
        raise RegleNonRespectee(f"Aucun exercice ouvert au {jour:%d/%m/%Y} pour comptabiliser cette opération.")
    return Ecriture.objects.create(journal=schema.journal, exercice=exercice, date=jour, piece=piece[:50], libelle=libelle[:255],
                                   auteur=utilisateur, **source)


@transaction.atomic
def generer(type_source, identifiant, utilisateur):
    """Propose l'écriture d'une facture ou d'un paiement, en brouillard : une autre personne la contrôle et la valide."""
    from apps.decaissements.models import Facture, Paiement
    from apps.decaissements.regles import repartir
    if utilisateur.role != 'finances':
        raise RegleNonRespectee("La génération des écritures est réservée à l'équipe Finances.")
    deja = {'facture': 'facture_id', 'paiement': 'paiement_id', 'encaissement': 'encaissement_id',
            'avance': 'mission_avance_id', 'regularisation': 'mission_regularisation_id'}.get(type_source)
    if deja is None:
        raise RegleNonRespectee("Opération inconnue.")
    if _actives().filter(**{deja: identifiant}).exists():
        raise RegleNonRespectee("Cette opération a déjà une écriture : contrepassez-la avant d'en générer une nouvelle.")

    if type_source == 'facture':
        facture = Facture.objects.select_related('requisition__bon_commande__fournisseur').get(pk=identifiant)
        requisition, schema = facture.requisition, _schema(Schema.Evenement.FACTURE)
        imputations = list(requisition.imputations.select_related('ligne__projet', 'ligne__compte_charge__compte'))
        sans_compte = [f"{i.ligne.projet.code} {i.ligne.code}" for i in imputations if not hasattr(i.ligne, 'compte_charge')]
        if sans_compte:
            raise RegleNonRespectee("Compte de charge non choisi pour la ou les lignes budgétaires " + ", ".join(sans_compte)
                                    + " : le RAF doit le renseigner dans Schémas comptables.")
        fournisseur = requisition.bon_commande.fournisseur.nom
        ecriture = _nouvelle(schema, facture.date, facture.numero, f"{requisition.reference} {requisition.objet}", utilisateur, facture=facture)
        parts = repartir([i.montant for i in imputations], facture.montant)
        par_compte = {}
        for imputation, part in zip(imputations, parts):
            par_compte.setdefault(imputation.ligne.compte_charge.compte, []).append((imputation.ligne, part))
        # Une ligne générale par compte de charge, ventilée par projet et ligne budgétaire : la charge n'est comptée qu'une fois
        for compte, ventes in par_compte.items():
            ligne = LigneEcriture.objects.create(ecriture=ecriture, compte=compte, libelle=requisition.objet[:255], tiers=fournisseur,
                                                 debit=sum(p for _, p in ventes))
            Ventilation.objects.bulk_create(Ventilation(ligne_ecriture=ligne, projet=lb.projet, ligne_budgetaire=lb, montant=p) for lb, p in ventes)
        LigneEcriture.objects.create(ecriture=ecriture, compte=schema.compte_credit, libelle=f"Facture {facture.numero}", tiers=fournisseur,
                                     credit=facture.montant)
        return ecriture

    if type_source == 'encaissement':
        return _generer_encaissement(Encaissement.objects.select_related('recette', 'compte_tresorerie').get(pk=identifiant), utilisateur)
    if type_source in ('avance', 'regularisation'):
        return _generer_mission(Mission.objects.select_related('missionnaire', 'ligne__compte_charge__compte').get(pk=identifiant),
                                type_source, utilisateur)

    paiement = Paiement.objects.select_related('requisition__bon_commande__fournisseur').get(pk=identifiant)
    if paiement.date_execution is None:
        raise RegleNonRespectee("Ce paiement n'est pas encore exécuté.")
    requisition, schema = paiement.requisition, _schema(SCHEMA_DU_PAIEMENT[paiement.mode])
    fournisseur = requisition.bon_commande.fournisseur.nom
    ecriture = _nouvelle(schema, paiement.date_execution, paiement.reference or requisition.reference,
                         f"Règlement {paiement.get_mode_display().lower()} {requisition.reference}", utilisateur, paiement=paiement)
    LigneEcriture.objects.bulk_create([
        LigneEcriture(ecriture=ecriture, compte=schema.compte_debit, libelle=f"Règlement {requisition.reference}", tiers=fournisseur,
                      debit=paiement.montant),
        LigneEcriture(ecriture=ecriture, compte=schema.compte_credit, libelle=f"Règlement {requisition.reference}", tiers=fournisseur,
                      credit=paiement.montant)])
    return ecriture


def _generer_encaissement(encaissement, utilisateur):
    recette = encaissement.recette
    schema = _schema(f"recette_{recette.nature}")
    ecriture = _nouvelle(schema, encaissement.date, encaissement.reference, f"{recette.reference} {recette.libelle}", utilisateur,
                         encaissement=encaissement)
    LigneEcriture.objects.create(ecriture=ecriture, compte=encaissement.compte_tresorerie.compte, libelle=recette.libelle[:255],
                                 tiers=recette.tiers, debit=encaissement.montant)
    produit = LigneEcriture.objects.create(ecriture=ecriture, compte=schema.compte_credit, libelle=recette.libelle[:255],
                                           tiers=recette.tiers, credit=encaissement.montant)
    if produit.compte.classe in CLASSES_ANALYTIQUES:
        Ventilation.objects.create(ligne_ecriture=produit, projet=recette.projet, montant=encaissement.montant)
    return ecriture


def _generer_mission(mission, moment, utilisateur):
    """Avance : débit avance à justifier, crédit trésorerie. Régularisation : charge justifiée, solde de l'avance, reliquat ou complément."""
    schema = _schema(Schema.Evenement.AVANCE_MISSION)
    agent = mission.missionnaire.get_full_name() or mission.missionnaire.username
    if moment == 'avance':
        if mission.avance_le is None or not mission.avance:
            raise RegleNonRespectee("Aucune avance versée pour cette mission.")
        ecriture = _nouvelle(schema, mission.avance_le, f"{mission.reference}-AV", f"Avance {mission.reference} {mission.objet}", utilisateur,
                             mission_avance=mission)
        LigneEcriture.objects.bulk_create([
            LigneEcriture(ecriture=ecriture, compte=schema.compte_debit, libelle="Avance à justifier", tiers=agent, debit=mission.avance),
            LigneEcriture(ecriture=ecriture, compte=mission.compte_avance.compte, libelle="Avance à justifier", tiers=agent, credit=mission.avance)])
        return ecriture
    if mission.statut != Mission.Statut.REGULARISEE:
        raise RegleNonRespectee("La mission n'est pas encore régularisée.")
    if not hasattr(mission.ligne, 'compte_charge'):
        raise RegleNonRespectee(f"Compte de charge non choisi pour la ligne budgétaire {mission.ligne.code} : le RAF doit le renseigner dans Schémas comptables.")
    ecriture = _nouvelle(schema, mission.regularise_le, f"{mission.reference}-REG", f"Régularisation {mission.reference} {mission.objet}", utilisateur,
                         mission_regularisation=mission)
    if mission.depenses:
        charge = LigneEcriture.objects.create(ecriture=ecriture, compte=mission.ligne.compte_charge.compte, libelle=mission.objet[:255],
                                              tiers=agent, debit=mission.depenses)
        Ventilation.objects.create(ligne_ecriture=charge, projet=mission.projet, ligne_budgetaire=mission.ligne, montant=mission.depenses)
    if mission.avance:
        LigneEcriture.objects.create(ecriture=ecriture, compte=schema.compte_debit, libelle="Solde de l'avance", tiers=agent, credit=mission.avance)
    ecart = mission.avance - (mission.depenses or 0)
    if ecart:
        LigneEcriture.objects.create(ecriture=ecriture, compte=mission.compte_regularisation.compte, tiers=agent,
                                     libelle="Reliquat reversé" if ecart > 0 else "Complément remboursé",
                                     debit=max(ecart, 0), credit=max(-ecart, 0))
    return ecriture


def analytique(exercice, du, au):
    """Balance analytique (CDC §11.3) : charges et produits par projet et ligne budgétaire, et rapprochement avec le général."""
    validees = Q(ligne_ecriture__ecriture__exercice=exercice, ligne_ecriture__ecriture__statut=Ecriture.Statut.VALIDEE,
                 ligne_ecriture__ecriture__date__gte=du, ligne_ecriture__ecriture__date__lte=au)
    groupes = Ventilation.objects.filter(validees).values(
        'projet', 'projet__code', 'projet__intitule', 'ligne_budgetaire__code', 'ligne_budgetaire__libelle',
        'ligne_ecriture__compte__numero', 'ligne_ecriture__compte__intitule', 'ligne_ecriture__compte__classe').annotate(
        debit=Sum('montant', filter=Q(ligne_ecriture__debit__gt=0)), credit=Sum('montant', filter=Q(ligne_ecriture__credit__gt=0)))
    projets = {}
    for g in groupes:
        cle = g['projet']
        projet = projets.setdefault(cle, {'projet': cle, 'code': g['projet__code'] or 'HORS PROJET',
                                          'intitule': g['projet__intitule'] or 'Fonctionnement général', 'lignes': [], 'charges': 0, 'produits': 0})
        net = (g['debit'] or 0) - (g['credit'] or 0)
        projet['lignes'].append({'ligne_budgetaire': g['ligne_budgetaire__code'] or '', 'libelle_ligne': g['ligne_budgetaire__libelle'] or '',
                                 'compte': g['ligne_ecriture__compte__numero'], 'intitule': g['ligne_ecriture__compte__intitule'],
                                 'charge': net if g['ligne_ecriture__compte__classe'] == 6 else 0,
                                 'produit': -net if g['ligne_ecriture__compte__classe'] == 7 else 0})
        projet['charges' if g['ligne_ecriture__compte__classe'] == 6 else 'produits'] += net if g['ligne_ecriture__compte__classe'] == 6 else -net
    general = LigneEcriture.objects.filter(ecriture__exercice=exercice, ecriture__statut=Ecriture.Statut.VALIDEE, ecriture__date__gte=du,
                                           ecriture__date__lte=au, compte__classe__in=CLASSES_ANALYTIQUES).aggregate(
        charges=Sum('debit', filter=Q(compte__classe=6)), avoirs=Sum('credit', filter=Q(compte__classe=6)),
        produits=Sum('credit', filter=Q(compte__classe=7)), annulations=Sum('debit', filter=Q(compte__classe=7)))
    total_general = {'charges': (general['charges'] or 0) - (general['avoirs'] or 0),
                     'produits': (general['produits'] or 0) - (general['annulations'] or 0)}
    total_analytique = {cle: sum(p[cle] for p in projets.values()) for cle in ['charges', 'produits']}
    return {'projets': sorted(projets.values(), key=lambda p: (p['projet'] is None, p['code'])),
            'general': total_general, 'analytique': total_analytique,
            'rapproche': total_general == total_analytique}
