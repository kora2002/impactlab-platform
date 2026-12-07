from django.contrib import admin
from .models import Contenu, Modele, Proposition


@admin.register(Proposition)
class PropositionAdmin(admin.ModelAdmin):
    list_display  = ['reference', 'intitule', 'bailleur', 'statut', 'date_limite']
    list_filter   = ['statut']
    search_fields = ['reference', 'intitule']


admin.site.register(Modele)
admin.site.register(Contenu)
