from django.contrib import admin

from .models import Abonnement, Application, ComptePortail, Consentement, Envoi, Fusion, Identifiant, PaiementEnLigne

admin.site.register([Application, Abonnement, Envoi, Identifiant, Consentement, Fusion, ComptePortail, PaiementEnLigne])
