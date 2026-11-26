"""Calculs du suivi des projets (M09 à M11). Aucun total n'est saisi, tout est recalculé ici."""
from datetime import date

from django.db import transaction

from apps.planification.calculs import cible_periode, realise_par_annee
from apps.planification.models import Indicateur

from .models import Travail

TERMINE = Travail.Statut.TERMINE


# ─── Exécution ────────────────────────────────────────────────────────────────

def avancement(travail, taches=()):
    """100 si terminé ; sinon la moyenne des tâches s'il y en a ; sinon la valeur saisie."""
    if travail.statut == TERMINE:
        return 100
    if taches:
        return sum(avancement(tache) for tache in taches) / len(taches)
    return travail.avancement


def en_retard(travail, aujourd_hui):
    return bool(travail.date_fin and travail.date_fin < aujourd_hui and travail.statut != TERMINE)


def _travail(travail, aujourd_hui, taches=()):
    return {
        "id": travail.id, "libelle": travail.libelle, "responsable": travail.responsable_id,
        "responsable_nom": travail.responsable.nom if travail.responsable else "",
        "date_debut": travail.date_debut, "date_fin": travail.date_fin, "statut": travail.statut,
        "avancement": avancement(travail, taches), "en_retard": en_retard(travail, aujourd_hui),
    }


def execution(projet, aujourd_hui):
    """Activités et tâches d'un projet ; exécution physique = moyenne des activités (M08-11)."""
    activites = []
    for activite in projet.activites.all():
        taches = list(activite.taches.all())
        activites.append({
            **_travail(activite, aujourd_hui, taches),
            "date_cloture": activite.date_cloture,
            "realisations": {r.indicateur_id: r.valeur for r in activite.realisations.all()},
            "taches": [_travail(tache, aujourd_hui) for tache in taches],
        })
    return {
        "activites": activites,
        "avancement": sum(a["avancement"] for a in activites) / len(activites) if activites else None,
        "retards": sum(a["en_retard"] for a in activites),
    }


def cloturer(activite, jour, valeurs):
    """Clôture une activité et enregistre ses réalisations {id d'indicateur: valeur} (M10-04).

    Une valeur vide supprime la réalisation. ValueError, sans rien écrire, si une valeur n'est pas un nombre
    ou si un indicateur n'appartient pas aux actions rattachées au projet.
    """
    try:
        valeurs = {int(indicateur): None if valeur in (None, "") else float(valeur)
                   for indicateur, valeur in valeurs.items()}
    except (AttributeError, TypeError, ValueError):
        raise ValueError("Réalisations attendues sous la forme {indicateur: nombre}.") from None
    permis = set(Indicateur.objects.filter(action__projets=activite.projet_id).values_list("id", flat=True))
    if set(valeurs) - permis:
        raise ValueError("Indicateur étranger aux actions rattachées au projet.")
    with transaction.atomic():
        activite.statut, activite.date_cloture = TERMINE, jour
        activite.save()
        for indicateur, valeur in valeurs.items():
            if valeur is None:
                activite.realisations.filter(indicateur_id=indicateur).delete()
            else:
                activite.realisations.update_or_create(indicateur_id=indicateur, defaults={"valeur": valeur})


# ─── Indicateurs ──────────────────────────────────────────────────────────────

def indicateurs(projet):
    """Indicateurs des actions rattachées au projet, avec ce que le projet a réalisé sur la période."""
    par_indicateur = {}
    for activite in projet.activites.all():
        for realisation in activite.realisations.all():
            par_indicateur.setdefault(realisation.indicateur_id, []).append(realisation)
    resultat = []
    for action in projet.actions.all():
        for indicateur in action.indicateurs.all():
            cibles = {cible.annee: cible.valeur for cible in indicateur.cibles.all()}
            realise = realise_par_annee(indicateur.agregation, par_indicateur.get(indicateur.id, []))
            resultat.append({
                "id": indicateur.id, "libelle": indicateur.libelle, "unite": indicateur.unite,
                "action": action.libelle,
                "cible_periode": cible_periode(indicateur.agregation, cibles),
                "realise": cible_periode(indicateur.agregation, realise),
            })
    return resultat


# ─── Financement ──────────────────────────────────────────────────────────────

def finances(projet, aujourd_hui):
    """Conventions et tranches d'un projet, en FCFA, avec leurs contrôles (M09-06)."""
    conventions, anomalies = [], []
    for convention in projet.financements.all():
        nom = convention.convention_ref or convention.bailleur.nom
        tranches = list(convention.tranches.all())
        if tranches and sum(tranche.montant_prevu for tranche in tranches) != convention.montant_prevu:
            anomalies.append({"type": "Échéancier différent du montant de la convention", "detail": nom})
        for tranche in tranches:
            tranche.echue = tranche.date_prevue < aujourd_hui and tranche.montant_recu < tranche.montant_prevu
            if tranche.echue:
                anomalies.append({"type": "Tranche échue non reçue", "detail": f"{nom} — {tranche.libelle}"})
        conventions.append({
            "id": convention.id, "bailleur": convention.bailleur.nom, "convention_ref": convention.convention_ref,
            "devise": convention.devise, "taux_change": float(convention.taux_change),
            "date_debut": convention.date_debut, "echeance": convention.echeance,
            # montant_realise suit les tranches reçues dès qu'il y en a (Tranche._reporter_le_recu)
            "montant": float(convention.montant_prevu), "recu": float(convention.montant_realise),
            "solde": float(convention.montant_prevu - convention.montant_realise),
            "tranches": [{
                "id": tranche.id, "libelle": tranche.libelle, "condition": tranche.condition,
                "date_prevue": tranche.date_prevue, "montant_prevu": float(tranche.montant_prevu),
                "date_reception": tranche.date_reception, "montant_recu": float(tranche.montant_recu),
                "echue": tranche.echue,
            } for tranche in tranches],
        })
    acquis = sum(convention["montant"] for convention in conventions)
    recu = sum(convention["recu"] for convention in conventions)
    if acquis > projet.budget:
        anomalies.append({"type": "Financement supérieur au budget", "detail": projet.code})
    return {
        "conventions": conventions, "budget": projet.budget, "acquis": acquis,
        "reste_a_financer": projet.budget - acquis, "recu": recu, "solde_a_recevoir": acquis - recu,
        "anomalies": anomalies,
    }


def fiche(projet, aujourd_hui=None):
    """Tout ce que la fiche d'un projet calcule. Le projet doit venir de views.projets_complets()."""
    aujourd_hui = aujourd_hui or date.today()
    return {**execution(projet, aujourd_hui), "indicateurs": indicateurs(projet),
            "finances": finances(projet, aujourd_hui)}
