"""Documentation OpenAPI (M24-02) : les deux authentifications du module, pour le bouton « Authorize » de /api/docs/."""
from drf_spectacular.contrib.rest_framework_simplejwt import SimpleJWTScheme
from drf_spectacular.extensions import OpenApiAuthenticationExtension


class JWTCloisonneScheme(SimpleJWTScheme):
    target_class = 'apps.portail.authentification.JWTCloisonne'


class CleApiScheme(OpenApiAuthenticationExtension):
    target_class = 'apps.portail.authentification.CleApi'
    name = 'cleApi'

    def get_security_definition(self, auto_schema):
        return {'type': 'apiKey', 'in': 'header', 'name': 'X-Cle-Api'}
