from django.db import migrations

# Organes statutaires et leurs règles (cahier des charges IMPACT'LAB 360, §1.1 et module M02).
# Ce sont des valeurs de départ : chaque règle reste modifiable sur l'organe.
ORGANES = [
    dict(code='AG', nom='Assemblée Générale', reunions_par_an=1,
         quorum_numerateur=2, quorum_denominateur=3, quorum_strict=False,   # 2/3 des membres
         majorite='presents', pouvoirs_max=2),                              # 2 pouvoirs, le sien compris
    dict(code='CA', nom="Conseil d'Administration", reunions_par_an=4,
         quorum_numerateur=1, quorum_denominateur=2, quorum_strict=True,    # majorité des membres
         majorite='exprimes', pouvoirs_max=2, voix_preponderante=True, duree_mandat=5),
    dict(code='BE', nom='Bureau Exécutif', reunions_par_an=12,
         quorum_numerateur=1, quorum_denominateur=2, quorum_strict=True,
         majorite='exprimes', pouvoirs_max=1, duree_mandat=4),
    dict(code='CC', nom='Commissariat aux Comptes', duree_mandat=5),
]


def creer_organes(apps, schema_editor):
    Organe = apps.get_model('gouvernance', 'Organe')
    for organe in ORGANES:
        Organe.objects.get_or_create(code=organe['code'], defaults=organe)


class Migration(migrations.Migration):

    dependencies = [
        ('gouvernance', '0001_initial'),
    ]

    operations = [
        migrations.RunPython(creer_organes, migrations.RunPython.noop),
    ]
