from datetime import date

from django.shortcuts import get_object_or_404
from django.utils.dateparse import parse_date
from rest_framework import generics, status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.entites.regles import perimetre
from apps.planification.models import Action
from apps.users.permissions import (
    EstFinancesOuDirection, LecturePilotageEcriturePlanification, LectureSeulementSaufDirection,
)

from . import calculs
from .models import Activite, Intervenant, Projet, Tache, Tranche
from .serializers import (
    ActiviteSerializer, IntervenantSerializer, ProjetSerializer, TacheSerializer, TrancheSerializer,
)

PERMISSIONS = [LecturePilotageEcriturePlanification]


def visibles(objets, compte, chemin='entite'):
    """Cloisonnement par entité (M22-04) : un compte d'une représentation ne voit que les projets de son périmètre, et
    leurs activités, tâches et tranches. `chemin` mène de l'objet à l'entité de son projet."""
    ids = perimetre(compte)
    return objets if ids is None else objets.filter(**{f'{chemin}__in': ids})


def projets_complets():
    """Projets avec tout ce que calculs.py parcourt, préchargé."""
    return Projet.objects.select_related('programme', 'chef_projet').prefetch_related(
        'actions__indicateurs__cibles', 'activites__responsable', 'activites__taches__responsable',
        'activites__realisations', 'financements__bailleur', 'financements__tranches')


# ─── Projets ──────────────────────────────────────────────────────────────────

class ProjetListCreateView(generics.ListCreateAPIView):
    """GET /api/projets/ (portefeuille : avancement, retards, financement)  ·  POST"""
    serializer_class, permission_classes = ProjetSerializer, PERMISSIONS
    queryset = Projet.objects.all()

    def list(self, request, *args, **kwargs):
        aujourd_hui = date.today()
        portefeuille = []
        for projet in visibles(projets_complets(), request.user):
            execution = calculs.execution(projet, aujourd_hui)
            finances = calculs.finances(projet, aujourd_hui)
            portefeuille.append({
                **ProjetSerializer(projet).data,
                'avancement': execution['avancement'], 'retards': execution['retards'],
                'nb_activites': len(execution['activites']),
                'acquis': finances['acquis'], 'recu': finances['recu'],
            })
        page = self.paginate_queryset(portefeuille)
        if page is not None:
            return self.get_paginated_response(page)
        return Response(portefeuille)


class ProjetDetailView(generics.RetrieveUpdateDestroyAPIView):
    """GET /api/projets/<id>/ (fiche calculée)  ·  PATCH  ·  DELETE"""
    serializer_class, permission_classes = ProjetSerializer, PERMISSIONS

    def get_queryset(self):
        return visibles(Projet.objects.all(), self.request.user)

    def retrieve(self, request, *args, **kwargs):
        projet = get_object_or_404(visibles(projets_complets(), request.user), pk=kwargs['pk'])
        return Response({**ProjetSerializer(projet).data, **calculs.fiche(projet)})


class ActionsDuPlanView(APIView):
    """GET /api/projets/actions-du-plan/ : les actions auxquelles rattacher un projet (M09-01)"""
    permission_classes = PERMISSIONS

    def get(self, request):
        actions = Action.objects.select_related('axe__objectif__plan').order_by(
            'axe__objectif__plan', 'axe__numero', 'ordre', 'id')
        return Response([{'id': action.id, 'libelle': action.libelle, 'axe': str(action.axe),
                          'plan': action.axe.objectif.plan.code} for action in actions])


class IntervenantListCreateView(generics.ListCreateAPIView):
    """GET/POST /api/projets/intervenants/ — ajout réservé à la direction"""
    serializer_class, permission_classes = IntervenantSerializer, [LectureSeulementSaufDirection]
    queryset = Intervenant.objects.all()


class IntervenantDetailView(generics.RetrieveUpdateDestroyAPIView):
    serializer_class, permission_classes = IntervenantSerializer, [LectureSeulementSaufDirection]
    queryset = Intervenant.objects.all()


# ─── Activités et tâches ──────────────────────────────────────────────────────

class ActiviteCreateView(generics.CreateAPIView):
    """POST /api/projets/activites/ (le projet visé doit être dans le périmètre du compte : serializers.DuPerimetre)"""
    serializer_class, permission_classes = ActiviteSerializer, PERMISSIONS


class ActiviteDetailView(generics.RetrieveUpdateDestroyAPIView):
    serializer_class, permission_classes = ActiviteSerializer, PERMISSIONS

    def get_queryset(self):
        return visibles(Activite.objects.all(), self.request.user, 'projet__entite')


class ClotureView(APIView):
    """POST /api/projets/activites/<id>/cloturer/  {date_cloture?, realisations: {indicateur: valeur}}"""
    permission_classes = PERMISSIONS

    def post(self, request, pk):
        activite = get_object_or_404(visibles(Activite.objects.all(), request.user, 'projet__entite'), pk=pk)
        try:
            brut = request.data.get('date_cloture')
            jour = parse_date(str(brut)) if brut else date.today()
            if jour is None:
                raise ValueError("Date de clôture attendue au format AAAA-MM-JJ.")
            calculs.cloturer(activite, jour, request.data.get('realisations') or {})
        except ValueError as erreur:
            return Response({'detail': str(erreur)}, status=status.HTTP_400_BAD_REQUEST)
        return Response({'id': activite.id, 'statut': activite.statut, 'date_cloture': activite.date_cloture})


class TacheCreateView(generics.CreateAPIView):
    """POST /api/projets/taches/"""
    serializer_class, permission_classes = TacheSerializer, PERMISSIONS


class TacheDetailView(generics.RetrieveUpdateDestroyAPIView):
    serializer_class, permission_classes = TacheSerializer, PERMISSIONS

    def get_queryset(self):
        return visibles(Tache.objects.all(), self.request.user, 'activite__projet__entite')


# ─── Tranches (les conventions passent par /api/financements/) ────────────────

class TrancheCreateView(generics.CreateAPIView):
    """POST /api/projets/tranches/"""
    serializer_class, permission_classes = TrancheSerializer, [EstFinancesOuDirection]


class TrancheDetailView(generics.RetrieveUpdateDestroyAPIView):
    serializer_class, permission_classes = TrancheSerializer, [EstFinancesOuDirection]

    def get_queryset(self):
        return visibles(Tranche.objects.all(), self.request.user, 'financement__projet__entite')
