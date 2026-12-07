"""Calculs du suivi-évaluation (M25, pilotage) : calendrier, plan de S&E, circuit de validation, suivi des réponses."""
from datetime import timedelta

from apps.planification.calculs import cible_periode
from apps.planification.models import Indicateur
from apps.risques.calculs import ajouter_mois

from .models import Echeance, LignePlan, PlanSE

PART_BUDGET_SE = 0.05   # budget de suivi-évaluation proposé : 5 % du budget du projet (calendrier du CDC)
DELAI_REPONSE = 15      # jours pour répondre à un retour ; shortcut: valeur fixe faute de valeur dans le CDC, la rendre paramétrable si besoin
HORIZON_PROCHE = 30     # jours : une échéance plus proche est signalée « proche »
CRITERES = {"pertinence": "Pertinence", "coherence": "Cohérence", "efficacite": "Efficacité",
            "efficience": "Efficience", "impact": "Impact", "durabilite": "Durabilité"}  # CAD de l'OCDE
TERMINEES = {"realisee", "abandonnee"}
RETOURS_OUVERTS = {"recu", "en_traitement"}
MANQUES = (("methode", "Méthode de collecte manquante"), ("source", "Source manquante"),
           ("frequence", "Fréquence manquante"), ("responsable_id", "Responsable manquant"),
           ("valeur_reference", "Valeur de référence manquante"))

# Circuit du plan : action → (statuts de départ, statut d'arrivée, rôles autorisés)
TRANSITIONS = {
    "soumettre":  ({"brouillon"}, "soumis", {"direction", "merl", "responsable"}),
    "valider-se": ({"soumis"}, "valide_se", {"direction", "merl"}),
    "valider-de": ({"valide_se"}, "valide_de", {"direction"}),
    "renvoyer":   ({"soumis", "valide_se", "valide_de"}, "brouillon", {"direction", "merl"}),
}


def budget_par_defaut(budget_projet):
    return round(budget_projet * PART_BUDGET_SE)


# ─── Calendrier d'évaluation ──────────────────────────────────────────────────

def dates_calendrier(debut, fin):
    """Échéances par défaut d'un projet ; sans date de fin, seules le plan de S&E et la référence sont datables."""
    dates = {"plan_se": debut, "reference": ajouter_mois(debut, 3)}
    if fin:
        if ajouter_mois(debut, 12) <= fin:  # revue à mi-parcours pour les projets d'au moins 12 mois
            dates["mi_parcours"] = debut + (fin - debut) // 2
        dates["finale"] = fin
        for mois in (12, 24, 36):
            dates[f"impact_{mois}"] = ajouter_mois(fin, mois)
    return dates


def generer_calendrier(projet):
    """Crée les échéances manquantes ; celles déjà en place gardent leur date, éventuellement modifiée."""
    existantes = set(projet.echeances_se.values_list("type", flat=True))
    nouvelles = [Echeance(projet=projet, type=type_, date_prevue=jour)
                 for type_, jour in dates_calendrier(projet.date_debut, projet.date_fin).items()
                 if type_ not in existantes]
    Echeance.objects.bulk_create(nouvelles)
    return len(nouvelles)


def etat_echeance(echeance, jour):
    if echeance.date_realisee:
        return "realisee"
    if echeance.date_prevue < jour:
        return "en_retard"
    return "proche" if echeance.date_prevue <= jour + timedelta(days=HORIZON_PROCHE) else "a_venir"


# ─── Plan de S&E ──────────────────────────────────────────────────────────────

def indicateurs_du_projet(projet):
    return (Indicateur.objects.filter(action__projets=projet).prefetch_related("cibles")
            .order_by("action__ordre", "action__id", "id").distinct())


def generer_lignes(plan):
    """Une ligne par indicateur des actions rattachées au projet qui n'est pas encore dans le plan (M25-01)."""
    deja = set(plan.lignes.exclude(indicateur=None).values_list("indicateur_id", flat=True))
    nouvelles = [
        LignePlan(plan=plan, indicateur=indicateur, libelle=indicateur.libelle,
                  valeur_reference=indicateur.reference,
                  cible=cible_periode(indicateur.agregation, {c.annee: c.valeur for c in indicateur.cibles.all()}))
        for indicateur in indicateurs_du_projet(plan.projet) if indicateur.id not in deja]
    LignePlan.objects.bulk_create(nouvelles)
    return len(nouvelles)


