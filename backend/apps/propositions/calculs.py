from datetime import date
from decimal import ROUND_HALF_UP, Decimal

from django.db import transaction

from apps.decaissements.models import LigneBudgetaire
from apps.financements.models import Financement
from apps.projets.models import Activite, Projet

from .models import Critere, LigneBudget, Section, Unite

SECTIONS_STANDARD = [
    "Contexte et problématique",
    "Théorie du changement et cadre logique",
    "Approche méthodologique, plan de travail et chronogramme",
    "Analyse genre et inclusion",
    "Analyse des risques",
    "Plan de suivi-évaluation",
    "Durabilité et stratégie de sortie",
    "Capacités organisationnelles, références et CV",
]
CRITERES_STANDARD = ["Critères d'éligibilité vérifiés", "Pièces exigées jointes", "Signatures apposées", "Formats et limites du bailleur respectés"]
# Sections thématiques exigées, repérées par leur titre (shortcut: titre libre, passer à un type de section si les bailleurs les nomment autrement)
THEMES = [("genre", ("genre",), "Analyse genre et inclusion remplie"),
          ("risques", ("risque",), "Analyse des risques remplie"),
          ("suivi", ("suivi-évaluation", "suivi et évaluation", "suivi-evaluation", "s&e"), "Plan de suivi-évaluation rempli")]


def _franc(valeur):
    return int(Decimal(valeur).quantize(Decimal('1'), rounding=ROUND_HALF_UP))


def initialiser(proposition):
    """Sections du modèle (ou standard du CDC) et liste de contrôle, à la création."""
    if proposition.modele:
        sections = [Section(proposition=proposition, ordre=s.ordre, titre=s.titre, consigne=s.consigne, limite=s.limite, unite=s.unite)
                    for s in proposition.modele.sections.all()]
        criteres = [ligne.strip() for ligne in proposition.modele.criteres.splitlines() if ligne.strip()]
    else:
        sections, criteres = [], []
    sections = sections or [Section(proposition=proposition, ordre=n, titre=t) for n, t in enumerate(SECTIONS_STANDARD, 1)]
    Section.objects.bulk_create(sections)
    Critere.objects.bulk_create([Critere(proposition=proposition, libelle=l) for l in CRITERES_STANDARD + criteres])


def compte(section):
    return len(section.texte) if section.unite == Unite.CARACTERES else len(section.texte.split())


def depasse(section):
    return bool(section.limite) and compte(section) > section.limite


def montant(ligne):
    return _franc(ligne.quantite * ligne.cout_unitaire)


def budget(proposition, lignes=None):
    lignes = list(proposition.lignes.all() if lignes is None else lignes)
    directs = sum(montant(l) for l in lignes)
    indirects = _franc(directs * proposition.taux_indirects / 100)
    total = directs + indirects
    cofinancement = sum(l.cofinance for l in lignes)
    resultat = {"directs": directs, "indirects": indirects, "total": total, "cofinancement": cofinancement, "demande": total - cofinancement}
    if proposition.devise != 'XOF' and proposition.taux_change:
        resultat["en_devise"] = {cle: float(round(Decimal(v) / proposition.taux_change, 2)) for cle, v in resultat.items()}
    return resultat


def controles(proposition, sections=None, lignes=None):
    """Contrôles automatiques de conformité (M29-06) : [{code, libelle, ok}]."""
    sections = list(proposition.sections.all() if sections is None else sections)
    lignes = list(proposition.lignes.all() if lignes is None else lignes)
    totaux = budget(proposition, lignes)
    resultat = [
        {"code": "sections", "libelle": "Toutes les sections validées", "ok": bool(sections) and all(s.date_validation for s in sections)},
        {"code": "limites", "libelle": "Aucune section au-delà de sa limite", "ok": not any(depasse(s) for s in sections)},
    ]
    for code, mots, libelle in THEMES:
        trouvees = [s for s in sections if any(m in s.titre.lower() for m in mots)]
        resultat.append({"code": code, "libelle": libelle, "ok": any(s.texte.strip() for s in trouvees)})
    resultat += [
        {"code": "budget", "libelle": "Budget renseigné", "ok": bool(lignes) and totaux["total"] > 0},
        {"code": "activites", "libelle": "Lignes d'activités rattachées à une activité",
         "ok": all(l.activite.strip() for l in lignes if l.categorie == LigneBudget.Categorie.ACTIVITES)},
    ]
    if proposition.plafond:
        resultat.append({"code": "plafond", "libelle": "Montant demandé dans le plafond de l'appel", "ok": totaux["demande"] <= proposition.plafond})
    if proposition.modele and proposition.modele.plafond_indirects is not None:
        resultat.append({"code": "indirects", "libelle": f"Frais indirects au plus à {proposition.modele.plafond_indirects} %",
                         "ok": proposition.taux_indirects <= proposition.modele.plafond_indirects})
    return resultat


def manques_pour_validation(proposition):
    """Ce qui empêche la DE de valider : contrôles en échec et critères non cochés."""
    manques = [c["libelle"] for c in controles(proposition) if not c["ok"]]
    return manques + [f"Critère non coché : {c.libelle}" for c in proposition.criteres.all() if not c.coche]


@transaction.atomic
def convertir(proposition, jour=None):
    """Proposition retenue (M29-09) : projet, convention, lignes budgétaires et activités."""
    jour = jour or date.today()
    lignes = list(proposition.lignes.all())
    totaux = budget(proposition, lignes)
    projet = Projet.objects.create(
        programme=proposition.programme, intitule=proposition.intitule[:200], date_debut=proposition.debut_prevu or jour,
        date_fin=proposition.fin_prevue, budget=totaux["total"], phase=Projet.Phase.DEMARRAGE,
        type_financement=Projet.TypeFinancement.COFINANCEMENT if totaux["cofinancement"] else Projet.TypeFinancement.BAILLEUR)
    convention = Financement.objects.create(
        programme=proposition.programme, projet=projet, bailleur=proposition.bailleur, devise=proposition.devise,
        taux_change=proposition.taux_change, montant_prevu=totaux["demande"], date_debut=projet.date_debut,
        echeance=proposition.fin_prevue, convention_ref=proposition.reference)
    postes = [(l.libelle, montant(l)) for l in lignes] + ([("Frais indirects", totaux["indirects"])] if totaux["indirects"] else [])
    LigneBudgetaire.objects.bulk_create([LigneBudgetaire(projet=projet, convention=convention, code=f"{n:02d}", libelle=libelle[:200], montant_prevu=m)
                                         for n, (libelle, m) in enumerate(postes, 1)])
    activites = list(dict.fromkeys(l.activite.strip() for l in lignes if l.activite.strip()))
    for libelle in activites:
        Activite.objects.create(projet=projet, libelle=libelle[:300])
    proposition.projet = projet
    return projet
