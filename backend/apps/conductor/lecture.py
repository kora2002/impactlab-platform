"""Lecture des fichiers et des valeurs brutes de Conductor (annexe E du cahier des charges)."""
import csv
import io
import re
import unicodedata
from datetime import date, datetime

import openpyxl

MOIS_EN = {m: i for i, m in enumerate(
    ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], start=1)}
VIDES = {"", "—", "-", "n/a", "na", "null", "none"}

GENRES = {"f": "F", "femme": "F", "female": "F", "feminin": "F",
          "m": "M", "homme": "M", "male": "M", "masculin": "M"}
STATUTS_JL = {"deploy": "Déployé", "disqualifi": "Disqualifié", "registered": "Enregistré",
              "enregistr": "Enregistré", "drop": "Abandonné", "abandon": "Abandonné",
              "reserv": "Réservé", "graduat": "Diplômé", "diplom": "Diplômé"}
STATUTS_JP = {"inscrit": "Inscrit", "enrolled": "Inscrit", "registered": "Inscrit",
              "encours": "En cours", "inprogress": "En cours",
              "termin": "Terminé", "complet": "Terminé",
              "abandon": "Abandonné", "drop": "Abandonné"}


def cle(valeur):
    """Forme de comparaison sans accent, casse ni séparateur : « Jeanne D’arc » == « JEANNE D'ARC »."""
    sans_accent = unicodedata.normalize("NFKD", str(valeur or "")).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]", "", sans_accent.lower())


def texte(valeur):
    if valeur is None:
        return ""
    if isinstance(valeur, float) and valeur.is_integer():
        valeur = int(valeur)  # un téléphone lu dans Excel arrive en 2250707000000.0
    resultat = str(valeur).strip()
    return "" if resultat.lower() in VIDES else resultat


def oui_non(valeur):
    reponse = cle(valeur)
    if reponse in {"oui", "yes", "true", "vrai", "1", "x", "o", "y"}:
        return True
    if reponse in {"non", "no", "false", "faux", "0", "n"}:
        return False
    return None


def nombre(valeur):
    """Nombre décimal, à virgule ou à point ; None si la cellule est vide."""
    if isinstance(valeur, (int, float)) and not isinstance(valeur, bool):
        return float(valeur)
    brut = re.sub(r"[\s \xa0%]", "", texte(valeur)).replace(",", ".")
    try:
        return float(brut)
    except ValueError:
        return None


def entier(valeur):
    resultat = nombre(valeur)
    return None if resultat is None else int(resultat)


def taux(valeur):
    """Proportion entre 0 et 1 : accepte 0,9286 comme « 92.86 % »."""
    resultat = nombre(valeur)
    if resultat is None:
        return None
    return resultat / 100 if "%" in str(valeur) or resultat > 1 else resultat


def fraction(valeur):
    """« 9 / 14 » → (9, 14)."""
    trouve = re.match(r"\s*(\d+)\s*/\s*(\d+)", str(valeur or ""))
    return (int(trouve[1]), int(trouve[2])) if trouve else (None, None)


def _date(annee, mois, jour):
    try:
        return date(annee, mois, jour)
    except ValueError:
        return None


def date_(valeur):
    """Date depuis une cellule Excel, « 11/11/2026 12:13 », « 2026-11-05 » ou « Jun 12, 2026 (151 days ago) »."""
    if isinstance(valeur, datetime):
        return valeur.date()
    if isinstance(valeur, date):
        return valeur
    brut = texte(valeur).split("(")[0].strip()
    trouve = re.match(r"(\d{4})-(\d{1,2})-(\d{1,2})", brut)
    if trouve:
        return _date(int(trouve[1]), int(trouve[2]), int(trouve[3]))
    trouve = re.match(r"(\d{1,2})/(\d{1,2})/(\d{4})", brut)
    if trouve:
        return _date(int(trouve[3]), int(trouve[2]), int(trouve[1]))
    trouve = re.match(r"([A-Za-z]{3})[a-z]*\.? (\d{1,2}),? (\d{4})", brut)
    if trouve and trouve[1].lower() in MOIS_EN:
        return _date(int(trouve[3]), MOIS_EN[trouve[1].lower()], int(trouve[2]))
    return None


def cohorte(valeur):
    """« Cohorte : 2 » → 2 ; « N/A » ou vide → None."""
    trouve = re.search(r"\d+", texte(valeur))
    return int(trouve.group()) if trouve else None


def genre(valeur):
    reponse = cle(valeur)
    return GENRES.get(reponse, "Autre" if reponse else "")


def _traduire(table, valeur):
    reponse = cle(valeur)
    return next((fr for debut, fr in table.items() if reponse.startswith(debut)), texte(valeur))


def statut_jl(valeur):
    return _traduire(STATUTS_JL, valeur)


def statut_jp(valeur):
    return _traduire(STATUTS_JP, valeur)


def type_anomalie(valeur):
    reponse = cle(valeur)
    if "module" in reponse:
        return "Plus de 3 modules"
    if "presence" in reponse or "attendance" in reponse:
        return "Présence non saisie"
    return texte(valeur)


def lire_fichier(fichier):
    """Lignes d'un CSV ou de la première feuille d'un XLSX, en dictionnaires {cle(en-tête): valeur}."""
    nom = (getattr(fichier, "name", "") or "").lower()
    if nom.endswith((".xlsx", ".xlsm")):
        feuille = openpyxl.load_workbook(fichier, read_only=True, data_only=True).active
        lignes = [list(ligne) for ligne in feuille.iter_rows(values_only=True)]
    else:
        contenu = fichier.read()
        if isinstance(contenu, bytes):
            try:
                contenu = contenu.decode("utf-8-sig")
            except UnicodeDecodeError:
                contenu = contenu.decode("cp1252")  # CSV enregistré par Excel sous Windows
        premiere = contenu.split("\n", 1)[0]
        separateur = max(";,\t", key=premiere.count)
        lignes = list(csv.reader(io.StringIO(contenu), delimiter=separateur))
    lignes = [ligne for ligne in lignes if any(cellule not in (None, "") for cellule in ligne)]
    if not lignes:
        return []
    entetes = [cle(cellule) for cellule in lignes[0]]
    return [dict(zip(entetes, ligne)) for ligne in lignes[1:]]
