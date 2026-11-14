from django.contrib import admin
from .models import PTBA, PlanStrategique

@admin.register(PlanStrategique)
class PlanStrategiqueAdmin(admin.ModelAdmin):
    list_display = ['intitule', 'code', 'annee_debut', 'duree', 'statut']
    list_filter  = ['statut']

@admin.register(PTBA)
class PTBAAdmin(admin.ModelAdmin):
    list_display = ['plan', 'annee', 'statut', 'plafond_fonctionnement']
    list_filter  = ['plan', 'statut']
