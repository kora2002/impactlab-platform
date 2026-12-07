from django.contrib import admin

from .models import Convention, ModeleConvention, Partenaire


@admin.register(Partenaire)
class PartenaireAdmin(admin.ModelAdmin):
    list_display  = ['nom', 'categorie', 'etape', 'bailleur']
    list_filter   = ['categorie', 'etape']
    search_fields = ['nom', 'sigle']


@admin.register(Convention)
class ConventionAdmin(admin.ModelAdmin):
    list_display  = ['reference', 'partenaire', 'type', 'statut', 'date_fin']
    list_filter   = ['statut', 'type']
    search_fields = ['reference', 'objet']


admin.site.register(ModeleConvention)
