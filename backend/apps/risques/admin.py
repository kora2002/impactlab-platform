from django.contrib import admin
from .models import Categorie, Incident, Politique, Recommandation, Risque

@admin.register(Categorie)
class CategorieAdmin(admin.ModelAdmin):
    list_display = ['libelle', 'code', 'ordre', 'active']

@admin.register(Politique)
class PolitiqueAdmin(admin.ModelAdmin):
    list_display = ['version', 'date_approbation', 'resolution']

@admin.register(Risque)
class RisqueAdmin(admin.ModelAdmin):
    list_display  = ['intitule', 'niveau', 'categorie', 'proprietaire', 'statut']
    list_filter   = ['niveau', 'categorie', 'statut']
    search_fields = ['intitule']

@admin.register(Incident)
class IncidentAdmin(admin.ModelAdmin):
    list_display = ['date', 'titre', 'type', 'statut']
    list_filter  = ['type', 'statut']

@admin.register(Recommandation)
class RecommandationAdmin(admin.ModelAdmin):
    list_display = ['libelle', 'source', 'echeance', 'statut']
    list_filter  = ['source', 'statut']
