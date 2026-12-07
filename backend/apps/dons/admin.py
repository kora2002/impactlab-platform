from django.contrib import admin
from .models import Don, Donateur


@admin.register(Donateur)
class DonateurAdmin(admin.ModelAdmin):
    list_display  = ['nom', 'prenom', 'type', 'segment', 'consentement']
    list_filter   = ['type']
    search_fields = ['nom', 'prenom', 'email']


@admin.register(Don)
class DonAdmin(admin.ModelAdmin):
    list_display = ['numero', 'donateur', 'date', 'forme', 'montant', 'statut']
    list_filter  = ['forme', 'statut']
