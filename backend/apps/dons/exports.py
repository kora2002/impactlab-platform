import openpyxl
from openpyxl.styles import Font

ENTETES = ["N°", "Date", "Nom et adresse du donateur", "Courriel", "Montant (FCFA)", "Nature du don", "Mode de paiement",
           "Affectation", "Signature du représentant légal"]


def exporter_registre(annee, dons):
    """Registre des dons au modèle du manuel (M13-06) ; la signature se porte à la main sur l'impression."""
    classeur = openpyxl.Workbook()
    feuille = classeur.active
    feuille.title = f"Registre {annee}"
    feuille.append([f"Registre des dons — {annee}"])
    feuille["A1"].font = Font(bold=True, size=14)
    feuille.append([])
    feuille.append(ENTETES)
    for cellule in feuille[3]:
        cellule.font = Font(bold=True)
    for don in dons:
        donateur = don.donateur
        nature = don.get_forme_display() + (f" ({don.get_type_nature_display().lower()})" if don.type_nature else "")
        affectation = don.projet.code if don.projet_id else (don.programme.nom if don.programme_id else "")
        feuille.append([don.numero, don.date.strftime("%d/%m/%Y"), ", ".join(filter(None, [str(donateur), donateur.adresse])),
                        donateur.email, don.montant, nature, don.get_mode_display(), affectation, ""])
        feuille.cell(feuille.max_row, 5).number_format = '# ##0'
    for colonne, largeur in zip("ABCDEFGHI", (14, 12, 40, 28, 16, 28, 16, 20, 30)):
        feuille.column_dimensions[colonne].width = largeur
    return classeur
