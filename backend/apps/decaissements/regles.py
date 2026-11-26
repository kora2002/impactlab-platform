"""Règles du circuit de décaissement, lot D1 (cahier des charges IMPACT'LAB 360 : M17-02, M18-01, M18-02, §10, §12.3)."""
from collections import defaultdict

from django.db import transaction
from django.db.models import Q, Sum
from rest_framework.exceptions import ValidationError

from .models import Decision, Imputation, LigneBudgetaire, Requisition

# Manuel VIII.1 : au-delà, une deuxième personne de la Direction approuve (approbation renforcée)
SEUIL_APPROBATION_RENFORCEE = 50_000

Statut, Etape, Sens = Requisition.Statut, Decision.Etape, Decision.Sens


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


def situation(ligne, sauf=None):
    """Prévu, réservé (demandes à approuver), engagé (demandes approuvées) et disponible d'une ligne budgétaire."""
    imputations = Imputation.objects.filter(ligne=ligne)
    if sauf is not None:
        imputations = imputations.exclude(requisition=sauf)
    sommes = imputations.aggregate(
        reserve=Sum('montant', filter=Q(requisition__statut=Statut.VERIFIEE)),
        engage=Sum('montant', filter=Q(requisition__statut=Statut.APPROUVEE)),
    )
    reserve, engage = sommes['reserve'] or 0, sommes['engage'] or 0
    return {'prevu': ligne.montant_prevu, 'reserve': reserve, 'engage': engage,
            'disponible': ligne.montant_prevu - reserve - engage}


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


def actions_permises(requisition, utilisateur):
    """Ce que la personne connectée peut faire sur cette demande, pour l'affichage des boutons."""
    statut, role = requisition.statut, utilisateur.role
    est_demandeur = requisition.demandeur_id == utilisateur.id
    if statut == Statut.BROUILLON:
        return ['modifier', 'soumettre', 'supprimer'] if est_demandeur else []
    if statut == Statut.SOUMISE and role == 'finances' and not est_demandeur:
        return ['verifier', 'renvoyer', 'rejeter']
    if statut == Statut.VERIFIEE and role == 'direction' and not est_demandeur:
        deja = utilisateur in approbateurs(requisition) or utilisateur == verificateur(requisition)
        return ['renvoyer', 'rejeter'] if deja else ['approuver', 'renvoyer', 'rejeter']
    return []


# ─── Passages d'étape ─────────────────────────────────────────────────────────

def _exiger(action, requisition, utilisateur):
    if action not in actions_permises(requisition, utilisateur):
        raise ValidationError("Cette action n'est pas possible pour vous à cette étape de la demande.")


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
    if len(approbateurs(requisition)) >= approbations_requises(montant_total(requisition.besoins.all())):
        requisition.statut = Statut.APPROUVEE
        requisition.save(update_fields=['statut', 'updated_at'])


def _etape_en_cours(requisition):
    return Etape.VERIFICATION if requisition.statut == Statut.SOUMISE else Etape.APPROBATION


@transaction.atomic
def renvoyer(requisition, utilisateur, commentaire=""):
    _exiger('renvoyer', requisition, utilisateur)
    if not commentaire.strip():
        raise ValidationError("Indiquez ce qu'il faut corriger.")
    _decider(requisition, utilisateur, _etape_en_cours(requisition), Sens.RENVOYEE, commentaire)
    requisition.imputations.all().delete()
    requisition.statut = Statut.BROUILLON
    requisition.save(update_fields=['statut', 'updated_at'])


@transaction.atomic
def rejeter(requisition, utilisateur, commentaire=""):
    _exiger('rejeter', requisition, utilisateur)
    if not commentaire.strip():
        raise ValidationError("Indiquez le motif du rejet.")  # M18-02 : motif obligatoire
    _decider(requisition, utilisateur, _etape_en_cours(requisition), Sens.REJETEE, commentaire)
    requisition.imputations.all().delete()
    requisition.statut = Statut.REJETEE
    requisition.save(update_fields=['statut', 'updated_at'])


ACTIONS = {'soumettre': soumettre, 'verifier': verifier, 'approuver': approuver,
           'renvoyer': renvoyer, 'rejeter': rejeter}
