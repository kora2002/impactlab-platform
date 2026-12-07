"""Calculs de la gestion des risques (M28) : cotation, revues, appétence, cartographie, rapport trimestriel.

Les risques passés ici doivent venir de views.risques_complets() : évaluations préchargées et triées par date.
"""
from calendar import monthrange
from datetime import date, timedelta

# Échelle du CDC : 1 à 4 faible, 5 à 9 modéré, 10 à 16 élevé, 20 à 25 critique
SEUILS_NIVEAU = ((4, "faible"), (9, "modere"), (16, "eleve"))
PERIODICITE = {"faible": 12, "modere": 6, "eleve": 3, "critique": 1}  # mois entre deux revues
ESCALADE = {"eleve": "Direction", "critique": "Direction et PCA, information du CA"}  # circuit « risque élevé / critique »
TERMINES = {"faite", "mise_en_oeuvre", "abandonnee"}  # statuts qui sortent une action ou une recommandation du suivi


def niveau(score):
    return next((nom for borne, nom in SEUILS_NIVEAU if score <= borne), "critique")


def ajouter_mois(jour, mois):
    """Même jour, mois plus tard ; ramené au dernier jour du mois quand il n'existe pas (31/01 + 1 → 28/02)."""
    rang = jour.month - 1 + mois
    annee, mois_ = jour.year + rang // 12, rang % 12 + 1
    return date(annee, mois_, min(jour.day, monthrange(annee, mois_)[1]))


def cotation(probabilite, impact):
    if probabilite is None or impact is None:
        return None
    score = probabilite * impact
    return {"probabilite": probabilite, "impact": impact, "score": score, "niveau": niveau(score)}


def evaluations_a(risque, jour):
    return [e for e in risque.evaluations.all() if e.date <= jour]


def score_a(risque, jour):
    evaluations = evaluations_a(risque, jour)
    return evaluations[-1].probabilite_residuelle * evaluations[-1].impact_residuel if evaluations else None


def etat(risque, jour, seuils):
    """Cotation du risque au jour donné, tendance, prochaine revue, appétence et escalade.

    seuils : {id de catégorie: score maximal toléré} de la politique en vigueur.
    """
    evaluations = evaluations_a(risque, jour)
    derniere = evaluations[-1] if evaluations else None
    residuel = derniere and cotation(derniere.probabilite_residuelle, derniere.impact_residuel)
    tendance = None
    if len(evaluations) >= 2:
        avant = evaluations[-2].probabilite_residuelle * evaluations[-2].impact_residuel
        tendance = "hausse" if residuel["score"] > avant else "baisse" if residuel["score"] < avant else "stable"
    prochaine = derniere and ajouter_mois(derniere.date, PERIODICITE[residuel["niveau"]])
    seuil = seuils.get(risque.categorie_id)
    actif = risque.statut == "actif"
    return {
        "id": risque.id, "reference": risque.reference, "intitule": risque.intitule,
        "categorie": risque.categorie.libelle,
        "proprietaire": risque.proprietaire.nom if risque.proprietaire else "",
        "inherent": derniere and cotation(derniere.probabilite_inherente, derniere.impact_inherent),
        "residuel": residuel or None,
        "cible": cotation(risque.probabilite_cible, risque.impact_cible),
        "tendance": tendance,
        "derniere_evaluation": derniere.date if derniere else None,
        "prochaine_revue": prochaine or None,
        "revue_en_retard": actif and (not prochaine or prochaine < jour),
        "seuil": seuil,
        "hors_appetence": bool(residuel and seuil and residuel["score"] > seuil),
        "escalade": ESCALADE.get(residuel["niveau"], "") if residuel and actif else "",
    }


# ─── Cartographie (M28-04) ────────────────────────────────────────────────────

def _resume(risque):
    return {"id": risque.id, "reference": risque.reference, "intitule": risque.intitule}


def carte(risques, jour):
    """Carte 5 × 5 au jour donné : chaque risque actif dans la case de sa dernière cotation résiduelle connue.

    Les cases vont de la probabilité 5 à 1 (lignes), et de l'impact 1 à 5 (colonnes).
    """
    cases = {(p, i): [] for p in range(5, 0, -1) for i in range(1, 6)}
    for risque in risques:
        evaluations = evaluations_a(risque, jour) if risque.statut == "actif" else []
        if evaluations:
            cases[(evaluations[-1].probabilite_residuelle, evaluations[-1].impact_residuel)].append(_resume(risque))
    return {"date": jour, "cellules": [
        {"probabilite": p, "impact": i, "score": p * i, "niveau": niveau(p * i), "risques": liste}
        for (p, i), liste in cases.items()]}


