"""Journal d'audit de la plateforme (M20-05). L'intergiciel inscrit chaque requête d'écriture d'un compte connecté : qui,
quand, adresse IP, navigateur, chemin et réponse. Les vues de ce module y ajoutent les valeurs avant et après."""
import logging

from .models import Journal

ECRITURES = {'POST', 'PUT', 'PATCH', 'DELETE'}
journal_log = logging.getLogger(__name__)


def noter(request, objet, avant=None, apres=None):
    """Valeurs avant et après de l'objet écrit par la requête, reprises par l'intergiciel à la fin de la requête."""
    getattr(request, '_request', request).journal = {'objet': f"{objet._meta.verbose_name} {objet.pk}", 'avant': avant, 'apres': apres}


class JournalMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        # DRF recopie le compte authentifié par jeton sur la requête Django : il est connu ici, après la vue
        compte = getattr(request, 'user', None)
        if request.method in ECRITURES and compte is not None and compte.is_authenticated:
            # L'écriture métier est déjà faite : une panne du journal est consignée, la réponse reste celle de la vue
            try:
                # shortcut: REMOTE_ADDR seul ; derrière un proxy inverse, il faut y recopier l'adresse réelle du client
                Journal.objects.create(compte=compte, compte_nom=compte.get_username(), methode=request.method,
                                       chemin=request.path[:255], statut=response.status_code,
                                       ip=request.META.get('REMOTE_ADDR', '')[:45],
                                       navigateur=request.META.get('HTTP_USER_AGENT', '')[:255],
                                       **getattr(request, 'journal', {}))
            except Exception:
                journal_log.exception("Journal d'audit non écrit : %s %s", request.method, request.path)
        return response


class Journalise:
    """Vues génériques : inscrit l'objet créé, modifié ou supprimé, avec ses valeurs avant et après."""

    def champs_auteur(self):
        return {}

    def perform_create(self, serializer):
        serializer.save(**self.champs_auteur())
        noter(self.request, serializer.instance, apres=serializer.data)

    def perform_update(self, serializer):
        avant = self.get_serializer(serializer.instance).data
        serializer.save()
        noter(self.request, serializer.instance, avant, serializer.data)

    def perform_destroy(self, instance):
        noter(self.request, instance, avant=self.get_serializer(instance).data)
        instance.delete()
