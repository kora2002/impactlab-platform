from django.contrib import admin

from .models import Affectation, Entite


@admin.register(Entite)
class EntiteAdmin(admin.ModelAdmin):
    list_display  = ['nom', 'type', 'parent', 'responsable', 'devise']
    list_filter   = ['type']
    search_fields = ['nom', 'ville']


admin.site.register(Affectation)