def comparaison(risques, avant, apres):
    """Risques actifs dont le score résiduel diffère entre deux dates, avec le sens du mouvement."""
    mouvements = []
    for risque in risques:
        if risque.statut != "actif":
            continue
        score_avant, score_apres = score_a(risque, avant), score_a(risque, apres)
        if score_avant == score_apres:
            continue
        sens = ("nouveau" if score_avant is None else "sorti" if score_apres is None
                else "hausse" if score_apres > score_avant else "baisse")
        mouvements.append({**_resume(risque), "avant": score_avant, "apres": score_apres, "mouvement": sens})
    return mouvements


# ─── Suivi des actions et des recommandations ─────────────────────────────────

def en_retard(objet, jour):
    return bool(objet.echeance and objet.echeance < jour and objet.statut not in TERMINES)


def taux_mise_en_oeuvre(statuts):
    """Recommandations mises en œuvre sur celles qui n'ont pas été abandonnées (M28-12)."""
    retenues = [statut for statut in statuts if statut != "abandonnee"]
    return sum(statut == "mise_en_oeuvre" for statut in retenues) / len(retenues) if retenues else None


# ─── Rapport trimestriel au CA (M28-15) ───────────────────────────────────────

def bornes_trimestre(annee, trimestre):
    dernier_mois = 3 * trimestre
    return date(annee, dernier_mois - 2, 1), date(annee, dernier_mois, monthrange(annee, dernier_mois)[1])


def rapport(annee, trimestre, risques, incidents, actions, recommandations, seuils, aujourd_hui):
    """État des risques à la fin du trimestre (ou aujourd'hui pour le trimestre en cours) et faits du trimestre."""
    debut, fin = bornes_trimestre(annee, trimestre)
    repere = min(fin, aujourd_hui)
    actifs = [r for r in risques if r.statut == "actif"]
    etats = [(r, etat(r, repere, seuils)) for r in actifs]
    cotes = [e for _, e in etats if e["residuel"]]

    synthese = {nom: sum(e["residuel"]["niveau"] == nom for e in cotes) for nom in PERIODICITE}
    synthese["non_evalues"] = sum(not r.evaluations.all() for r in actifs)
    incidents_trimestre = [i for i in incidents if debut <= i.date <= fin]
    actions = list(actions)
    recommandations = list(recommandations)

    return {
        "annee": annee, "trimestre": trimestre, "debut": debut, "fin": fin, "repere": repere,
        "synthese": synthese,
        "principaux": sorted((e for e in cotes if e["residuel"]["niveau"] in ESCALADE),
                             key=lambda e: (-e["residuel"]["score"], e["id"])),
        "evolutions": comparaison(actifs, debut - timedelta(days=1), repere),
        "hors_appetence": [e for e in cotes if e["hors_appetence"]],
        # un risque coté après le repère n'existait pas encore pour ce trimestre ; un risque jamais coté est en retard
        "revues_en_retard": [e for r, e in etats if e["revue_en_retard"] and (e["residuel"] or not r.evaluations.all())],
        "incidents": [{"id": i.id, "date": i.date, "titre": i.titre, "type": i.type, "quasi_incident": i.quasi_incident,
                       "perte": i.perte, "statut": i.statut} for i in incidents_trimestre],
        "pertes": sum(i.perte for i in incidents_trimestre),
        "actions": {
            "par_statut": {statut: sum(a.statut == statut for a in actions)
                           for statut in ("a_faire", "en_cours", "faite", "abandonnee")},
            "en_retard": [{"id": a.id, "libelle": a.libelle, "risque": a.risque.reference, "echeance": a.echeance,
                           "statut": a.statut} for a in actions if en_retard(a, repere)],
        },
        "recommandations": {
            "taux": taux_mise_en_oeuvre([r.statut for r in recommandations]),
            "ouvertes": [_recommandation(r) for r in recommandations if r.statut not in TERMINES],
            "en_retard": [_recommandation(r) for r in recommandations if en_retard(r, repere)],
        },
    }


def _recommandation(r):
    return {"id": r.id, "libelle": r.libelle, "source": r.source, "echeance": r.echeance, "statut": r.statut}
