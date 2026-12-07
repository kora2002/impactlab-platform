"""Règles du circuit de décaissement, lots D1 et D2 (cahier des charges IMPACT'LAB 360 : M17-02, M18-01 à M18-06, §10, §12.3)."""
from collections import defaultdict
from datetime import date

from django.db import IntegrityError, transaction
from django.db.models import Q, Sum
from django.utils.dateparse import parse_date
from rest_framework.exceptions import ValidationError

from apps.ethique.regles import conflit
from apps.notifications.models import Notification
from apps.notifications.services import fcfa, notifier, par_role

from .models import (
    BonCommande, Decision, Facture, Fournisseur, Imputation, LigneBudgetaire, MouvementCaisse, Offre, Paiement, Reception,
    Requisition, Signature,
)

# Seuils du manuel (VIII.1, VIII.2), en FCFA ; à rendre paramétrables avec le moteur de règles M04
SEUIL_APPROBATION_RENFORCEE = 50_000   # au-delà, une deuxième personne de la Direction approuve
SEUIL_GRE_A_GRE = 250_000              # jusque-là une offre suffit ; au-delà, au moins trois
SEUIL_APPEL_OFFRES = 5_000_000         # au-delà, consultation restreinte ou appel d'offres
SEUIL_COMMISSION = 250_000             # au-delà, une commission réceptionne et signe un procès-verbal
SEUIL_ESPECES = 250_000                # au-delà, chèque ou virement avec double signature (manuel VI.4)
FONDS_DE_CAISSE = 100_000              # en dessous, la caisse est à réapprovisionner
PLAFOND_CAISSE = 500_000               # au-dessus, l'excédent va en banque

Statut, Etape, Sens = Requisition.Statut, Decision.Etape, Decision.Sens
RESERVE = [Statut.VERIFIEE, Statut.OFFRE_RETENUE, Statut.APPROUVEE]   # budget réservé, pas encore commandé
ENGAGE = [Statut.COMMANDEE, Statut.RECUE, Statut.FACTUREE, Statut.PAYEE]    # bon de commande signé


# ─── Calculs ──────────────────────────────────────────────────────────────────

def mois_suivants(premier, nombre):
    """Les `nombre` mois à partir de `premier`, au format AAAA-MM."""
    annee, mois = premier.year, premier.month
    for _ in range(nombre):
        yield f"{annee}-{mois:02d}"
        annee, mois = (annee + 1, 1) if mois == 12 else (annee, mois + 1)


def echeancier(besoins):
    """Montant par mois (AAAA-MM), trié : chaque besoin pèse quantité × prix unitaire sur chacun de ses mois."""
    total = defaultdict(int)
    for besoin in besoins:
        for mois in mois_suivants(besoin.premier_mois, besoin.nb_mois):
            total[mois] += besoin.quantite * besoin.prix_unitaire
    return dict(sorted(total.items()))


def montant_total(besoins):
    return sum(besoin.montant for besoin in besoins)


def approbations_requises(montant):
    return 2 if montant > SEUIL_APPROBATION_RENFORCEE else 1


def offres_requises(montant):
    return 1 if montant <= SEUIL_GRE_A_GRE else 3


