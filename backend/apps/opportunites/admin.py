from django.contrib import admin

from .models import Opportunite, Piece, Source


@admin.register(Opportunite)
class OpportuniteAdmin(admin.ModelAdmin):
    list_display  = ['reference', 'intitule', 'bailleur', 'statut', 'date_limite']
    list_filter   = ['statut', 'type']
    search_fields = ['reference', 'intitule', 'reference_appel']


admin.site.register(Source)
admin.site.register(Piece)
