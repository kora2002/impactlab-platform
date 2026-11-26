"""Calculs de la planification : MAB (M07) et PTBA (M08). Aucun total n'est saisi, tout est recalculé ici."""
from .models import PTBA, Action, LignePTBA

MESURES = ("budget", "financement_exterieur", "fonds_propres")
NATURES = ("personnel", "fonctionnement", "activites", "investissements", "imprevus")
# shortcut: seuils fixes (vert ≥ 80 %, orange ≥ 50 %, rouge en dessous) ; le CDC les veut paramétrables (M06-07)
SEUILS_TAUX = ((0.8, "vert"), (0.5, "orange"))


# ─── MAB ──────────────────────────────────────────────────────────────────────

def cible_periode(agregation, cibles):
    """Cible de la période : somme des années (cumul) ou valeur de la dernière année renseignée."""
    if not cibles:
        return None
    return cibles[max(cibles)] if agregation == "derniere" else sum(cibles.values())


def _totaux(par_annee):
    cumul = {mesure: sum(annee[mesure] for annee in par_annee.values()) for mesure in MESURES}
    acquis = cumul["financement_exterieur"] + cumul["fonds_propres"]
    return {
        "par_annee": par_annee, "cumul": cumul,
        "besoin": cumul["budget"] - acquis,
        "taux_couverture": acquis / cumul["budget"] if cumul["budget"] else None,
    }


def _somme(enfants, annees):
    return _totaux({annee: {mesure: sum(enfant["par_annee"][annee][mesure] for enfant in enfants)
                            for mesure in MESURES} for annee in annees})


def realise_par_annee(agregation, realisations):
    """Réalisé par année de clôture de l'activité : somme (cumul) ou dernière valeur saisie de l'année (M10-04)."""
    par_annee = {}
    for realisation in sorted(realisations, key=lambda r: r.activite.date_cloture):
        annee = realisation.activite.date_cloture.year
        par_annee[annee] = (realisation.valeur if agregation == "derniere"
                            else par_annee.get(annee, 0) + realisation.valeur)
    return par_annee


def niveau_taux(taux):
    """Couleur d'un taux de réalisation (M06-07)."""
    return next((niveau for seuil, niveau in SEUILS_TAUX if taux >= seuil), "rouge")


def _indicateurs(action, annees):
    resultat = []
    for indicateur in action.indicateurs.all():
        cibles = {cible.annee: cible.valeur for cible in indicateur.cibles.all() if cible.annee in annees}
        # « realisations » : relation inverse posée par apps.projets (réalisations saisies à la clôture des activités)
        realise = {annee: valeur
                   for annee, valeur in realise_par_annee(indicateur.agregation, indicateur.realisations.all()).items()
                   if annee in annees}
        taux = {annee: realise[annee] / cibles[annee] for annee in realise if cibles.get(annee)}
        cible, atteint = cible_periode(indicateur.agregation, cibles), cible_periode(indicateur.agregation, realise)
        taux_periode = atteint / cible if cible and atteint is not None else None
        resultat.append({
            "id": indicateur.id, "libelle": indicateur.libelle, "unite": indicateur.unite,
            "agregation": indicateur.agregation, "reference": indicateur.reference,
            "cibles": cibles, "cible_periode": cible,
            "realise": realise, "realise_periode": atteint,
            "taux": taux, "niveaux": {annee: niveau_taux(valeur) for annee, valeur in taux.items()},
            "taux_periode": taux_periode,
            "niveau_periode": "" if taux_periode is None else niveau_taux(taux_periode),
        })
    return resultat


def mab(plan):
    """Matrice d'actions budgétisée : arbre objectif > axe > action, totaux à chaque niveau, anomalies (M07-04).

    Le plan doit être chargé avec ses objectifs, axes, actions, budgets, indicateurs et cibles préchargés.
    """
    annees = plan.annees
    anomalies = []

    def signaler(type_, action, detail=""):
        anomalies.append({"type": type_, "action_id": action.id, "action": action.libelle, "detail": detail})

    objectifs = []
    for objectif in plan.objectifs.all():
        axes = []
        for axe in objectif.axes.all():
            actions = []
            for action in axe.actions.all():
                par_annee = {annee: dict.fromkeys(MESURES, 0) for annee in annees}
                for budget in action.budgets.all():
                    if budget.annee in par_annee:
                        par_annee[budget.annee] = {mesure: getattr(budget, mesure) for mesure in MESURES}
                indicateurs = _indicateurs(action, annees)

                if not indicateurs:
                    signaler("Action sans indicateur", action)
                for indicateur in indicateurs:
                    if not indicateur["cibles"]:
                        signaler("Indicateur sans cible", action, indicateur["libelle"])
                if not (action.departement or action.referent):
                    signaler("Action sans responsable", action)
                for annee, valeurs in par_annee.items():
                    if valeurs["financement_exterieur"] + valeurs["fonds_propres"] > valeurs["budget"]:
                        signaler("Financement supérieur au budget", action, str(annee))

                actions.append({
                    "id": action.id, "libelle": action.libelle, "departement": action.departement,
                    "referent": action.referent, "objectif_specifique": action.objectif_specifique,
                    "resultats_attendus": action.resultats_attendus,
                    "indicateurs": indicateurs, **_totaux(par_annee),
                })
            axes.append({"id": axe.id, "numero": axe.numero, "libelle": axe.libelle,
                         "actions": actions, **_somme(actions, annees)})
        objectifs.append({"id": objectif.id, "numero": objectif.numero, "libelle": objectif.libelle,
                          "axes": axes, **_somme(axes, annees)})
    return {"annees": annees, "objectifs": objectifs, "totaux": _somme(objectifs, annees), "anomalies": anomalies}


