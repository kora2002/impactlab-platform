from django.contrib import admin

from .models import Declaration, Formation, Habilitation, Signature

# Les alertes restent hors de l'administration Django : elles ne s'ouvrent qu'à travers les droits et le journal du module.
admin.site.register([Habilitation, Declaration, Signature, Formation])
