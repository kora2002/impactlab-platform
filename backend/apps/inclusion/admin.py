from django.contrib import admin
from .models import CibleInclusion, CritereVulnerabilite

# Les profils d'inclusion (données sensibles) ne sont volontairement pas exposés dans l'administration.

@admin.register(CritereVulnerabilite)
class CritereVulnerabiliteAdmin(admin.ModelAdmin):
    list_display = ['libelle', 'code', 'ordre', 'actif']

@admin.register(CibleInclusion)
class CibleInclusionAdmin(admin.ModelAdmin):
    list_display = ['cohorte', 'part_femmes', 'part_handicap', 'part_vulnerables', 'part_jeunes']