def controles_plan(plan):
    lignes = list(plan.lignes.all())
    anomalies = [{"type": libelle, "detail": ligne.libelle}
                 for ligne in lignes for champ, libelle in MANQUES if getattr(ligne, champ) in (None, "")]
    presents = {ligne.indicateur_id for ligne in lignes}
    anomalies += [{"type": "Indicateur du projet absent du plan", "detail": indicateur.libelle}
                  for indicateur in indicateurs_du_projet(plan.projet) if indicateur.id not in presents]
    return anomalies


def appliquer_transition(plan, action, role, jour):
    """Fait avancer le plan dans son circuit. PermissionError si le rôle ne peut pas, ValueError si l'étape est impossible."""
    depart, arrivee, roles = TRANSITIONS[action]
    if role not in roles:
        raise PermissionError("Cette étape n'est pas ouverte à votre rôle.")
    if plan.statut not in depart:
        raise ValueError("Cette étape n'est pas possible depuis le statut actuel du plan.")
    if action == "soumettre" and not plan.lignes.exists():
        raise ValueError("Le plan n'a aucune ligne : générez-les depuis les indicateurs du projet.")
    plan.statut = arrivee
    if action == "valider-se":
        plan.date_validation_se = jour
    elif action == "valider-de":
        plan.date_validation_de = jour
    elif action == "renvoyer":
        plan.date_validation_se = plan.date_validation_de = None
    plan.save()
    return plan


# ─── Évaluations, recommandations, retours ────────────────────────────────────

def note_moyenne(criteres):
    notes = [valeur["note"] for valeur in criteres.values() if valeur and valeur.get("note") is not None]
    return sum(notes) / len(notes) if notes else None


def recommandation_ouverte(r):
    return r.reponse != "rejetee" and r.statut not in TERMINEES


def recommandation_en_retard(r, jour):
    return bool(recommandation_ouverte(r) and r.echeance and r.echeance < jour)


def taux_mise_en_oeuvre(recommandations):
    """Réalisées sur les recommandations acceptées ou partiellement acceptées, hors abandonnées."""
    retenues = [r for r in recommandations if r.reponse in ("acceptee", "partielle") and r.statut != "abandonnee"]
    return sum(r.statut == "realisee" for r in retenues) / len(retenues) if retenues else None


def retour_en_retard(retour, jour):
    return retour.statut in RETOURS_OUVERTS and retour.date_reception + timedelta(days=DELAI_REPONSE) < jour


def delai_reponse(retour):
    return (retour.date_reponse - retour.date_reception).days if retour.date_reponse else None


# ─── Tableau de bord ──────────────────────────────────────────────────────────

def tableau_de_bord(projets, jour):
    """Une ligne par projet. Les projets doivent venir de views.projets_suivis()."""
    lignes = []
    for projet in projets:
        try:
            plan = projet.plan_se
        except PlanSE.DoesNotExist:
            plan = None
        echeances = list(projet.echeances_se.all())
        prochaine = next((e for e in echeances if not e.date_realisee and e.date_prevue >= jour), None)
        recommandations = [r for ev in projet.evaluations.all() for r in ev.recommandations.all()]
        retours = list(projet.retours.all())
        lignes.append({
            "id": projet.id, "code": projet.code, "intitule": projet.intitule,
            "plan": plan.statut if plan else None, "plan_id": plan.id if plan else None,
            "budget_se": plan.budget if plan else None,
            "lignes": len(plan.lignes.all()) if plan else 0,
            "anomalies": len(controles_plan(plan)) if plan else None,
            "prochaine_echeance": prochaine and {
                "type": prochaine.type, "libelle": prochaine.get_type_display(), "date": prochaine.date_prevue},
            "echeances_en_retard": sum(etat_echeance(e, jour) == "en_retard" for e in echeances),
            "evaluations": len(projet.evaluations.all()),
            "recommandations_ouvertes": sum(recommandation_ouverte(r) for r in recommandations),
            "recommandations_en_retard": sum(recommandation_en_retard(r, jour) for r in recommandations),
            "taux_recommandations": taux_mise_en_oeuvre(recommandations),
            "retours_ouverts": sum(r.statut in RETOURS_OUVERTS for r in retours),
            "retours_en_retard": sum(retour_en_retard(r, jour) for r in retours),
        })
    return lignes