# ─── PTBA ─────────────────────────────────────────────────────────────────────

def generer_ptba(plan, annee):
    """Projet de PTBA : reprend les actions qui ont un budget ou une cible cette année-là (M08-01).

    Le budget de la MAB est placé en « activités » en attendant sa ventilation par nature.
    """
    ptba_ = PTBA.objects.create(plan=plan, annee=annee)
    actions = Action.objects.filter(axe__objectif__plan=plan).prefetch_related("budgets", "indicateurs__cibles")
    for action in actions:
        budget = next((b for b in action.budgets.all() if b.annee == annee), None)
        a_une_cible = any(cible.annee == annee
                          for indicateur in action.indicateurs.all() for cible in indicateur.cibles.all())
        if (budget and budget.budget) or a_une_cible:
            LignePTBA.objects.create(
                ptba=ptba_, action=action,
                activites=budget.budget if budget else 0,
                financement_exterieur=budget.financement_exterieur if budget else 0)
    return ptba_


def _totaux_lignes(lignes):
    champs = NATURES + ("budget", "budget_mab", "financement_exterieur")
    return {champ: sum(ligne[champ] for ligne in lignes) for champ in champs}


def ptba(ptba_):
    """Matrice d'exécution budgétisée d'une année : lignes par objectif et axe, totaux, contrôles (M08-03 à 05).

    Le PTBA doit être chargé avec ses lignes, leurs actions (axe, objectif, budgets, indicateurs, cibles).
    """
    annee = ptba_.annee
    anomalies = []
    objectifs = {}
    lignes = sorted(ptba_.lignes.all(), key=lambda l: (
        l.action.axe.objectif.numero, l.action.axe.numero, l.action.ordre, l.action.id))
    for ligne in lignes:
        action, axe = ligne.action, ligne.action.axe
        budget = sum(getattr(ligne, nature) for nature in NATURES)
        budget_mab = next((b.budget for b in action.budgets.all() if b.annee == annee), 0)
        donnees = {
            "id": ligne.id, "action_id": action.id, "action": action.libelle,
            "departement": action.departement, "referent": action.referent,
            "indicateurs": [{
                "libelle": indicateur.libelle, "unite": indicateur.unite, "reference": indicateur.reference,
                "cible": next((c.valeur for c in indicateur.cibles.all() if c.annee == annee), None),
            } for indicateur in action.indicateurs.all()],
            **{nature: getattr(ligne, nature) for nature in NATURES},
            "budget": budget, "budget_mab": budget_mab, "ecart_mab": budget - budget_mab,
            "financement_exterieur": ligne.financement_exterieur, "mois": ligne.mois,
        }
        if budget != budget_mab:
            anomalies.append({"type": "Écart avec la MAB", "action": action.libelle,
                              "detail": f"{budget - budget_mab:+,} FCFA".replace(",", " ")})
        if not ligne.mois:
            anomalies.append({"type": "Aucun mois planifié", "action": action.libelle, "detail": ""})
        if ligne.financement_exterieur > budget:
            anomalies.append({"type": "Financement supérieur au budget", "action": action.libelle, "detail": ""})

        groupe_objectif = objectifs.setdefault(axe.objectif_id, {
            "numero": axe.objectif.numero, "libelle": axe.objectif.libelle, "axes": {}})
        groupe_axe = groupe_objectif["axes"].setdefault(axe.id, {
            "numero": axe.numero, "libelle": axe.libelle, "lignes": []})
        groupe_axe["lignes"].append(donnees)

    arbre, toutes = [], []
    for objectif in objectifs.values():
        axes = [{**axe, "totaux": _totaux_lignes(axe["lignes"])} for axe in objectif["axes"].values()]
        lignes_objectif = [ligne for axe in axes for ligne in axe["lignes"]]
        toutes += lignes_objectif
        arbre.append({**objectif, "axes": axes, "totaux": _totaux_lignes(lignes_objectif)})

    totaux = _totaux_lignes(toutes)
    part = (totaux["personnel"] + totaux["fonctionnement"]) / totaux["budget"] if totaux["budget"] else None
    regle_respectee = part is None or part <= ptba_.plafond_fonctionnement
    if not regle_respectee:
        anomalies.insert(0, {
            "type": "Règle d'équilibre dépassée", "action": "",
            "detail": f"personnel et fonctionnement : {part:.0%} pour un plafond de {ptba_.plafond_fonctionnement:.0%}"})
    return {
        "id": ptba_.id, "plan": ptba_.plan_id, "annee": annee, "statut": ptba_.statut,
        "plafond_fonctionnement": ptba_.plafond_fonctionnement,
        "objectifs": arbre, "totaux": totaux,
        "part_fonctionnement": part, "regle_respectee": regle_respectee, "anomalies": anomalies,
    }
