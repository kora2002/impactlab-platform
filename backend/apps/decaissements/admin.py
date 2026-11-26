from django.contrib import admin

from .models import Decision, Fournisseur, LigneBudgetaire, MouvementCaisse, Requisition


@admin.register(LigneBudgetaire)
class LigneBudgetaireAdmin(admin.ModelAdmin):
    list_display = ['projet', 'code', 'libelle', 'montant_prevu', 'convention']
    list_filter  = ['projet']


@admin.register(Requisition)
class RequisitionAdmin(admin.ModelAdmin):
    list_display  = ['reference', 'objet', 'projet', 'demandeur', 'statut', 'created_at']
    list_filter   = ['statut', 'projet']
    search_fields = ['reference', 'objet']


@admin.register(Decision)
class DecisionAdmin(admin.ModelAdmin):
    """Piste d'audit : lecture seule."""
    list_display = ['requisition', 'etape', 'sens', 'auteur', 'derogation', 'date']

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(Fournisseur)
class FournisseurAdmin(admin.ModelAdmin):
    list_display  = ['nom', 'rccm', 'ncc', 'telephone', 'liste_noire']
    list_filter   = ['liste_noire']
    search_fields = ['nom', 'rccm', 'ncc']


@admin.register(MouvementCaisse)
class MouvementCaisseAdmin(admin.ModelAdmin):
    """Brouillard de caisse : lecture seule, les mouvements naissent des paiements et des approvisionnements."""
    list_display = ['numero', 'date', 'sens', 'montant', 'libelle', 'auteur']
    list_filter  = ['sens']

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
