from django.db import migrations

# Journaux du CDC SYCEBNL §10.2 ; AN porte les à-nouveaux d'ouverture d'exercice.
JOURNAUX = [('ACH', 'Achats'), ('VTE', 'Ventes et recettes'), ('BQ', 'Banque'), ('CAI', 'Caisse'),
            ('OD', 'Opérations diverses'), ('PAI', 'Paie'), ('IMM', 'Immobilisations'), ('AN', 'À-nouveaux')]


def creer(apps, schema_editor):
    Journal = apps.get_model('comptabilite', 'Journal')
    for code, libelle in JOURNAUX:
        Journal.objects.get_or_create(code=code, defaults={'libelle': libelle})


class Migration(migrations.Migration):
    dependencies = [('comptabilite', '0001_initial')]
    operations = [migrations.RunPython(creer, migrations.RunPython.noop)]
