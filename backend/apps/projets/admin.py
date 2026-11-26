from django.contrib import admin
from .models import Intervenant, Projet

@admin.register(Intervenant)
class IntervenantAdmin(admin.ModelAdmin):
    list_display  = ['nom', 'fonction']
    search_fields = ['nom']

@admin.register(Projet)
class ProjetAdmin(admin.ModelAdmin):
    list_display = ['code', 'intitule', 'programme', 'phase', 'chef_projet']
    list_filter  = ['programme', 'phase']
