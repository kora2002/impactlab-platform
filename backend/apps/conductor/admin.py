from django.contrib import admin
from .models import CibleCohorte, ImportConductor

@admin.register(CibleCohorte)
class CibleCohorteAdmin(admin.ModelAdmin):
    list_display = ['round', 'cohorte', 'date_debut', 'date_fin', 'cible_jp', 'cible_pdh']
    list_filter  = ['round']

@admin.register(ImportConductor)
class ImportConductorAdmin(admin.ModelAdmin):
    list_display = ['round', 'table', 'date_ref', 'nb_lignes', 'nb_rejets', 'utilisateur', 'created_at']
    list_filter  = ['round', 'table']
