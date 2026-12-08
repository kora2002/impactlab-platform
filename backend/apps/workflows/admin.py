from django.contrib import admin

from .models import Journal


@admin.register(Journal)
class JournalAdmin(admin.ModelAdmin):
    """Consultation seule (M20-05) : ni ajout, ni modification, ni suppression."""
    list_display  = ['date', 'compte_nom', 'methode', 'chemin', 'statut', 'ip']
    list_filter   = ['methode', 'statut']
    search_fields = ['compte_nom', 'chemin', 'objet']

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
