from django.contrib import admin
from .models import Benevole, Indemnite, Pointage


@admin.register(Benevole)
class BenevoleAdmin(admin.ModelAdmin):
    list_display  = ['nom', 'prenom', 'statut', 'date_engagement', 'date_charte']
    list_filter   = ['statut']
    search_fields = ['nom', 'prenom', 'email']


@admin.register(Pointage)
class PointageAdmin(admin.ModelAdmin):
    list_display = ['benevole', 'date', 'heures', 'taux']


@admin.register(Indemnite)
class IndemniteAdmin(admin.ModelAdmin):
    list_display = ['benevole', 'date', 'nature', 'montant', 'base']
