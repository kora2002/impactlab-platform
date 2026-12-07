from datetime import timedelta
from decimal import Decimal

from django.db.models import Sum

from .models import Absence, FeuilleTemps, Reglage

Feuille, Statut = FeuilleTemps.Statut, Absence.Statut


def reglage():
    return Reglage.objects.get_or_create(pk=1)[0]


def jours_ouvrables(debut, fin):
    """Du lundi au samedi : les dimanches ne comptent pas (jours fériés non déduits)."""
    return sum(1 for n in range((fin - debut).days + 1) if (debut + timedelta(n)).weekday() != 6)


def fin_de_mois(mois):
    return (mois.replace(day=28) + timedelta(days=4)).replace(day=1) - timedelta(days=1)


# ─── Congés ───────────────────────────────────────────────────────────────────

def mois_de_service(agent, jour):
    """Mois complets de l'entrée à `jour` (ou à la sortie)."""
    fin, debut = min(jour, agent.date_sortie or jour), agent.date_entree
    return max((fin.year - debut.year) * 12 + fin.month - debut.month - (fin.day < debut.day), 0)


def solde(agent, jour, regl):
    """Acquis + ajustements − congés annuels validés (y compris ceux à venir)."""
    acquis = mois_de_service(agent, jour) * regl.jours_par_mois
    ajuste = agent.ajustements.aggregate(t=Sum('jours'))['t'] or Decimal(0)
    pris = agent.absences.filter(type=Absence.Type.CONGE, statut=Statut.VALIDEE).aggregate(t=Sum('jours'))['t'] or 0
    return {'acquis': float(acquis), 'ajustements': float(ajuste), 'pris': pris, 'solde': float(acquis + ajuste - pris)}


# ─── Décisions ────────────────────────────────────────────────────────────────

def peut_decider(utilisateur, agent):
    """La Direction ou le supérieur direct de l'agent, jamais l'agent lui-même."""
    if agent.compte_id == utilisateur.id:
        return False
    return utilisateur.role == 'direction' or bool(agent.superieur and agent.superieur.compte_id == utilisateur.id)


def soumettre(feuille):
    if feuille.statut not in (Feuille.BROUILLON, Feuille.REJETEE):
        raise ValueError("Cette feuille est déjà soumise ou validée.")
    if not feuille.lignes.exists():
        raise ValueError("Une feuille vide ne se soumet pas.")
    feuille.statut, feuille.note = Feuille.SOUMISE, ''
    feuille.save(update_fields=['statut', 'note'])


def decider_feuille(feuille, decision, utilisateur, jour, note=''):
    if feuille.statut != Feuille.SOUMISE:
        raise ValueError("Seule une feuille soumise se valide ou se rejette.")
    valider = decision == 'valider'
    if not valider and not note.strip():
        raise ValueError("Indiquez le motif du rejet.")
    feuille.statut = Feuille.VALIDEE if valider else Feuille.REJETEE
    feuille.note = '' if valider else note.strip()
    feuille.validee_par, feuille.validee_le = (utilisateur, jour) if valider else (None, None)
    feuille.save()


def decider_absence(absence, decision, utilisateur, jour, note=''):
    """decision : valider, refuser (motif obligatoire) ou annuler, tant que la demande n'est pas traitée."""
    if absence.statut != Statut.DEMANDEE:
        raise ValueError("Cette demande a déjà été traitée.")
    if decision == 'refuser' and not note.strip():
        raise ValueError("Indiquez le motif du refus.")
    absence.statut = {'valider': Statut.VALIDEE, 'refuser': Statut.REFUSEE, 'annuler': Statut.ANNULEE}[decision]
    absence.note, absence.decide_par, absence.decide_le = note.strip(), utilisateur, jour
    absence.save()


# ─── Coût salarial imputé aux projets ─────────────────────────────────────────

def cout_mensuel(agent, mois, regl):
    """Brut du contrat le plus récent qui recoupe le mois, charges patronales comprises ; None sans contrat."""
    # shortcut: pas de prorata pour un mois incomplet (entrée, sortie, avenant en cours de mois) ; à revoir avec la paie
    contrat = agent.contrats.filter(debut__lte=fin_de_mois(mois)).exclude(fin__lt=mois).order_by('-debut', '-id').first()
    return None if contrat is None else round(contrat.salaire_brut * (1 + regl.taux_charges / 100))


def imputation_feuille(feuille, regl):
    """[(ligne, montant)] : le coût du mois réparti au prorata des heures ; montant None sans contrat."""
    lignes = list(feuille.lignes.all())
    total, cout = sum(l.heures for l in lignes), cout_mensuel(feuille.agent, feuille.mois, regl)
    return [(l, None if cout is None or not total else round(cout * l.heures / total)) for l in lignes]


def imputation(du, au, regl):
    """Feuilles validées des mois `du` à `au` (1ers du mois) : heures, coût et agents par projet, « hors projet » en dernier."""
    par_projet, sans_contrat = {}, set()
    feuilles = (FeuilleTemps.objects.filter(statut=Feuille.VALIDEE, mois__gte=du, mois__lte=au)
                .select_related('agent').prefetch_related('lignes__projet'))
    for feuille in feuilles:
        for ligne, montant in imputation_feuille(feuille, regl):
            p = par_projet.setdefault(ligne.projet_id, {'projet': ligne.projet_id, 'code': ligne.projet.code if ligne.projet else None,
                                                        'heures': Decimal(0), 'cout': 0, 'agents': set()})
            p['heures'] += ligne.heures
            p['cout'] += montant or 0
            p['agents'].add(feuille.agent_id)
            if montant is None:
                sans_contrat.add(str(feuille.agent))
    lignes = [{**p, 'heures': float(p['heures']), 'agents': len(p['agents'])}
              for p in sorted(par_projet.values(), key=lambda p: (p['code'] is None, p['code'] or ''))]
    return {'du': du, 'au': au, 'taux_charges': float(regl.taux_charges), 'lignes': lignes, 'sans_contrat': sorted(sans_contrat),
            'heures': sum(l['heures'] for l in lignes), 'cout': sum(l['cout'] for l in lignes)}
