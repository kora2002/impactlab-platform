from django.contrib import admin

from .models import Parametres, Suivi, ValeurReference

admin.site.register([Suivi, ValeurReference, Parametres])
