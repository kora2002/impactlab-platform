from datetime import date
from decimal import ROUND_HALF_UP, Decimal

from django.db.models import Sum

from .models import Livrable, Mission, Reglage

PAYEE = 'payee'


def reglage():
    return Reglage.objects.get_or_create(pk=1)[0]


def cnps_valide(intervenant, jour=None):
    return bool(intervenant.cnps_validite and intervenant.cnps_validite >= (jour or date.today()))


def en_retard(livrable, jour=None):
    return livrable.statut in (Livrable.Statut.ATTENDU, Livrable.Statut.REJETE) and livrable.echeance < (jour or date.today())


def total_livrables(mission, sauf=None):
    """Montants des livrables de la mission, sans compter le livrable `sauf` (celui qu'on modifie)."""
    livrables = mission.livrables.exclude(pk=sauf.pk) if sauf and sauf.pk else mission.livrables.all()
    return livrables.aggregate(t=Sum('montant'))['t'] or 0


def retenue(livrable):
    """Montant × taux figé à la validation, arrondi au franc (demi-franc vers le haut) ; zéro tant que le livrable n'est pas validé."""
    if livrable.statut != Livrable.Statut.VALIDE or livrable.taux_retenue is None:
        return 0
    return int((livrable.montant * livrable.taux_retenue / 100).quantize(Decimal('1'), rounding=ROUND_HALF_UP))


def note_moyenne(intervenant):
    notes = [m.note for m in intervenant.missions.all() if m.note]
    return round(sum(notes) / len(notes), 1) if notes else None


def motif_refus_lien(livrable, requisition, jour=None):
    """Raison pour laquelle le livrable ne peut pas être lié à cette réquisition, ou None."""
    if livrable.statut != Livrable.Statut.VALIDE:
        return "Seul un livrable validé par le point focal peut être payé."
    if not cnps_valide(livrable.mission.intervenant, jour):
        return "L'attestation CNPS de l'intervenant manque ou a expiré."
    if requisition.statut == 'rejetee':
        return "Cette réquisition a été rejetée."
    if livrable.mission.projet_id and requisition.projet_id != livrable.mission.projet_id:
        return "Cette réquisition est imputée à un autre projet que la mission."
    return None


def ligne_honoraires(mission):
    valides = [l for l in mission.livrables.all() if l.statut == Livrable.Statut.VALIDE]
    valide = sum(l.montant for l in valides)
    ret = sum(retenue(l) for l in valides)
    paye = sum(l.montant - retenue(l) for l in valides if l.requisition_id and l.requisition.statut == PAYEE)
    return {"mission": mission.id, "intitule": mission.intitule, "intervenant": mission.intervenant_id,
            "intervenant_nom": mission.intervenant.nom, "projet_code": mission.projet.code if mission.projet_id else None,
            "statut": mission.statut, "honoraires": mission.honoraires, "valide": valide, "retenue": ret,
            "net": valide - ret, "paye": paye, "reste": valide - ret - paye}


def honoraires():
    missions = (Mission.objects.exclude(statut=Mission.Statut.ANNULEE)
                .select_related('intervenant', 'projet').prefetch_related('livrables__requisition'))
    lignes = [ligne_honoraires(m) for m in missions]
    champs = ("honoraires", "valide", "retenue", "net", "paye", "reste")
    return {"lignes": lignes, "totaux": {c: sum(l[c] for l in lignes) for c in champs}, "taux_retenue": reglage().taux_retenue}