def repartir(montants, total):
    """Répartit `total` au prorata de `montants` (entiers) ; l'arrondi tombe sur la plus grosse part."""
    somme = sum(montants)
    parts = [m * total // somme for m in montants]
    parts[montants.index(max(montants))] += total - sum(parts)
    return parts


def situation(ligne, sauf=None):
    """Prévu, réservé, engagé, liquidé et disponible d'une ligne budgétaire (M17-02)."""
    imputations = Imputation.objects.filter(ligne=ligne)
    if sauf is not None:
        imputations = imputations.exclude(requisition=sauf)
    sommes = imputations.aggregate(
        reserve=Sum('montant', filter=Q(requisition__statut__in=RESERVE)),
        engage=Sum('montant', filter=Q(requisition__statut__in=ENGAGE)),
    )
    reserve, engage = sommes['reserve'] or 0, sommes['engage'] or 0
    # La part de la ligne dans la facture suit sa part dans le bon de commande
    parts = {statut: 0 for statut in (Statut.FACTUREE, Statut.PAYEE)}
    for imp in imputations.filter(requisition__statut__in=parts).select_related('requisition__facture', 'requisition__bon_commande'):
        parts[imp.requisition.statut] += imp.montant * imp.requisition.facture.montant // imp.requisition.bon_commande.montant
    paye = parts[Statut.PAYEE]
    return {'prevu': ligne.montant_prevu, 'reserve': reserve, 'engage': engage, 'liquide': parts[Statut.FACTUREE] + paye,
            'paye': paye, 'disponible': ligne.montant_prevu - reserve - engage}


def approbateurs(requisition):
    """Personnes qui ont approuvé depuis la dernière vérification (un renvoi remet le compteur à zéro)."""
    derniere = requisition.decisions.filter(etape=Etape.VERIFICATION, sens=Sens.VALIDEE).order_by('-id').first()
    if derniere is None:
        return []
    return [decision.auteur for decision in requisition.decisions.filter(
        etape=Etape.APPROBATION, sens=Sens.VALIDEE, id__gt=derniere.id).select_related('auteur')]


def verificateur(requisition):
    derniere = requisition.decisions.filter(etape=Etape.VERIFICATION, sens=Sens.VALIDEE).order_by('-id').first()
    return derniere.auteur if derniere else None


def auteur_du_choix(requisition):
    """Personne qui a retenu l'offre (dernière décision de mise en concurrence)."""
    derniere = requisition.decisions.filter(etape=Etape.CONSULTATION, sens=Sens.VALIDEE).order_by('-id').first()
    return derniere.auteur if derniere else None


def actions_permises(requisition, utilisateur):
    """Ce que la personne connectée peut faire sur cette demande, pour l'affichage des boutons."""
    statut, role = requisition.statut, utilisateur.role
    est_demandeur = requisition.demandeur_id == utilisateur.id
    if statut == Statut.BROUILLON:
        return ['modifier', 'soumettre', 'supprimer'] if est_demandeur else []
    if statut == Statut.SOUMISE and role == 'finances' and not est_demandeur:
        return ['verifier', 'renvoyer', 'rejeter']
    # Ordre du circuit : vérification finance, mise en concurrence, puis approbation sur l'offre retenue
    if statut == Statut.VERIFIEE and role == 'finances' and not est_demandeur:
        return ['offre', 'retenir', 'renvoyer', 'rejeter']
    if statut == Statut.OFFRE_RETENUE and role == 'direction' and not est_demandeur:
        deja = utilisateur in approbateurs(requisition) or utilisateur == verificateur(requisition)
        return ['renvoyer', 'rejeter'] if deja else ['approuver', 'renvoyer', 'rejeter']
    if statut == Statut.APPROUVEE and role == 'direction' and not est_demandeur \
            and utilisateur != auteur_du_choix(requisition):
        return ['commander']
    if statut == Statut.COMMANDEE and (est_demandeur or role == 'finances'):
        return ['receptionner']
    if statut == Statut.RECUE and role == 'finances':
        return ['facturer']
    if statut == Statut.FACTUREE and not est_demandeur:
        paiement = getattr(requisition, 'paiement', None)
        actions = ['preparer_paiement'] if role == 'finances' and (paiement is None or not paiement.signatures.exists()) else []
        if paiement and role in signatures_manquantes(paiement) and not paiement.signatures.filter(signataire=utilisateur).exists():
            actions.append('signer')
        return actions
    return []


# ─── Passages d'étape ─────────────────────────────────────────────────────────

def _exiger(action, requisition, utilisateur):
    if action not in actions_permises(requisition, utilisateur):
        raise ValidationError("Cette action n'est pas possible pour vous à cette étape de la demande.")
    offre = requisition.offres.filter(retenue=True).select_related('fournisseur').first()
    if offre:
        _sans_conflit(utilisateur, offre.fournisseur)


def _sans_conflit(utilisateur, fournisseur):
    """Exclusion M21 : qui a déclaré un conflit d'intérêts sur le fournisseur n'agit pas sur sa commande."""
    if conflit(compte=utilisateur, fournisseur=fournisseur):
        raise ValidationError(f"Vous avez déclaré un conflit d'intérêts avec {fournisseur.nom} : "
                              "une autre personne doit traiter cette demande.")


def _decider(requisition, utilisateur, etape, sens, commentaire="", derogation=False):
    Decision.objects.create(requisition=requisition, auteur=utilisateur, etape=etape, sens=sens,
                            commentaire=commentaire, derogation=derogation)


@transaction.atomic
def soumettre(requisition, utilisateur):
    _exiger('soumettre', requisition, utilisateur)
    besoins = list(requisition.besoins.all())
    if not besoins or montant_total(besoins) <= 0:
        raise ValidationError("Ajoutez au moins un besoin chiffré avant de soumettre la demande.")
    requisition.statut = Statut.SOUMISE
    requisition.save(update_fields=['statut', 'updated_at'])
    _decider(requisition, utilisateur, Etape.SOUMISSION, Sens.VALIDEE)
    notifier(par_role('finances'), "Nouvelle demande à vérifier", f"{requisition.reference} · {requisition.objet}",
             f"/finances/requisitions/{requisition.pk}", Notification.Categorie.DECAISSEMENT, sauf=utilisateur)


@transaction.atomic
def verifier(requisition, utilisateur, imputations, commentaire=""):
    """imputations : liste de {'ligne': id, 'montant': entier}. Remplace les imputations précédentes."""
    _exiger('verifier', requisition, utilisateur)
    if not imputations:
        raise ValidationError("Choisissez au moins une ligne budgétaire.")
    total = montant_total(requisition.besoins.all())
    if sum(int(i['montant']) for i in imputations) != total:
        raise ValidationError(f"La somme des imputations doit être égale au total de la demande ({total} FCFA).")
    ids = [int(i['ligne']) for i in imputations]
    if len(set(ids)) != len(ids):
        raise ValidationError("Une même ligne budgétaire apparaît deux fois.")
    if any(int(i['montant']) <= 0 for i in imputations):
        raise ValidationError("Chaque imputation doit avoir un montant positif.")
    lignes = {ligne.id: ligne for ligne in LigneBudgetaire.objects.filter(id__in=ids, projet=requisition.projet)}
    if len(lignes) != len(ids):
        raise ValidationError("Chaque ligne budgétaire doit appartenir au projet de la demande.")
    depassements = [lignes[int(i['ligne'])].code for i in imputations
                    if int(i['montant']) > situation(lignes[int(i['ligne'])], sauf=requisition)['disponible']]
    if depassements and not commentaire.strip():
        raise ValidationError(
            f"Budget insuffisant sur {', '.join(depassements)} : motivez la dérogation pour continuer.")

    requisition.imputations.all().delete()
    Imputation.objects.bulk_create(Imputation(requisition=requisition, ligne_id=int(i['ligne']), montant=int(i['montant']))
                                   for i in imputations)
    requisition.statut = Statut.VERIFIEE
    requisition.save(update_fields=['statut', 'updated_at'])
    _decider(requisition, utilisateur, Etape.VERIFICATION, Sens.VALIDEE, commentaire, derogation=bool(depassements))


@transaction.atomic
def approuver(requisition, utilisateur, commentaire=""):
    _exiger('approuver', requisition, utilisateur)
    _decider(requisition, utilisateur, Etape.APPROBATION, Sens.VALIDEE, commentaire)
    if len(approbateurs(requisition)) >= approbations_requises(montant_a_approuver(requisition)):
        requisition.statut = Statut.APPROUVEE
        requisition.save(update_fields=['statut', 'updated_at'])


def montant_a_approuver(requisition):
    """Le montant de l'offre retenue ; à défaut, l'estimation de la demande."""
    retenue = requisition.offres.filter(retenue=True).first()
    return retenue.montant if retenue else montant_total(requisition.besoins.all())


def _etape_en_cours(requisition):
    return {Statut.SOUMISE: Etape.VERIFICATION, Statut.VERIFIEE: Etape.CONSULTATION}.get(requisition.statut, Etape.APPROBATION)


@transaction.atomic
def renvoyer(requisition, utilisateur, commentaire=""):
    _exiger('renvoyer', requisition, utilisateur)
    if not commentaire.strip():
        raise ValidationError("Indiquez ce qu'il faut corriger.")
    _decider(requisition, utilisateur, _etape_en_cours(requisition), Sens.RENVOYEE, commentaire)
    requisition.imputations.all().delete()
    requisition.offres.all().delete()  # la demande corrigée sera de nouveau vérifiée puis mise en concurrence
    requisition.statut = Statut.BROUILLON
    requisition.save(update_fields=['statut', 'updated_at'])
    notifier([requisition.demandeur], "Demande renvoyée pour correction",
             f"{requisition.reference} · {commentaire.strip()}", f"/finances/requisitions/{requisition.pk}",
             Notification.Categorie.DECAISSEMENT, sauf=utilisateur)


@transaction.atomic
def rejeter(requisition, utilisateur, commentaire=""):
    _exiger('rejeter', requisition, utilisateur)
    if not commentaire.strip():
        raise ValidationError("Indiquez le motif du rejet.")  # M18-02 : motif obligatoire
    _decider(requisition, utilisateur, _etape_en_cours(requisition), Sens.REJETEE, commentaire)
    requisition.imputations.all().delete()
    requisition.statut = Statut.REJETEE
    requisition.save(update_fields=['statut', 'updated_at'])
    notifier([requisition.demandeur], "Demande rejetée",
             f"{requisition.reference} · {commentaire.strip()}", f"/finances/requisitions/{requisition.pk}",
             Notification.Categorie.DECAISSEMENT, sauf=utilisateur)


# ─── Lot D2 : mise en concurrence, bon de commande, réception, facture ────────

def _entier(valeur, libelle):
    try:
        return int(valeur)
    except (TypeError, ValueError):
        raise ValidationError(f"Indiquez {libelle} en FCFA, sans espace ni décimale.")


def _date(valeur, libelle, defaut=None):
    jour = parse_date(str(valeur)) if valeur else defaut
    if jour is None:
        raise ValidationError(f"Indiquez {libelle}.")
    return jour


def ajouter_offre(requisition, utilisateur, fournisseur=None, montant=None, delai=""):
    _exiger('offre', requisition, utilisateur)
    fournisseur = Fournisseur.objects.filter(pk=fournisseur).first()
    if fournisseur is None:
        raise ValidationError("Choisissez un fournisseur.")
    if fournisseur.liste_noire:
        raise ValidationError(f"{fournisseur.nom} est sur liste noire : son offre ne peut pas être retenue.")
    montant = _entier(montant, "le montant de l'offre")
    if montant <= 0:
        raise ValidationError("Le montant de l'offre doit être positif.")
    try:
        with transaction.atomic():
            Offre.objects.create(requisition=requisition, fournisseur=fournisseur, montant=montant, delai=delai or "")
    except IntegrityError:
        raise ValidationError(f"{fournisseur.nom} a déjà une offre sur cette demande.")


def retirer_offre(offre, utilisateur):
    _exiger('offre', offre.requisition, utilisateur)
    offre.delete()


@transaction.atomic
def retenir(requisition, utilisateur, offre=None, commentaire=""):
    _exiger('retenir', requisition, utilisateur)
    offres = list(requisition.offres.select_related('fournisseur'))
    total = montant_total(requisition.besoins.all())
    requises = offres_requises(total)
    if len(offres) < requises:
        raise ValidationError(f"Au-delà de {SEUIL_GRE_A_GRE:,} FCFA, il faut au moins {requises} offres : "
                              f"{len(offres)} enregistrée(s).".replace(",", " "))
    choisie = next((o for o in offres if str(o.id) == str(offre)), None)
    if choisie is None:
        raise ValidationError("Choisissez l'offre retenue.")
    _sans_conflit(utilisateur, choisie.fournisseur)
    if choisie.fournisseur.liste_noire:
        raise ValidationError(f"{choisie.fournisseur.nom} est sur liste noire.")
    if choisie.montant > total:
        raise ValidationError("L'offre dépasse le montant vérifié : renvoyez la demande pour révision ou choisissez une autre offre.")
    if choisie.montant > min(o.montant for o in offres) and not commentaire.strip():
        raise ValidationError("Ce n'est pas l'offre la moins chère : justifiez le choix en commentaire.")
    requisition.offres.update(retenue=False)
    Offre.objects.filter(pk=choisie.pk).update(retenue=True)
    requisition.statut = Statut.OFFRE_RETENUE
    requisition.save(update_fields=['statut', 'updated_at'])
    _decider(requisition, utilisateur, Etape.CONSULTATION, Sens.VALIDEE,
             commentaire or f"Offre retenue : {choisie.fournisseur.nom}, {choisie.montant} FCFA")
    notifier(par_role('direction'), "Demande à approuver",
             f"{requisition.reference} · offre retenue : {choisie.fournisseur.nom}, {fcfa(choisie.montant)}",
             f"/finances/requisitions/{requisition.pk}", Notification.Categorie.DECAISSEMENT, sauf=utilisateur)


@transaction.atomic
def commander(requisition, utilisateur, commentaire=""):
    """Bon de commande : le montant de l'offre retenue devient l'engagement, réparti au prorata des imputations."""
    _exiger('commander', requisition, utilisateur)
    offre = requisition.offres.select_related('fournisseur').get(retenue=True)
    bon = BonCommande.objects.create(requisition=requisition, fournisseur=offre.fournisseur,
                                     montant=offre.montant, signataire=utilisateur)
    imputations = list(requisition.imputations.all())
    for imputation, part in zip(imputations, repartir([i.montant for i in imputations], offre.montant)):
        imputation.montant = part
    Imputation.objects.bulk_update(imputations, ['montant'])
    requisition.statut = Statut.COMMANDEE
    requisition.save(update_fields=['statut', 'updated_at'])
    _decider(requisition, utilisateur, Etape.COMMANDE, Sens.VALIDEE, commentaire or f"{bon.numero} signé")


@transaction.atomic
def receptionner(requisition, utilisateur, date=None, observations="", commission=""):
    _exiger('receptionner', requisition, utilisateur)
    if requisition.bon_commande.montant > SEUIL_COMMISSION and not (commission or "").strip():
        raise ValidationError("Au-delà de 250 000 FCFA, indiquez les membres de la commission de réception.")
    Reception.objects.create(requisition=requisition, date=_date(date, "la date de réception", defaut=_aujourd_hui()),
                             observations=observations or "", commission=commission or "", auteur=utilisateur)
    requisition.statut = Statut.RECUE
    requisition.save(update_fields=['statut', 'updated_at'])
    _decider(requisition, utilisateur, Etape.RECEPTION, Sens.VALIDEE, observations or "")


@transaction.atomic
def facturer(requisition, utilisateur, numero="", date=None, montant=None):
    _exiger('facturer', requisition, utilisateur)
    if not (numero or "").strip():
        raise ValidationError("Indiquez le numéro de la facture du fournisseur.")
    montant = _entier(montant, "le montant de la facture")
    if not 0 < montant <= requisition.bon_commande.montant:
        raise ValidationError("Le montant de la facture doit être positif et ne pas dépasser le bon de commande.")
    Facture.objects.create(requisition=requisition, numero=numero.strip(), date=_date(date, "la date de la facture"),
                           montant=montant, auteur=utilisateur)
    requisition.statut = Statut.FACTUREE
    requisition.save(update_fields=['statut', 'updated_at'])
    _decider(requisition, utilisateur, Etape.FACTURE, Sens.VALIDEE, f"Facture {numero.strip()}")
    notifier(par_role('finances'), "Facture à payer", f"{requisition.reference} · facture {numero.strip()}, {fcfa(montant)}",
             f"/finances/requisitions/{requisition.pk}", Notification.Categorie.DECAISSEMENT, sauf=utilisateur)


# ─── Lot D3 : paiement et caisse ──────────────────────────────────────────────

def signatures_requises(paiement):
    """Espèces : visa préalable de la Direction. Chèque ou virement : Direction et Finances (statuts, art. 26)."""
    return ['direction'] if paiement.mode == Paiement.Mode.ESPECES else ['direction', 'finances']


def signatures_manquantes(paiement):
    faites = set(paiement.signatures.values_list('qualite', flat=True))
    return [qualite for qualite in signatures_requises(paiement) if qualite not in faites]


def delai_traitement(paiement):
    """Jours entre la soumission de la demande et l'exécution du paiement (KPI du cockpit)."""
    soumissions = [decision.date for decision in paiement.requisition.decisions.all()
                   if decision.etape == Etape.SOUMISSION]
    depart = (min(soumissions) if soumissions else paiement.requisition.created_at).date()
    return (paiement.date_execution - depart).days


def solde_caisse():
    sommes = MouvementCaisse.objects.aggregate(entrees=Sum('montant', filter=Q(sens='entree')),
                                               sorties=Sum('montant', filter=Q(sens='sortie')))
    return (sommes['entrees'] or 0) - (sommes['sorties'] or 0)


def alertes_caisse(solde):
    alertes = []
    if solde < FONDS_DE_CAISSE:
        alertes.append(f"Solde sous le fonds de caisse ({FONDS_DE_CAISSE:,} FCFA) : réapprovisionnez la caisse.".replace(",", " "))
    if solde > PLAFOND_CAISSE:
        alertes.append(f"Solde au-dessus du plafond ({PLAFOND_CAISSE:,} FCFA) : déposez l'excédent en banque.".replace(",", " "))
    return alertes


@transaction.atomic
def preparer_paiement(requisition, utilisateur, mode="", reference=""):
    _exiger('preparer_paiement', requisition, utilisateur)
    if mode not in Paiement.Mode.values:
        raise ValidationError("Choisissez le mode de paiement.")
    reference = (reference or "").strip()
    montant = requisition.facture.montant
    if mode == Paiement.Mode.ESPECES:
        if montant > SEUIL_ESPECES:
            raise ValidationError("Au-delà de 250 000 FCFA, le paiement se fait par chèque ou virement, avec double signature.")
        if montant > solde_caisse():
            raise ValidationError("Le solde de la caisse ne couvre pas ce paiement : approvisionnez la caisse ou payez par chèque ou virement.")
    elif not reference:
        raise ValidationError("Indiquez le numéro du chèque ou du virement.")
    Paiement.objects.update_or_create(requisition=requisition, defaults={
        'mode': mode, 'reference': reference, 'montant': montant, 'prepare_par': utilisateur})
    _decider(requisition, utilisateur, Etape.PAIEMENT, Sens.VALIDEE,
             f"Ordre de paiement préparé : {Paiement.Mode(mode).label.lower()}{' n° ' + reference if reference else ''}")
    notifier(par_role('direction', 'finances'), "Paiement à signer",
             f"{requisition.reference} · {Paiement.Mode(mode).label.lower()}, {fcfa(montant)}",
             f"/finances/requisitions/{requisition.pk}", Notification.Categorie.DECAISSEMENT, sauf=utilisateur)


@transaction.atomic
def signer(requisition, utilisateur, commentaire=""):
    """Visa ou signature ; la dernière requise exécute le paiement (sortie de caisse pour les espèces)."""
    _exiger('signer', requisition, utilisateur)
    paiement = requisition.paiement
    if paiement.mode == Paiement.Mode.ESPECES and paiement.montant > solde_caisse():
        raise ValidationError("Le solde de la caisse ne couvre plus ce paiement.")
    Signature.objects.create(paiement=paiement, signataire=utilisateur, qualite=utilisateur.role)
    if signatures_manquantes(paiement):
        _decider(requisition, utilisateur, Etape.PAIEMENT, Sens.VALIDEE, commentaire or "Signature de l'ordre de paiement")
        return
    # shortcut: le paiement est réputé exécuté à la dernière signature (chèque remis, espèces versées), à séparer si la trésorerie le demande
    paiement.date_execution = date.today()
    paiement.save(update_fields=['date_execution'])
    if paiement.mode == Paiement.Mode.ESPECES:
        MouvementCaisse.objects.create(sens=MouvementCaisse.Sens.SORTIE, montant=paiement.montant, requisition=requisition,
                                       libelle=f"{requisition.reference} · {requisition.bon_commande.fournisseur.nom}",
                                       auteur=paiement.prepare_par)
    requisition.statut = Statut.PAYEE
    requisition.save(update_fields=['statut', 'updated_at'])
    _decider(requisition, utilisateur, Etape.PAIEMENT, Sens.VALIDEE,
             commentaire or f"Paiement exécuté ({paiement.get_mode_display().lower()})")
    notifier([requisition.demandeur], "Paiement exécuté",
             f"{requisition.reference} · {paiement.get_mode_display().lower()}, {fcfa(paiement.montant)}",
             f"/finances/requisitions/{requisition.pk}", Notification.Categorie.DECAISSEMENT, sauf=utilisateur)


def approvisionner(utilisateur, montant=None, libelle=""):
    montant = _entier(montant, "le montant")
    if montant <= 0:
        raise ValidationError("Le montant doit être positif.")
    if not (libelle or "").strip():
        raise ValidationError("Indiquez l'origine des fonds (retrait bancaire n°…).")
    return MouvementCaisse.objects.create(sens=MouvementCaisse.Sens.ENTREE, montant=montant, libelle=libelle.strip(), auteur=utilisateur)


def _aujourd_hui():
    return date.today()


ACTIONS = {'soumettre': soumettre, 'verifier': verifier, 'approuver': approuver,
           'renvoyer': renvoyer, 'rejeter': rejeter,
           'retenir': retenir, 'commander': commander, 'receptionner': receptionner, 'facturer': facturer,
           'preparer_paiement': preparer_paiement, 'signer': signer}

# Champs de la requête transmis à chaque action
PARAMETRES = {'soumettre': [], 'verifier': ['imputations', 'commentaire'], 'approuver': ['commentaire'],
              'renvoyer': ['commentaire'], 'rejeter': ['commentaire'], 'retenir': ['offre', 'commentaire'],
              'commander': ['commentaire'], 'receptionner': ['date', 'observations', 'commission'],
              'facturer': ['numero', 'date', 'montant'], 'preparer_paiement': ['mode', 'reference'],
              'signer': ['commentaire']}


# ─── Cockpit : ce qui attend chacun ───────────────────────────────────────────

# L'action qui fait avancer la demande, telle qu'on l'annonce à la personne qui doit la faire
ACTION_PRINCIPALE = [
    ('verifier', "À vérifier"), ('retenir', "À mettre en concurrence"), ('approuver', "À approuver"),
    ('commander', "Bon de commande à signer"), ('receptionner', "Réception à confirmer"), ('facturer', "Facture à saisir"),
    ('signer', "Paiement à signer"), ('preparer_paiement', "Paiement à préparer"),
]
TERMINES = [Statut.BROUILLON, Statut.REJETEE, Statut.PAYEE]


def a_traiter(requisitions, utilisateur):
    """Les demandes sur lesquelles la personne peut faire avancer le circuit, de la plus ancienne à la plus récente."""
    file = []
    for requisition in requisitions.exclude(statut__in=TERMINES).order_by('updated_at'):
        actions = actions_permises(requisition, utilisateur)
        libelle = next((texte for action, texte in ACTION_PRINCIPALE if action in actions), None)
        if libelle:
            file.append({'id': requisition.id, 'reference': requisition.reference, 'objet': requisition.objet,
                         'action': libelle, 'depuis': requisition.updated_at,
                         'demandeur': requisition.demandeur.get_full_name() or requisition.demandeur.username})
    return file


# ─── Montant en lettres (documents de décaissement imprimés) ──────────────────
# Orthographe traditionnelle : « vingt et un », « quatre-vingts », « deux cents », « mille » invariable.

_UNITES = ["zéro", "un", "deux", "trois", "quatre", "cinq", "six", "sept", "huit", "neuf", "dix",
           "onze", "douze", "treize", "quatorze", "quinze", "seize"]
_DIZAINES = {2: "vingt", 3: "trente", 4: "quarante", 5: "cinquante", 6: "soixante"}


def _moins_de_cent(n, pluriel=True):
    if n <= 16:
        return _UNITES[n]
    if n < 20:
        return f"dix-{_UNITES[n - 10]}"
    dizaine, unite = divmod(n, 10)
    if dizaine == 7:
        return "soixante et onze" if n == 71 else f"soixante-{_moins_de_cent(n - 60)}"
    if dizaine == 8:
        return ("quatre-vingts" if pluriel else "quatre-vingt") if unite == 0 else f"quatre-vingt-{_UNITES[unite]}"
    if dizaine == 9:
        return f"quatre-vingt-{_moins_de_cent(n - 80)}"
    base = _DIZAINES[dizaine]
    return base if unite == 0 else f"{base} et un" if unite == 1 else f"{base}-{_UNITES[unite]}"


def _moins_de_mille(n, pluriel=True):
    """pluriel=False devant « mille » : « deux cent mille », « quatre-vingt mille »."""
    centaine, reste = divmod(n, 100)
    if centaine == 0:
        return _moins_de_cent(reste, pluriel)
    tete = "cent" if centaine == 1 else f"{_UNITES[centaine]} cent"
    if reste == 0:
        return f"{tete}s" if centaine > 1 and pluriel else tete
    return f"{tete} {_moins_de_cent(reste, pluriel)}"


def nombre_en_lettres(n):
    if n == 0:
        return "zéro"
    morceaux = []
    for valeur, nom in ((10 ** 9, "milliard"), (10 ** 6, "million")):
        quotient, n = divmod(n, valeur)
        if quotient:
            morceaux.append(f"{_moins_de_mille(quotient)} {nom}{'s' if quotient > 1 else ''}")
    milliers, n = divmod(n, 1000)
    if milliers:
        morceaux.append("mille" if milliers == 1 else f"{_moins_de_mille(milliers, pluriel=False)} mille")
    if n:
        morceaux.append(_moins_de_mille(n))
    return " ".join(morceaux)


def montant_en_lettres(montant):
    """905000 → « Neuf cent cinq mille francs CFA » ; 2000000 → « Deux millions de francs CFA »."""
    montant = int(montant)
    texte = nombre_en_lettres(montant)
    liaison = " de" if montant >= 10 ** 6 and montant % 10 ** 6 == 0 else ""
    return f"{texte[0].upper()}{texte[1:]}{liaison} franc{'s' if montant > 1 else ''} CFA"
