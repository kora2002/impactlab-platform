"""Import des rapports Conductor : un fichier par table, aux colonnes de l'annexe A du cahier des charges."""
import re

from django.db import transaction

from . import lecture as L
from .donnees import enregistrer_releve
from .models import Anomalie, Doublon, ImportConductor, JeuneLeader, JeunePair, PresenceJL, PresenceJour

LIBELLES = {
    "jp": "Jeunes Pairs", "jl": "Jeunes Leaders", "apprentissage": "Progrès d'apprentissage",
    "connexion": "Login Activity", "presence_jl": "Résumé de la présence",
    "presence_jour": "Présence quotidienne", "anomalies": "Questions opérationnelles",
    "doublons": "Doublons",
}

# (champ du modèle, convertisseur, en-tête de l'annexe A, autres en-têtes acceptés…)
# Un champ None est une colonne de l'annexe A qu'on ne stocke pas : elle figure dans le modèle à télécharger.
COLONNES = {
    "jp": [
        ("id_jp", L.texte, "ID_JP"),
        ("nom", L.texte, "Nom"),
        ("genre", L.genre, "Genre", "Sexe"),
        ("date_naissance", L.date_, "Date_naissance", "Date de naissance"),
        ("telephone", L.texte, "Telephone"),
        ("email", L.texte, "Email"),
        ("consentement", L.oui_non, "Consentement"),
        ("pdh", L.oui_non, "PDH"),
        ("deplace", L.oui_non, "Deplace"),
        ("refugie", L.oui_non, "Refugie"),
        ("rural", L.oui_non, "Rural"),
        ("nb_enfants", L.entier, "Nb_enfants", "Enfants"),
        ("jeune_leader", L.texte, "Jeune_Leader", "JL"),
        ("classe", L.texte, "Classe"),
        ("cohorte", L.cohorte, "Cohorte"),
        ("pct_presence", L.taux, "Pct_presence", "Presence"),
        ("statut_conductor", L.statut_jp, "Statut_Conductor", "Statut"),
        ("motif_abandon", L.texte, "Motif_abandon"),
        ("date_enregistrement", L.date_, "Date_enregistrement"),
        (None, None, "Round"),
        ("est_test", L.oui_non, "Est_test"),
    ],
    "jl": [
        ("nom", L.texte, "Nom"),
        ("email", L.texte, "Email"),
        ("genre", L.genre, "Genre"),
        ("pdh", L.oui_non, "PDH"),
        ("statut", L.statut_jl, "Statut"),
        ("cohorte", L.texte, "Cohorte"),
        ("nb_jp", L.entier, "Nb_JP", "Jeunes Pairs"),
        ("modules_faits", L.entier, "Modules_faits"),
        ("modules_total", L.entier, "Modules_total"),
        ("modules", L.fraction, "Modules_completes"),
        ("date_enregistrement", L.date_, "Date_enregistrement"),
        ("code_conduite", L.oui_non, "Code_conduite"),
        ("protection_enfant", L.oui_non, "Protection_enfant"),
        ("contrat_jl", L.oui_non, "Contrat_JL"),
        ("organisation_hote", L.texte, "Organisation_hote"),
        (None, None, "Round"),
    ],
    "apprentissage": [
        ("nom", L.texte, "Nom"),
        ("email", L.texte, "Email"),
        (None, None, "Statut"),
        ("modules_faits", L.entier, "Modules_faits"),
        ("modules_total", L.entier, "Modules_total"),
        ("modules", L.fraction, "Modules_completes"),
        (None, None, "Pct_achevement"),
        ("nb_en_cours", L.entier, "Nb_en_cours"),
        ("nb_non_commences", L.entier, "Nb_non_commences"),
    ],
    "connexion": [
        ("nom", L.texte, "Nom"),
        ("email", L.texte, "Email"),
        (None, None, "Organisation"),
        (None, None, "Round"),
        ("activite", L.texte, "Activite"),
        ("double_auth", L.oui_non, "Double_auth"),
        ("derniere_connexion", L.date_, "Derniere_connexion"),
        ("derniere_utilisation", L.date_, "Derniere_utilisation"),
        ("pages_vues", L.entier, "Pages_vues"),
    ],
    "presence_jl": [
        ("nom_jl", L.texte, "Nom_JL"),
        ("cohorte", L.texte, "Cohorte"),
        ("indicateur", L.texte, "Indicateur"),
        ("sexe", L.texte, "Sexe"),
        ("valeur", L.nombre, "Valeur"),
    ],
    "presence_jour": [
        ("nom_jl", L.texte, "Nom_JL"),
        ("classe", L.texte, "Classe"),
        ("date", L.date_, "Date"),
        ("id_jp", L.texte, "ID_JP"),
        ("present", L.oui_non, "Present"),
        ("module", L.texte, "Module"),
    ],
    "anomalies": [
        ("nom_jl", L.texte, "Nom_JL"),
        (None, None, "Round"),
        ("classe", L.texte, "Classe"),
        ("date", L.date_, "Date"),
        ("type", L.type_anomalie, "Type"),
    ],
    "doublons": [
        ("groupe", L.texte, "Groupe"),
        ("probabilite", L.taux, "Probabilite"),
        ("nom", L.texte, "Nom"),
        ("date_naissance", L.date_, "Date_naissance"),
        ("email", L.texte, "Email"),
        ("telephone", L.texte, "Telephone"),
        ("jeune_leader", L.texte, "Jeune_Leader"),
        ("organisation", L.texte, "Organisation"),
        ("cohorte", L.texte, "Cohorte"),
        ("pct_presence", L.taux, "Pct_presence"),
        ("type_correspondance", L.texte, "Type_correspondance"),
        ("autre_partenaire", L.oui_non, "Autre_partenaire"),
        ("traite", L.oui_non, "Traite"),
    ],
}

