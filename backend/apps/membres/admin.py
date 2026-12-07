from django.contrib import admin
from .models import Bareme, Membre, Paiement

@admin.register(Membre)
class MembreAdmin(admin.ModelAdmin):
    list_display  = ['numero', 'nom', 'prenom', 'categorie', 'statut', 'date_adhesion']
    list_filter   = ['categorie', 'statut']
    search_fields = ['nom', 'prenom', 'numero']

@admin.register(Paiement)
class PaiementAdmin(admin.ModelAdmin):
    list_display = ['numero_recu', 'membre', 'nature', 'annee', 'montant', 'date']

@admin.register(Bareme)
class BaremeAdmin(admin.ModelAdmin):
    list_display = ['annee', 'droit_adhesion', 'cotisation_physique', 'cotisation_morale', 'date_limite']
