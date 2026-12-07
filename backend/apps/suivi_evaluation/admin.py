from django.contrib import admin
from .models import Evaluation, PlanSE, Retour

@admin.register(PlanSE)
class PlanSEAdmin(admin.ModelAdmin):
    list_display = ['projet', 'statut', 'budget']
    list_filter  = ['statut']

@admin.register(Evaluation)
class EvaluationAdmin(admin.ModelAdmin):
    list_display = ['intitule', 'projet', 'type', 'mode', 'statut']
    list_filter  = ['type', 'statut']

@admin.register(Retour)
class RetourAdmin(admin.ModelAdmin):
    list_display = ['date_reception', 'objet', 'type', 'sensible', 'statut']
    list_filter  = ['type', 'statut', 'sensible']