# En-têtes comparés sous leur forme cle(), calculée une fois
_ENTETES = {
    table: [(champ, convertir, [L.cle(e) for e in entetes]) for champ, convertir, *entetes in colonnes if champ]
    for table, colonnes in COLONNES.items()
}
# Noms de fichiers de l'annexe E : JP.csv, JL.csv, PresenceJL.csv…
_TABLE_PAR_NOM = {L.cle(table): table for table in COLONNES}


def entetes_modele(table):
    return [colonne[2] for colonne in COLONNES[table]]


def table_depuis_nom(nom_fichier):
    return _TABLE_PAR_NOM.get(L.cle(nom_fichier.rsplit(".", 1)[0]))


def _convertir(ligne, table):
    valeurs = {}
    for champ, convertir, entetes in _ENTETES[table]:
        brut = next((ligne[e] for e in entetes if ligne.get(e) not in (None, "")), None)
        if brut is not None:
            valeur = convertir(brut)
            if valeur not in (None, ""):
                valeurs[champ] = valeur
    return valeurs


def _importer_jp(round_, lignes):
    objets, rejets, vus = [], [], set()
    for numero, ligne in enumerate(lignes, start=2):
        v = _convertir(ligne, "jp")
        if not v.get("nom"):
            rejets.append(f"Ligne {numero} : nom obligatoire.")
            continue
        naissance = v.get("date_naissance")
        v.setdefault("id_jp", f"{v['nom'].upper()}|{naissance.isoformat() if naissance else ''}")
        if "est_test" not in v:
            # on ne regarde pas le domaine de l'e-mail : « @exemple.test » n'est pas une fiche de test
            identifiant = v.get("email", "").split("@")[0]
            v["est_test"] = bool(re.search(r"\btest", f"{v['nom']} {identifiant}", re.I))
        identite = (v["id_jp"], v.get("cohorte"))
        if identite in vus:
            continue  # doublon exact ID_JP + cohorte (annexe E.1, étape 9)
        vus.add(identite)
        objets.append(JeunePair(round=round_, **v))
    JeunePair.objects.filter(round=round_).delete()
    JeunePair.objects.bulk_create(objets, batch_size=1000)
    return len(objets), rejets


def _importer_simple(table, modele, requis, ignorer=lambda v: False):
    def importer_table(round_, lignes):
        objets, rejets = [], []
        for numero, ligne in enumerate(lignes, start=2):
            v = _convertir(ligne, table)
            manquants = [champ for champ in requis if champ not in v]
            if manquants:
                rejets.append(f"Ligne {numero} : {', '.join(manquants)} manquant(s) ou illisible(s).")
            elif not ignorer(v):
                objets.append(modele(round=round_, **v))
        modele.objects.filter(round=round_).delete()
        modele.objects.bulk_create(objets, batch_size=1000)
        return len(objets), rejets
    return importer_table


