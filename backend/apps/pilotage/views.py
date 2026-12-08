from django.http import HttpResponse
from rest_framework import status
from rest_framework.permissions import AllowAny, BasePermission
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from apps.entites.regles import entites_visibles, projets_visibles, sous_entites
from apps.financements.models import Bailleur

from . import regles

EXCEL = 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'


class Pilotage(BasePermission):
    """Tout rôle destinataire d'au moins un tableau (le terrain n'en a aucun)."""
    message = "Aucun tableau de bord n'est ouvert à votre profil."

    def has_permission(self, request, view):
        return request.user.is_authenticated and request.user.role in regles.ROLES


def _erreur(message, code=status.HTTP_400_BAD_REQUEST):
    return Response({'detail': str(message)}, status=code)


class OptionsView(APIView):
    """GET /api/pilotage/options/ : entités, projets et bailleurs des filtres, rapports ouverts au rôle. L'entité de chaque
    projet et les entités rattachées à chaque entité laissent l'écran restreindre la liste des projets à l'entité choisie."""
    permission_classes = [Pilotage]

    def get(self, request):
        return Response({
            'entites': [{'id': e.id, 'nom': e.nom, 'sous_entites': sorted(sous_entites(e))} for e in entites_visibles(request.user)],
            'projets': [{'id': p.id, 'code': p.code, 'intitule': p.intitule, 'entite': p.entite_id}
                        for p in projets_visibles(request.user)],
            'bailleurs': list(Bailleur.objects.order_by('nom').values('id', 'nom')),
            'rapports': regles.rapports_visibles(request.user),
        })


class TableauxView(APIView):
    """GET /api/pilotage/tableaux/?du=&au=&entite=&projet=&bailleur= : les tableaux du rôle, en JSON (page Pilotage et
    connecteur en lecture pour un outil décisionnel, M23-05)"""
    permission_classes = [Pilotage]

    def get(self, request):
        try:
            F = regles.lire_filtres(request.user, request.query_params)
        except ValueError as erreur:
            return _erreur(erreur)
        return Response({'du': F.du, 'au': F.au, 'tableaux': [regles.calculer(t[0], F) for t in regles.visibles(request.user)]})


class ExportView(APIView):
    """GET /api/pilotage/tableaux/<code>/<excel|csv>/?filtres : un tableau dans un fichier"""
    permission_classes = [Pilotage]

    def get(self, request, code, fichier):
        if code not in regles.PAR_CODE or fichier not in ('excel', 'csv'):
            return _erreur("Tableau ou format inconnu.", status.HTTP_404_NOT_FOUND)
        if code not in {t[0] for t in regles.visibles(request.user)}:
            return _erreur("Ce tableau n'est pas ouvert à votre profil.", status.HTTP_403_FORBIDDEN)
        try:
            F = regles.lire_filtres(request.user, request.query_params)
        except ValueError as erreur:
            return _erreur(erreur)
        t = regles.calculer(code, F)
        if fichier == 'csv':
            reponse = HttpResponse(regles.csv_(t, F), content_type='text/csv; charset=utf-8')
        else:
            reponse = HttpResponse(content_type=EXCEL)
            regles.excel(t, F).save(reponse)
        reponse['Content-Disposition'] = f'attachment; filename="Pilotage_{code}_{F.du}_{F.au}.{"csv" if fichier == "csv" else "xlsx"}"'
        return reponse


class RapportView(APIView):
    """GET /api/pilotage/rapports/<code>/?annee=&mois=|trimestre=&projet= : rapport standard à imprimer (M23-02)"""
    permission_classes = [Pilotage]

    def get(self, request, code):
        if code not in regles.RAPPORTS:
            return _erreur("Rapport inconnu.", status.HTTP_404_NOT_FOUND)
        if request.user.role not in regles.roles_rapport(code):
            return _erreur("Ce rapport n'est pas ouvert à votre profil.", status.HTTP_403_FORBIDDEN)
        try:
            return Response(regles.rapport(code, request.user, request.query_params))
        except ValueError as erreur:
            return _erreur(erreur)


class ImpactPublicView(APIView):
    """GET /api/pilotage/impact/ : chiffres validés de la page publique « Notre impact » (M23-04), sans connexion"""
    authentication_classes = []  # un jeton périmé ne doit pas fermer la page au public
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = 'impact_public'

    def get(self, request):
        return Response(regles.impact_public())
