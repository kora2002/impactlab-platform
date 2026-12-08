"""Authentifications de l'API (M24-01, M24-04) : JWT cloisonné pour les comptes du portail, clé des applications clientes."""
from django.utils import timezone
from rest_framework.authentication import BaseAuthentication
from rest_framework.exceptions import AuthenticationFailed, PermissionDenied
from rest_framework_simplejwt.authentication import JWTAuthentication

# Ce qu'un compte du portail peut appeler : son espace et son profil (changer son mot de passe)
OUVERTS = ('/api/portail/espace/', '/api/users/profil/', '/api/users/changer-mdp/')


class JWTCloisonne(JWTAuthentication):
    """Le JWT habituel ; un compte du portail n'atteint que son espace, quel que soit le rôle inscrit sur son compte."""

    def authenticate(self, request):
        resultat = super().authenticate(request)
        if resultat and hasattr(resultat[0], 'compte_portail') and not request.path_info.startswith(OUVERTS):
            raise PermissionDenied("Un compte du portail n'ouvre que son propre espace.")
        return resultat


class CleApi(BaseAuthentication):
    """Clé d'une application cliente, dans l'en-tête X-Cle-Api ; request.auth porte l'application."""

    def authenticate(self, request):
        from django.contrib.auth.models import AnonymousUser  # imports différés : ce module est chargé par les réglages de DRF

        from .models import Application
        from .regles import hacher
        cle = request.headers.get('X-Cle-Api')
        if not cle:
            return None
        application = Application.objects.filter(cle_hachee=hacher(cle), revoquee_le__isnull=True).first()
        if not application:
            raise AuthenticationFailed("Clé d'API inconnue ou révoquée.")
        Application.objects.filter(pk=application.pk).update(utilise_le=timezone.now())
        return AnonymousUser(), application

    def authenticate_header(self, request):
        return 'X-Cle-Api'  # sans clé : 401 plutôt que 403
