from django.contrib import admin

from .models import Article, Bareme, Immobilisation, Ressource, Rubrique

# Courriers et archives restent hors de l'administration Django : leurs fichiers ne sortent que par les vues protégées.
admin.site.register([Bareme, Rubrique, Article, Immobilisation, Ressource])
