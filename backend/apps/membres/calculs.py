"""Calculs des membres et cotisations (M12) : barème, statut « à jour », votants, appel de cotisations, circuits."""
from datetime import date

from .models import Bareme, Membre

DEFAUTS = {"droit_adhesion": 10_000, "cotisation_physique": 30_000, "cotisation_morale": 60_000}  # montants du CDC
FINS = {"demission", "deces", "radiation"}
CIRCUIT = {  # action → (statuts de départ, statut d'arrivée)
    "verifier": ({"demande"}, "verifiee"),
    "avis-be":  ({"verifiee"}, "avis_be"),
    "agreer":   ({"avis_be"}, "agreee"),
    "refuser":  ({"demande", "verifiee", "avis_be"}, "refusee"),
    "activer":  ({"agreee"}, "actif"),
}


def membres_complets():
    return Membre.objects.prefetch_related("paiements", "sanctions")


def bareme(annee):
    b = Bareme.objects.filter(annee=annee).first()
    valeurs = {cle: getattr(b, cle) for cle in DEFAUTS} if b else dict(DEFAUTS)
    # délai de grâce par défaut : la cotisation de l'année précédente suffit jusqu'au 31 mars
    return {**valeurs, "date_limite": (b.date_limite if b and b.date_limite else date(annee, 3, 31))}


def montant_du(membre, annee, b=None):
    if membre.categorie == "honneur":
        return 0
    b = b or bareme(annee)
    return b["cotisation_morale"] if membre.type == "morale" else b["cotisation_physique"]


def paye(membre, annee, jour=None):
    return sum(p.montant for p in membre.paiements.all()
               if p.nature == "cotisation" and p.annee == annee and (jour is None or p.date <= jour))


def cotisation_reglee(membre, annee, jour):
    return paye(membre, annee, jour) >= montant_du(membre, annee)


def a_jour(membre, jour):
    if membre.categorie == "honneur":
        return True
    if cotisation_reglee(membre, jour.year, jour):
        return True
    return jour <= bareme(jour.year)["date_limite"] and cotisation_reglee(membre, jour.year - 1, jour)


def membre_a(membre, jour):
    """A la qualité de membre ce jour-là."""
    return bool(membre.date_adhesion and membre.date_adhesion <= jour and (not membre.date_fin or membre.date_fin > jour))


def suspendu(membre, jour):
    return any(s.type == "suspension" and s.statut == "prononcee" and s.date_decision and s.date_decision <= jour
               and (not s.fin_suspension or s.fin_suspension >= jour) for s in membre.sanctions.all())


def votants(membres, jour):
    """Votants de l'AG : fondateurs et adhérents ayant la qualité de membre, à jour et non suspendus."""
    return [m for m in membres if m.categorie != "honneur" and membre_a(m, jour) and a_jour(m, jour) and not suspendu(m, jour)]


def appel(annee, membres, jour):
    """Cotisations dues et payées pour l'année, par membre ayant eu la qualité pendant l'année (hors membres d'honneur)."""
    debut, fin = date(annee, 1, 1), date(annee, 12, 31)
    b = bareme(annee)
    lignes = []
    for m in membres:
        if m.categorie == "honneur" or not m.date_adhesion or m.date_adhesion > fin or (m.date_fin and m.date_fin < debut):
            continue
        du, verse = montant_du(m, annee, b), paye(m, annee)
        lignes.append({"id": m.id, "numero": m.numero, "nom": m.nom, "prenom": m.prenom, "type": m.type,
                       "du": du, "paye": verse, "reste": max(du - verse, 0), "a_jour": a_jour(m, min(jour, fin))})
    du = sum(l["du"] for l in lignes)
    verse = sum(min(l["paye"], l["du"]) for l in lignes)
    return {"annee": annee, "bareme": b, "lignes": lignes, "du": du, "paye": verse, "taux": verse / du if du else None}


# ─── Circuits ─────────────────────────────────────────────────────────────────

def prochain_numero():
    numeros = Membre.objects.exclude(numero=None).values_list("numero", flat=True)
    return f"M-{max((int(n[2:]) for n in numeros if n[2:].isdigit()), default=0) + 1:04d}"


def avancer(membre, action, jour, avis=None, resolution=None):
    """Fait avancer une demande d'adhésion (M12-02). ValueError si l'étape est impossible."""
    depart, arrivee = CIRCUIT[action]
    if membre.statut not in depart:
        raise ValueError("Cette étape n'est pas possible depuis le statut actuel.")
    if action == "avis-be":
        if avis not in ("favorable", "defavorable"):
            raise ValueError("Avis favorable ou défavorable attendu.")
        membre.avis_be = avis
    elif action == "agreer":
        if membre.avis_be != "favorable":
            raise ValueError("L'agrément suppose un avis favorable du BE.")
        membre.resolution_agrement_id = resolution or None
    elif action == "activer":
        if not membre.paiements.filter(nature="adhesion").exists():
            raise ValueError("Le droit d'adhésion n'est pas encore payé.")
        membre.numero, membre.date_adhesion = prochain_numero(), jour
    membre.statut = arrivee
    membre.save()
    return membre


def mettre_fin(membre, nature, jour, motif=""):
    """Perte de qualité (M12-07) : rien n'est supprimé, le membre garde son historique."""
    if nature not in FINS:
        raise ValueError("Démission, décès ou radiation attendu.")
    if membre.statut != "actif":
        raise ValueError("Seul un membre actif peut perdre sa qualité.")
    membre.statut, membre.date_fin, membre.motif_fin = nature, jour, motif
    membre.save()
    return membre


def prononcer(sanction, jour, resolution=None, fin_suspension=None):
    """Décision de l'organe compétent (M12-06) ; une radiation met fin à la qualité de membre à la date de décision."""
    if sanction.statut != "instruction":
        raise ValueError("Cette sanction a déjà été tranchée.")
    sanction.statut, sanction.date_decision = "prononcee", jour
    sanction.resolution_id = resolution or None
    sanction.fin_suspension = fin_suspension if sanction.type == "suspension" else None
    sanction.save()
    if sanction.type == "radiation":
        mettre_fin(sanction.membre, "radiation", jour, sanction.motif)
    return sanction
