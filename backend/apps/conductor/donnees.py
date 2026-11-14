"""Accès aux données : charge un Round pour indicateurs.py et enregistre le relevé du jour."""
from datetime import date

from django.db.models import Count

from .indicateurs import synthese
from .models import (
    Anomalie, CibleCohorte, Doublon, ImportConductor, JeuneLeader, JeunePair, PresenceJL, PresenceJour, ReleveKPI,
)


def charger(round_):
    """Données d'un Round en listes de dictionnaires. Les fiches de test sont exclues partout."""
    # Les tables contiennent le dernier fichier importé : la date de référence est celle de cet import,
    # même s'il s'agit d'un relevé plus ancien que le précédent.
    dernier = ImportConductor.objects.filter(round=round_).first()
    return {
        "round": round_,
        "date_ref": dernier.date_ref if dernier else date.today(),
        "cibles": list(CibleCohorte.objects.filter(round=round_).values()),
        "jps": list(JeunePair.objects.filter(round=round_, est_test=False).values()),
        "nb_tests": JeunePair.objects.filter(round=round_, est_test=True).count(),
        "jls": list(JeuneLeader.objects.filter(round=round_).values()),
        "anomalies": list(Anomalie.objects.filter(round=round_).values()),
        "doublons": list(Doublon.objects.filter(round=round_).values()),
        "presence_jl": list(PresenceJL.objects.filter(round=round_).values()),
        # nombre de séances connues par JP
        "seances": dict(PresenceJour.objects.filter(round=round_).values_list("id_jp").annotate(n=Count("id"))),
    }


def enregistrer_releve(round_):
    """Écrit dans l'historique la valeur de chaque indicateur à la date du relevé."""
    donnees = charger(round_)
    for code, valeur in synthese(donnees)["releve"].items():
        ReleveKPI.objects.update_or_create(
            round=round_, date_ref=donnees["date_ref"], code=code, defaults={"valeur": valeur})
