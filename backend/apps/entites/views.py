from django.db import transaction
from django.db.models import ProtectedError
from django.shortcuts import get_object_or_404
from rest_framework import generics, status
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.users.models import Utilisateur
from apps.users.permissions import EstDirection, LecturePilotageEcriturePlanification, LectureSeulementSaufDirection

from . import regles
from .models import Affectation
from .serializers import EntiteSerializer, ProjetEntiteSerializer

# Lecture : les rôles du portefeuille de projets (/api/projets/), dans leur périmètre ; écriture : la Direction
DROITS = [LecturePilotageEcriturePlanification, LectureSeulementSaufDirection]


def _erreur(message, code=status.HTTP_400_BAD_REQUEST):
    return Response({'detail': message}, status=code)


def fiche(entite, request):
    """L'entité, ses seuils en FCFA, son équipe, ses sous-entités et ses projets."""
    projets = entite.projets.select_related('entite')
    return {**EntiteSerializer(entite, context={'request': request}).data,
            'seuil_caisse_fcfa': regles.en_fcfa(entite.seuil_caisse, entite),
            'seuil_validation_fcfa': regles.en_fcfa(entite.seuil_validation, entite),
            'equipe': [{'compte': a.compte_id, 'nom': regles.nom(a.compte), 'role': a.compte.get_role_display(), 'date': a.date}
                       for a in entite.affectations.select_related('compte')],
            'enfants': [{'id': e.id, 'nom': e.nom, 'type_libelle': e.get_type_display()} for e in entite.enfants.all()],
            'projets': ProjetEntiteSerializer(projets, many=True).data,
            'budget_fcfa': sum(p.budget for p in projets)}


class EntiteListCreateView(generics.ListCreateAPIView):
    """GET /api/entites/ (arborescence à plat, avec le parent)  ·  POST : installation d'une entité (M22-01, M22-02)"""
    serializer_class, permission_classes = EntiteSerializer, DROITS

    def get_queryset(self):
        return regles.entites_visibles(self.request.user)

    @transaction.atomic
    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        entite = serializer.save()
        if entite.responsable:
            regles.nommer(entite, request.user)
        return Response(fiche(entite, request), status=status.HTTP_201_CREATED)


class EntiteDetailView(generics.RetrieveUpdateDestroyAPIView):
    """GET (fiche) / PATCH (une nomination affecte le responsable à l'entité) / DELETE /api/entites/<id>/"""
    serializer_class, permission_classes = EntiteSerializer, DROITS

    def get_queryset(self):
        return regles.entites_visibles(self.request.user)

    def retrieve(self, request, *args, **kwargs):
        return Response(fiche(self.get_object(), request))

    @transaction.atomic
    def update(self, request, *args, **kwargs):
        entite = self.get_object()
        ancien = entite.responsable_id
        serializer = self.get_serializer(entite, data=request.data, partial=kwargs.get('partial', False))
        serializer.is_valid(raise_exception=True)
        entite = serializer.save()
        if entite.responsable_id and entite.responsable_id != ancien:
            regles.nommer(entite, request.user)
        return Response(fiche(entite, request))

    def destroy(self, request, *args, **kwargs):
        try:
            return super().destroy(request, *args, **kwargs)
        except ProtectedError:
            return _erreur("Cette entité a encore une équipe, des sous-entités ou des projets : retirez ou affectez ailleurs "
                           "les membres de son équipe, rattachez ailleurs ses sous-entités et ses projets, puis supprimez-la.")


class EquipeView(APIView):
    """POST /api/entites/<id>/affecter|retirer/  {compte} — un compte n'appartient qu'à une entité"""
    permission_classes = [EstDirection]

    @transaction.atomic
    def post(self, request, pk, action):
        entite = get_object_or_404(regles.entites_visibles(request.user), pk=pk)
        if not str(request.data.get('compte')).isdecimal():
            return _erreur("Compte attendu : son identifiant numérique.")
        compte = get_object_or_404(Utilisateur, pk=request.data.get('compte'))
        if action == 'affecter':
            ailleurs = regles.responsable_ailleurs(compte, entite.pk)
            if ailleurs:
                return _erreur(f"{regles.nom(compte)} est responsable de {ailleurs.nom} : nommez-y d'abord quelqu'un d'autre.")
            regles.affecter(compte, entite)
        elif action == 'retirer':
            if entite.responsable_id == compte.pk:
                return _erreur("Le responsable reste dans l'équipe : nommez d'abord un autre responsable.")
            if not Affectation.objects.filter(compte=compte, entite=entite).delete()[0]:
                return _erreur(f"{regles.nom(compte)} n'est pas dans l'équipe de {entite.nom}.")
        else:
            return _erreur("Action inconnue.", status.HTTP_404_NOT_FOUND)
        return Response(fiche(entite, request))


class ComptesView(APIView):
    """GET /api/entites/comptes/ — comptes actifs et leur entité, pour les nominations et les équipes"""
    permission_classes = [EstDirection]

    def get(self, request):
        entites = dict(Affectation.objects.values_list('compte', 'entite__nom'))
        comptes = Utilisateur.objects.filter(is_active=True).order_by('last_name', 'first_name', 'username')
        return Response([{'id': c.id, 'nom': regles.nom(c), 'role': c.get_role_display(), 'entite': entites.get(c.id)}
                         for c in comptes])


class ProjetsView(generics.ListAPIView):
    """GET /api/entites/projets/?entite=<id>|aucune — projets du périmètre du compte (M22-04)"""
    serializer_class, permission_classes = ProjetEntiteSerializer, DROITS

    def get_queryset(self):
        projets, entite = regles.projets_visibles(self.request.user).select_related('entite'), self.request.query_params.get('entite')
        if entite == 'aucune':
            return projets.filter(entite__isnull=True)
        if entite and not entite.isdigit():
            raise ValidationError({'entite': "Identifiant d'entité ou « aucune » attendu."})
        return projets.filter(entite=entite) if entite else projets


class ComparatifView(APIView):
    """GET /api/entites/comparatif/ — tableau comparatif des entités et total consolidé en FCFA (M22-05)"""
    permission_classes = DROITS

    def get(self, request):
        return Response(regles.comparatif(request.user))
