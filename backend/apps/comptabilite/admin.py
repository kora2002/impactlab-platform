from django.contrib import admin

from .models import Compte, Exercice, ImportPlan, Journal


@admin.register(Compte)
class CompteAdmin(admin.ModelAdmin):
    list_display, list_filter, search_fields = ['numero', 'intitule', 'classe', 'imputable', 'actif'], ['classe', 'imputable', 'actif'], ['numero', 'intitule']

    def has_delete_permission(self, request, obj=None):
        return False  # un compte se désactive, il ne se supprime pas


admin.site.register(Journal)
admin.site.register(Exercice)


@admin.register(ImportPlan)
class ImportPlanAdmin(admin.ModelAdmin):
    list_display = ['date', 'nom_fichier', 'nb_comptes', 'auteur']

    def has_change_permission(self, request, obj=None):
        return False
