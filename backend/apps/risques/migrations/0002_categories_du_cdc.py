from django.db import migrations

# Taxonomie de M28-02 (cahier des charges IMPACT'LAB 360), modifiable ensuite par la Direction
CATEGORIES = [
    ("strategique", "Stratégique"),
    ("financier", "Financier"),
    ("fraude", "Fraude et corruption"),
    ("operationnel", "Opérationnel"),
    ("conformite", "Conformité et juridique"),
    ("reputation", "Réputation"),
    ("securite", "Sécurité des personnes"),
    ("peas", "Protection contre l'exploitation et les abus sexuels"),
    ("si", "Systèmes d'information et cybersécurité"),
    ("environnemental", "Environnemental et social"),
    ("dependance", "Dépendance aux bailleurs"),
    ("continuite", "Continuité"),
]


def creer(apps, schema_editor):
    Categorie = apps.get_model("risques", "Categorie")
    for ordre, (code, libelle) in enumerate(CATEGORIES, start=1):
        Categorie.objects.get_or_create(code=code, defaults={"libelle": libelle, "ordre": ordre})


def retirer(apps, schema_editor):
    apps.get_model("risques", "Categorie").objects.filter(
        code__in=[code for code, _ in CATEGORIES], risques__isnull=True).delete()


class Migration(migrations.Migration):

    dependencies = [("risques", "0001_initial")]

    operations = [migrations.RunPython(creer, retirer)]
