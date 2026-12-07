from django.contrib import admin
from .models import Intervenant, Livrable, Mission


@admin.register(Intervenant)
class IntervenantAdmin(admin.ModelAdmin):
    list_display  = ['nom', 'statut', 'cnps_validite', 'actif']
    list_filter   = ['statut', 'actif']
    search_fields = ['nom', 'expertises']


@admin.register(Mission)
class MissionAdmin(admin.ModelAdmin):
    list_display = ['intitule', 'intervenant', 'debut', 'honoraires', 'statut']
    list_filter  = ['statut']


@admin.register(Livrable)
class LivrableAdmin(admin.ModelAdmin):
    list_display = ['libelle', 'mission', 'echeance', 'montant', 'statut']
    list_filter  = ['statut']