def _importer_doublons(round_, lignes):
    # « traite » est saisi par le MERL : on le reprend quand le fichier ne le donne pas
    anciens = {(d.groupe, d.email.lower()): d.traite for d in Doublon.objects.filter(round=round_)}
    objets, rejets = [], []
    for numero, ligne in enumerate(lignes, start=2):
        v = _convertir(ligne, "doublons")
        if "groupe" not in v:
            rejets.append(f"Ligne {numero} : groupe manquant.")
            continue
        v.setdefault("traite", anciens.get((v["groupe"], v.get("email", "").lower()), False))
        objets.append(Doublon(round=round_, **v))
    Doublon.objects.filter(round=round_).delete()
    Doublon.objects.bulk_create(objets, batch_size=1000)
    return len(objets), rejets


def _importer_jl(table):
    def importer_table(round_, lignes):
        existants = {jl.email: jl for jl in JeuneLeader.objects.filter(round=round_)}
        vus, rejets = set(), []
        for numero, ligne in enumerate(lignes, start=2):
            v = _convertir(ligne, table)
            email = v.pop("email", "").lower()
            if not email:
                rejets.append(f"Ligne {numero} : e-mail obligatoire.")
                continue
            faits, total = v.pop("modules", (None, None))  # « 9 / 14 » en une seule colonne
            if total is not None:
                v["modules_faits"], v["modules_total"] = faits, total
            jl = existants.get(email) or JeuneLeader(round=round_, email=email, nom=email)
            for champ, valeur in v.items():
                setattr(jl, champ, valeur)
            jl.save()
            existants[email] = jl
            vus.add(email)
        if table == "jl" and vus:
            # Le rapport « JL enregistrés » fait foi sur la liste des JL du Round
            JeuneLeader.objects.filter(round=round_).exclude(email__in=vus).delete()
        return len(vus), rejets
    return importer_table


_IMPORTEURS = {
    "jp": _importer_jp,
    "jl": _importer_jl("jl"),
    "apprentissage": _importer_jl("apprentissage"),
    "connexion": _importer_jl("connexion"),
    "presence_jl": _importer_simple(
        "presence_jl", PresenceJL, ["nom_jl", "indicateur", "sexe"],
        ignorer=lambda v: L.cle(v["nom_jl"]) in ("total", "totaux")),
    "presence_jour": _importer_simple("presence_jour", PresenceJour, ["date", "id_jp"]),
    "anomalies": _importer_simple("anomalies", Anomalie, ["nom_jl", "date"]),
    "doublons": _importer_doublons,
}


@transaction.atomic
def importer(table, fichier, round_, date_ref, utilisateur=None):
    """Remplace les données du Round pour cette table. Lève ValueError (et n'écrit rien) si le fichier est inutilisable."""
    lignes = L.lire_fichier(fichier)
    if not lignes:
        raise ValueError("Fichier vide ou illisible.")
    attendus = {e for _, _, entetes in _ENTETES[table] for e in entetes}
    if not attendus & set(lignes[0]):
        raise ValueError("Aucune colonne reconnue. Colonnes attendues : " + ", ".join(entetes_modele(table)) + ".")

    nb_lignes, rejets = _IMPORTEURS[table](round_, lignes)
    if nb_lignes == 0:
        raise ValueError("Aucune ligne valide. " + " ".join(rejets[:3]))

    avertissements = []
    precedent = ImportConductor.objects.filter(round=round_, table=table).first()
    if precedent and nb_lignes < precedent.nb_lignes * 0.98:
        avertissements.append(
            f"Baisse de plus de 2 % : {nb_lignes} lignes contre {precedent.nb_lignes} à l'import précédent.")

    ImportConductor.objects.create(
        round=round_, table=table, date_ref=date_ref, nb_lignes=nb_lignes, nb_rejets=len(rejets),
        fichier=(getattr(fichier, "name", "") or "")[:200], utilisateur=utilisateur)
    enregistrer_releve(round_)
    return {
        "table": table, "libelle": LIBELLES[table], "lignes": nb_lignes,
        "nb_rejets": len(rejets), "rejets": rejets[:20], "avertissements": avertissements,
    }
