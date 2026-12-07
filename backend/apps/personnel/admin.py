from django.contrib import admin
from .models import Absence, Agent, Contrat, FeuilleTemps


@admin.register(Agent)
class AgentAdmin(admin.ModelAdmin):
    list_display  = ['matricule', 'nom', 'prenom', 'entite', 'date_entree', 'date_sortie']
    search_fields = ['matricule', 'nom', 'prenom']


@admin.register(Contrat)
class ContratAdmin(admin.ModelAdmin):
    list_display = ['agent', 'type', 'poste', 'debut', 'fin']


@admin.register(FeuilleTemps)
class FeuilleTempsAdmin(admin.ModelAdmin):
    list_display = ['agent', 'mois', 'statut']
    list_filter  = ['statut']


@admin.register(Absence)
class AbsenceAdmin(admin.ModelAdmin):
    list_display = ['agent', 'type', 'debut', 'fin', 'jours', 'statut']
    list_filter  = ['type', 'statut']
