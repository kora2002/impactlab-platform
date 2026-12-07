"""Export Excel du rapport trimestriel des risques au CA (M28-15) : une feuille, une section par rubrique."""
import openpyxl
from openpyxl.styles import Font, PatternFill

BLEU = PatternFill(start_color="1F3A5F", end_color="1F3A5F", fill_type="solid")
NIVEAUX = {"faible": "Faible", "modere": "Modéré", "eleve": "Élevé", "critique": "Critique"}
MOUVEMENTS = {"hausse": "En hausse", "baisse": "En baisse", "nouveau": "Nouveau", "sorti": "Plus coté"}
STATUTS_ACTION = {"a_faire": "À faire", "en_cours": "En cours", "faite": "Faites", "abandonnee": "Abandonnées"}


def _date(jour):
    return jour.strftime("%d/%m/%Y") if jour else ""


def exporter_rapport(rapport):
    classeur = openpyxl.Workbook()
    feuille = classeur.active
    feuille.title = f"Risques T{rapport['trimestre']} {rapport['annee']}"
    feuille.append([f"Rapport des risques au CA — T{rapport['trimestre']} {rapport['annee']}"])
    feuille["A1"].font = Font(bold=True, size=14)
    feuille.append([f"Du {_date(rapport['debut'])} au {_date(rapport['fin'])}, état au {_date(rapport['repere'])}"])

    def section(titre, entetes, lignes, vide):
        feuille.append([])
        feuille.append([titre])
        feuille.cell(feuille.max_row, 1).font = Font(bold=True, size=12)
        if not lignes:
            feuille.append([vide])
            return
        feuille.append(entetes)
        for cellule in feuille[feuille.max_row]:
            cellule.font, cellule.fill = Font(bold=True, color="FFFFFF"), BLEU
        for ligne in lignes:
            feuille.append(ligne)

    synthese = rapport["synthese"]
    section("Synthèse", ["Rubrique", "Valeur"], [
        *[[f"Risques {libelle.lower()}s", synthese[code]] for code, libelle in NIVEAUX.items()],
        ["Risques jamais évalués", synthese["non_evalues"]],
        ["Incidents du trimestre", len(rapport["incidents"])],
        ["Pertes déclarées (FCFA)", rapport["pertes"]],
        ["Taux de mise en œuvre des recommandations",
         "" if rapport["recommandations"]["taux"] is None else round(rapport["recommandations"]["taux"], 4)],
    ], "")

    def risque(e):
        r = e["residuel"]
        return [e["reference"], e["intitule"], e["categorie"], e["proprietaire"], r["score"], NIVEAUX[r["niveau"]],
                e["escalade"], _date(e["prochaine_revue"])]

    entetes_risque = ["Réf.", "Risque", "Catégorie", "Propriétaire", "Score", "Niveau", "Escalade", "Prochaine revue"]
    section("Risques élevés et critiques", entetes_risque, [risque(e) for e in rapport["principaux"]], "Aucun.")
    section("Évolutions du trimestre", ["Réf.", "Risque", "Score avant", "Score après", "Mouvement"],
            [[m["reference"], m["intitule"], m["avant"], m["apres"], MOUVEMENTS[m["mouvement"]]]
             for m in rapport["evolutions"]], "Aucune.")
    section("Risques hors appétence", entetes_risque + ["Seuil toléré"],
            [risque(e) + [e["seuil"]] for e in rapport["hors_appetence"]], "Aucun.")
    section("Revues en retard", ["Réf.", "Risque", "Propriétaire", "Dernière évaluation", "Revue prévue"],
            [[e["reference"], e["intitule"], e["proprietaire"], _date(e["derniere_evaluation"]),
              _date(e["prochaine_revue"]) or "Jamais évalué"] for e in rapport["revues_en_retard"]], "Aucune.")
    section("Incidents du trimestre", ["Date", "Incident", "Type", "Quasi-incident", "Perte (FCFA)", "Statut"],
            [[_date(i["date"]), i["titre"], i["type"], "Oui" if i["quasi_incident"] else "Non", i["perte"], i["statut"]]
             for i in rapport["incidents"]], "Aucun.")
    actions = rapport["actions"]
    section("Plans de traitement", ["Statut", "Actions"],
            [[STATUTS_ACTION[code], nombre] for code, nombre in actions["par_statut"].items()], "")
    section("Actions de traitement en retard", ["Risque", "Action", "Échéance"],
            [[a["risque"], a["libelle"], _date(a["echeance"])] for a in actions["en_retard"]], "Aucune.")
    section("Recommandations d'audit en retard", ["Recommandation", "Échéance", "Statut"],
            [[r["libelle"], _date(r["echeance"]), r["statut"]] for r in rapport["recommandations"]["en_retard"]],
            "Aucune.")

    for colonne, largeur in zip("ABCDEFGHI", (14, 48, 22, 22, 12, 12, 34, 16, 12)):
        feuille.column_dimensions[colonne].width = largeur
    return classeur
