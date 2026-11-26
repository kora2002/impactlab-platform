from django.contrib import admin
from .models import Mandat, Organe, Reunion

@admin.register(Organe)
class OrganeAdmin(admin.ModelAdmin):
    list_display = ['code', 'nom', 'reunions_par_an', 'pouvoirs_max', 'voix_preponderante', 'duree_mandat']

@admin.register(Mandat)
class MandatAdmin(admin.ModelAdmin):
    list_display  = ['personne', 'organe', 'fonction', 'date_debut', 'date_fin', 'statut']
    list_filter   = ['organe', 'statut']
    search_fields = ['personne']

@admin.register(Reunion)
class ReunionAdmin(admin.ModelAdmin):
    list_display = ['organe', 'type', 'date', 'lieu', 'statut']
    list_filter  = ['organe', 'statut']
