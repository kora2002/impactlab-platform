"""Exports Excel de la MAB et du PTBA, avec formules actives (M07-06, M08-10).

Chaque sous-total additionne explicitement chacune de ses lignes filles : aucun axe ne peut être oublié.
"""
import openpyxl
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter

from .calculs import MESURES, NATURES, mab, ptba

TITRES_MESURES = {"budget": "Budget", "financement_exterieur": "Financement extérieur", "fonds_propres": "Fonds propres"}
TITRES_NATURES = {"personnel": "Personnel", "fonctionnement": "Fonctionnement", "activites": "Activités",
                  "investissements": "Investissements", "imprevus": "Imprévus"}
MOIS = ["Janv.", "Févr.", "Mars", "Avr.", "Mai", "Juin", "Juil.", "Août", "Sept.", "Oct.", "Nov.", "Déc."]
MONTANT = '#,##0'
RANG_ENTETES = 3

BLEU = PatternFill(start_color="1F3A5F", end_color="1F3A5F", fill_type="solid")
GRIS = PatternFill(start_color="E5E9EE", end_color="E5E9EE", fill_type="solid")


def _preparer(titre, entetes, nom_feuille):
    classeur = openpyxl.Workbook()
    feuille = classeur.active
    feuille.title = nom_feuille
    feuille.cell(1, 1, titre).font = Font(bold=True, size=14)
    for colonne, entete in enumerate(entetes, start=1):
        cellule = feuille.cell(RANG_ENTETES, colonne, entete)
        cellule.font = Font(bold=True, color="FFFFFF")
        cellule.fill = BLEU
        feuille.column_dimensions[get_column_letter(colonne)].width = 45 if colonne == 1 else 18
    feuille.freeze_panes = feuille.cell(RANG_ENTETES + 1, 2)
    return classeur, feuille


def _titre(feuille, rang, libelle, nb_colonnes, niveau):
    """Ligne de regroupement (objectif, axe, total) : en gras, grisée pour les deux premiers niveaux."""
    feuille.cell(rang, 1, libelle)
    for colonne in range(1, nb_colonnes + 1):
        feuille.cell(rang, colonne).font = Font(bold=True)
        if niveau < 2:
            feuille.cell(rang, colonne).fill = GRIS


def _somme(lettre, rangs):
    return "=" + "+".join(f"{lettre}{rang}" for rang in rangs) if rangs else 0


def _indicateurs(indicateurs, cle):
    return "\n".join(f"{i['libelle']} : {'—' if i[cle] is None else f'{i[cle]:g}'} {i['unite']}".strip()
                     for i in indicateurs)


def exporter_mab(plan):
    donnees = mab(plan)
    annees = donnees["annees"]
    nb = len(annees)
    entetes = ["Objectif / Axe / Action", "Indicateurs de résultats (cible de la période)", "Département · référent"]
    for mesure in MESURES:
        entetes += [f"{TITRES_MESURES[mesure]} {annee}" for annee in annees]
        entetes.append(f"{TITRES_MESURES[mesure]} — cumul")
    entetes += ["Besoin à mobiliser", "Taux de couverture"]
    classeur, feuille = _preparer(f"Matrice d'actions budgétisée — {plan.intitule}", entetes, "MAB")

    def colonne(mesure, annee):  # annee == nb désigne la colonne de cumul
        return 4 + mesure * (nb + 1) + annee

    colonne_besoin = 4 + len(MESURES) * (nb + 1)

    def calculs(rang):
        """Cumuls, besoin et taux de couverture : mêmes formules à tous les niveaux."""
        for mesure in range(len(MESURES)):
            debut, fin = get_column_letter(colonne(mesure, 0)), get_column_letter(colonne(mesure, nb - 1))
            feuille.cell(rang, colonne(mesure, nb), f"=SUM({debut}{rang}:{fin}{rang})")
        budget, exterieur, propres = (f"{get_column_letter(colonne(m, nb))}{rang}" for m in range(len(MESURES)))
        feuille.cell(rang, colonne_besoin, f"={budget}-{exterieur}-{propres}")
        feuille.cell(rang, colonne_besoin + 1, f'=IF({budget}=0,"",({exterieur}+{propres})/{budget})')
        for c in range(4, colonne_besoin + 1):
            feuille.cell(rang, c).number_format = MONTANT
        feuille.cell(rang, colonne_besoin + 1).number_format = '0%'

    def sous_total(rang, libelle, rangs_enfants, niveau):
        for mesure in range(len(MESURES)):
            for annee in range(nb):
                c = colonne(mesure, annee)
                feuille.cell(rang, c, _somme(get_column_letter(c), rangs_enfants))
        calculs(rang)
        _titre(feuille, rang, libelle, len(entetes), niveau)

    rang = RANG_ENTETES + 1
    rangs_objectifs = []
    for objectif in donnees["objectifs"]:
        rang_objectif, rang = rang, rang + 1
        rangs_axes = []
        for axe in objectif["axes"]:
            rang_axe, rang = rang, rang + 1
            rangs_actions = []
            for action in axe["actions"]:
                feuille.cell(rang, 1, action["libelle"])
                feuille.cell(rang, 2, _indicateurs(action["indicateurs"], "cible_periode"))
                feuille.cell(rang, 3, " · ".join(filter(None, [action["departement"], action["referent"]])))
                for m, mesure in enumerate(MESURES):
                    for a, annee in enumerate(annees):
                        feuille.cell(rang, colonne(m, a), action["par_annee"][annee][mesure])
                calculs(rang)
                rangs_actions.append(rang)
                rang += 1
            sous_total(rang_axe, f"Axe {axe['numero']} — {axe['libelle']}", rangs_actions, 1)
            rangs_axes.append(rang_axe)
        sous_total(rang_objectif, f"OS {objectif['numero']} — {objectif['libelle']}", rangs_axes, 0)
        rangs_objectifs.append(rang_objectif)
    sous_total(rang, "TOTAL DU PLAN", rangs_objectifs, 2)
    return classeur


