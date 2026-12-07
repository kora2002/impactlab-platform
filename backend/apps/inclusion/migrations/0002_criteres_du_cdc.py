from django.db import migrations

# Exemples de critères de vulnérabilité donnés par le cahier des charges (M27-03), modifiables ensuite par la Direction
CRITERES = [
    ("neet", "Jeune sans emploi ni formation"),
    ("cheffe_menage", "Femme cheffe de ménage"),
    ("rural", "Milieu rural"),
    ("deplace", "Personne déplacée"),
    ("faible_revenu", "Faible revenu"),
    ("descolarise", "Déscolarisé(e)"),
]


def creer(apps, schema_editor):
    Critere = apps.get_model("inclusion", "CritereVulnerabilite")
    for ordre, (code, libelle) in enumerate(CRITERES, start=1):
        Critere.objects.get_or_create(code=code, defaults={"libelle": libelle, "ordre": ordre})


def retirer(apps, schema_editor):
    apps.get_model("inclusion", "CritereVulnerabilite").objects.filter(
        code__in=[code for code, _ in CRITERES], profils__isnull=True).delete()


class Migration(migrations.Migration):

    dependencies = [("inclusion", "0001_initial")]

    operations = [migrations.RunPython(creer, retirer)]
