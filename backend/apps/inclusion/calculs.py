"""Calculs de genre et inclusion (M27) : situation de handicap, vulnérabilité, composition des cohortes, désagrégation."""
from .models import CibleInclusion, CritereVulnerabilite, ProfilInclusion

DOMAINES = ("vue", "ouie", "mobilite", "cognition", "soins", "communication")  # questions courtes du Washington Group
SEUIL_HANDICAP = 3          # « beaucoup de difficultés » ou plus : seuil recommandé par le Washington Group
AGE_JEUNE_MAX = 35          # shortcut: borne retenue faute de valeur dans le CDC, à rendre paramétrable si elle varie selon les programmes
CANDIDATURES = {"en_attente", "validee"}
INDICATEURS = (("femmes", "part_femmes"), ("handicap", "part_handicap"),
               ("vulnerables", "part_vulnerables"), ("jeunes", "part_jeunes"))


def _consenti(profil):
    return profil is not None and profil.consentement


def handicap(profil):
    """Oui dès qu'une réponse atteint le seuil ; non si les six réponses sont sous le seuil ; None sinon."""
    if not _consenti(profil):
        return None
    reponses = [getattr(profil, domaine) for domaine in DOMAINES]
    if any(r is not None and r >= SEUIL_HANDICAP for r in reponses):
        return True
    return False if all(r is not None for r in reponses) else None


def vulnerable(profil, criteres):
    """criteres : les critères du profil, déjà chargés."""
    return bool(criteres) if _consenti(profil) else None


def age(naissance, jour):
    if not naissance:
        return None
    return jour.year - naissance.year - ((jour.month, jour.day) < (naissance.month, naissance.day))


def tranche_age(annees):
    if annees is None:
        return "inconnu"
    return "moins_18" if annees < 18 else "18_24" if annees <= 24 else "25_35" if annees <= AGE_JEUNE_MAX else "plus_35"


def profil_de(beneficiaire):
    try:
        return beneficiaire.profil_inclusion
    except ProfilInclusion.DoesNotExist:
        return None


def situation(beneficiaire, jour):
    """Ce que l'on sait d'une personne pour l'inclusion, au jour donné."""
    profil = profil_de(beneficiaire)
    criteres = list(profil.criteres.all()) if _consenti(profil) else []
    annees = age(beneficiaire.date_naissance, jour)
    return {
        "femme": beneficiaire.genre == "femme", "genre": beneficiaire.genre,
        "handicap": handicap(profil), "vulnerable": vulnerable(profil, criteres),
        "criteres": [c.code for c in criteres], "age": annees, "jeune": annees is not None and annees <= AGE_JEUNE_MAX,
    }


# ─── Cohortes ─────────────────────────────────────────────────────────────────

def composition(inscriptions, jour):
    """Effectifs d'un ensemble d'inscriptions ; les non-renseignés sont comptés à part, les parts sont des minimums."""
    situations = [situation(i.beneficiaire, jour) for i in inscriptions]
    total = len(situations)
    compte = {
        "total": total,
        "femmes": sum(s["femme"] for s in situations),
        "handicap": sum(s["handicap"] is True for s in situations),
        "handicap_inconnu": sum(s["handicap"] is None for s in situations),
        "vulnerables": sum(s["vulnerable"] is True for s in situations),
        "vulnerable_inconnu": sum(s["vulnerable"] is None for s in situations),
        "jeunes": sum(s["jeune"] for s in situations),
        "age_inconnu": sum(s["age"] is None for s in situations),
    }
    compte["parts"] = {nom: (compte[nom] / total if total else None) for nom, _ in INDICATEURS}
    return compte


def etat_cohorte(cohorte, inscriptions):
    """Composition des inscriptions validées et des candidatures, cible, alertes (M27-04).

    L'âge se compte au début de la cohorte ; les inscriptions rejetées sont exclues.
    """
    validees = composition([i for i in inscriptions if i.statut == "validee"], cohorte.date_debut)
    candidatures = composition([i for i in inscriptions if i.statut in CANDIDATURES], cohorte.date_debut)
    try:
        cible = cohorte.cible_inclusion
    except CibleInclusion.DoesNotExist:
        cible = None
    alertes = []
    for nom, champ in INDICATEURS:
        visee = getattr(cible, champ, None)
        if visee is None:
            continue
        parts = (validees["parts"][nom], candidatures["parts"][nom])
        if any(part is not None and part < visee / 100 for part in parts):
            alertes.append({"indicateur": nom, "cible": visee, "part_validees": parts[0], "part_candidatures": parts[1]})
    return {
        "cible": {champ: getattr(cible, champ, None) for _, champ in INDICATEURS},
        "validees": validees, "candidatures": candidatures, "alertes": alertes,
    }


# ─── Tableau de bord (M27-08) ─────────────────────────────────────────────────

def tableau_de_bord(inscriptions, jour):
    """Désagrégation des personnes inscrites (hors rejets) ; chacune compte une fois même inscrite plusieurs fois."""
    personnes = {i.beneficiaire_id: i.beneficiaire for i in inscriptions if i.statut in CANDIDATURES}
    situations = [situation(b, jour) for b in personnes.values()]

    def oui_non(cle):
        return {"oui": sum(s[cle] is True for s in situations), "non": sum(s[cle] is False for s in situations),
                "non_renseigne": sum(s[cle] is None for s in situations)}

    tranches = ("moins_18", "18_24", "25_35", "plus_35", "inconnu")
    return {
        "total": len(situations),
        "sexe": {genre: sum(s["genre"] == genre for s in situations) for genre in ("femme", "homme")},
        "ages": {t: sum(tranche_age(s["age"]) == t for s in situations) for t in tranches},
        "handicap": oui_non("handicap"),
        "vulnerabilite": oui_non("vulnerable"),
        "criteres": [{"code": c.code, "libelle": c.libelle, "nombre": sum(c.code in s["criteres"] for s in situations)}
                     for c in CritereVulnerabilite.objects.filter(actif=True)],
    }