def exporter_ptba(ptba_):
    donnees = ptba(ptba_)
    entetes = (["Objectif / Axe / Action", f"Indicateurs (cible {ptba_.annee})", "Département · référent"]
               + [TITRES_NATURES[nature] for nature in NATURES]
               + [f"Budget {ptba_.annee}", "Financement extérieur"] + MOIS)
    classeur, feuille = _preparer(
        f"PTBA {ptba_.annee} — matrice d'exécution budgétisée — {ptba_.plan.intitule}", entetes, f"PTBA {ptba_.annee}")
    premiere, derniere = 4, 3 + len(NATURES)        # colonnes des natures
    colonne_budget = derniere + 1
    colonnes_sommees = list(range(premiere, colonne_budget + 2))

    def sous_total(rang, libelle, rangs_enfants, niveau):
        for c in colonnes_sommees:
            feuille.cell(rang, c, _somme(get_column_letter(c), rangs_enfants)).number_format = MONTANT
        _titre(feuille, rang, libelle, len(entetes), niveau)

    rang = RANG_ENTETES + 1
    rangs_objectifs = []
    for objectif in donnees["objectifs"]:
        rang_objectif, rang = rang, rang + 1
        rangs_axes = []
        for axe in objectif["axes"]:
            rang_axe, rang = rang, rang + 1
            rangs_lignes = []
            for ligne in axe["lignes"]:
                feuille.cell(rang, 1, ligne["action"])
                feuille.cell(rang, 2, _indicateurs(ligne["indicateurs"], "cible"))
                feuille.cell(rang, 3, " · ".join(filter(None, [ligne["departement"], ligne["referent"]])))
                for c, nature in enumerate(NATURES, start=premiere):
                    feuille.cell(rang, c, ligne[nature]).number_format = MONTANT
                feuille.cell(rang, colonne_budget,
                             f"=SUM({get_column_letter(premiere)}{rang}:{get_column_letter(derniere)}{rang})"
                             ).number_format = MONTANT
                feuille.cell(rang, colonne_budget + 1, ligne["financement_exterieur"]).number_format = MONTANT
                for mois in ligne["mois"]:
                    feuille.cell(rang, colonne_budget + 1 + mois, "X")
                rangs_lignes.append(rang)
                rang += 1
            sous_total(rang_axe, f"Axe {axe['numero']} — {axe['libelle']}", rangs_lignes, 1)
            rangs_axes.append(rang_axe)
        sous_total(rang_objectif, f"OS {objectif['numero']} — {objectif['libelle']}", rangs_axes, 0)
        rangs_objectifs.append(rang_objectif)
    sous_total(rang, f"TOTAL PTBA {ptba_.annee}", rangs_objectifs, 2)
    return classeur
