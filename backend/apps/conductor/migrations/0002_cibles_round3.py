from datetime import date

from django.db import migrations

# Cibles contractuelles du Round 3 (annexe A.3 du cahier des charges du 11/11/2026).
# La cible PDH du Round (135) se saisit une seule fois, sur la cohorte 1.
COHORTES = [
    (1, date(2026, 5, 21), date(2026, 6, 21), 135),
    (2, date(2026, 9, 15), date(2026, 10, 27), None),
    (3, date(2026, 10, 5), date(2026, 11, 17), None),
]


def creer_cibles(apps, schema_editor):
    CibleCohorte = apps.get_model('conductor', 'CibleCohorte')
    for cohorte, debut, fin, cible_pdh in COHORTES:
        # les autres champs prennent les valeurs par défaut du modèle : 750 JP, 70 % de femmes,
        # seuil de présence 70 %, inactivité 30 jours
        CibleCohorte.objects.get_or_create(
            round='Round 3', cohorte=cohorte,
            defaults={'date_debut': debut, 'date_fin': fin, 'cible_pdh': cible_pdh})


class Migration(migrations.Migration):

    dependencies = [
        ('conductor', '0001_initial'),
    ]

    operations = [
        migrations.RunPython(creer_cibles, migrations.RunPython.noop),
    ]
