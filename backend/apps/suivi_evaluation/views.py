from datetime import date

from django.shortcuts import get_object_or_404
from rest_framework import generics, status
from rest_framework.permissions import SAFE_METHODS, BasePermission
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.projets.models import Projet

from . import calculs
from .models import Echeance, Evaluation, LignePlan, PlanSE, RecommandationEvaluation, Retour
from .serializers import (
    EcheanceSerializer, EvaluationSerializer, LignePlanSerializer, PlanSESerializer, RecommandationSerializer,
    RetourSerializer,
)


class LectureEcritureSE(BasePermission):
    """Lecture : Direction, MERL, Responsable ou Finances. Écriture : Direction, MERL ou Responsable."""
    def has_permission(self, request, view):
        if not request.user.is_authenticated:
            return False
        if request.method in SAFE_METHODS:
            return request.user.role in ['direction', 'merl', 'responsable', 'finances']
        return request.user.role in ['direction', 'merl', 'responsable']


PERMISSIONS = [LectureEcritureSE]


def projets_suivis():
    """Projets avec tout ce que calculs.tableau_de_bord parcourt, préchargé."""
    return Projet.objects.select_related('plan_se').prefetch_related(
        'plan_se__lignes', 'echeances_se', 'evaluations__recommandations', 'retours').order_by('code')


def _erreur(message, code=status.HTTP_400_BAD_REQUEST):
    return Response({'detail': message}, status=code)


def _echeance(e, jour):
    return {**EcheanceSerializer(e).data, 'etat': calculs.etat_echeance(e, jour)}


class TableauDeBordView(APIView):
    """GET /api/suivi-evaluation/tableau-de-bord/ : une ligne par projet"""
    permission_classes = PERMISSIONS

    def get(self, request):
        return Response(calculs.tableau_de_bord(projets_suivis(), date.today()))


class ProjetSEView(APIView):
    """GET /api/suivi-evaluation/projets/<id>/ : plan de S&E, contrôles, calendrier et évaluations du projet"""
    permission_classes = PERMISSIONS

    def get(self, request, pk):
        projet = get_object_or_404(Projet, pk=pk)
        aujourd_hui = date.today()
        plan = PlanSE.objects.filter(projet=projet).first()
        return Response({
            'projet': {'id': projet.id, 'code': projet.code, 'intitule': projet.intitule, 'budget': projet.budget,
                       'date_debut': projet.date_debut, 'date_fin': projet.date_fin},
            'plan': PlanSESerializer(plan).data if plan else None,
            'budget_propose': calculs.budget_par_defaut(projet.budget),
            'lignes': LignePlanSerializer(plan.lignes.select_related('responsable'), many=True).data if plan else [],
            'controles': calculs.controles_plan(plan) if plan else [],
            'echeances': [_echeance(e, aujourd_hui) for e in projet.echeances_se.all()],
            'evaluations': EvaluationSerializer(projet.evaluations.all(), many=True).data,
        })


# ─── Plan de S&E ──────────────────────────────────────────────────────────────

class PlanCreateView(generics.CreateAPIView):
    """POST /api/suivi-evaluation/plans/  {projet, budget?} — budget proposé : 5 % du budget du projet"""
    serializer_class, permission_classes = PlanSESerializer, PERMISSIONS


class PlanDetailView(generics.RetrieveUpdateAPIView):
    serializer_class, permission_classes = PlanSESerializer, PERMISSIONS
    queryset = PlanSE.objects.all()


class PlanTransitionView(APIView):
    """POST /api/suivi-evaluation/plans/<id>/<soumettre|valider-se|valider-de|renvoyer>/"""
    permission_classes = PERMISSIONS

    def post(self, request, pk, action):
        plan = get_object_or_404(PlanSE, pk=pk)
        if action not in calculs.TRANSITIONS:
            return _erreur("Étape inconnue.", status.HTTP_404_NOT_FOUND)
        try:
            calculs.appliquer_transition(plan, action, request.user.role, date.today())
        except PermissionError as erreur:
            return _erreur(str(erreur), status.HTTP_403_FORBIDDEN)
        except ValueError as erreur:
            return _erreur(str(erreur))
        return Response(PlanSESerializer(plan).data)


class GenererLignesView(APIView):
    """POST /api/suivi-evaluation/plans/<id>/generer-lignes/"""
    permission_classes = PERMISSIONS

    def post(self, request, pk):
        plan = get_object_or_404(PlanSE.objects.select_related('projet'), pk=pk)
        if plan.statut != PlanSE.Statut.BROUILLON:
            return _erreur("Plan soumis ou validé : renvoyez-le en brouillon pour le modifier.")
        return Response({'creees': calculs.generer_lignes(plan)})


class LigneCreateView(generics.CreateAPIView):
    """POST /api/suivi-evaluation/lignes/"""
    serializer_class, permission_classes = LignePlanSerializer, PERMISSIONS


class LigneDetailView(generics.RetrieveUpdateDestroyAPIView):
    serializer_class, permission_classes = LignePlanSerializer, PERMISSIONS
    queryset = LignePlan.objects.select_related('plan')

    def destroy(self, request, *args, **kwargs):
        if self.get_object().plan.statut != PlanSE.Statut.BROUILLON:
            return _erreur("Plan soumis ou validé : renvoyez-le en brouillon pour le modifier.")
        return super().destroy(request, *args, **kwargs)


# ─── Calendrier ───────────────────────────────────────────────────────────────

class EcheanceListView(APIView):
    """GET /api/suivi-evaluation/echeances/ : toutes les échéances, avec leur état"""
    permission_classes = PERMISSIONS

    def get(self, request):
        aujourd_hui = date.today()
        return Response([_echeance(e, aujourd_hui) for e in Echeance.objects.select_related('projet')])


class GenererCalendrierView(APIView):
    """POST /api/suivi-evaluation/echeances/generer/  {projet}"""
    permission_classes = PERMISSIONS

    def post(self, request):
        projet = get_object_or_404(Projet, pk=request.data.get('projet'))
        return Response({'creees': calculs.generer_calendrier(projet)})


class EcheanceDetailView(generics.RetrieveUpdateDestroyAPIView):
    serializer_class, permission_classes = EcheanceSerializer, PERMISSIONS
    queryset = Echeance.objects.select_related('projet')


# ─── Évaluations et réponse de la Direction ───────────────────────────────────

class EvaluationListCreateView(generics.ListCreateAPIView):
    """GET/POST /api/suivi-evaluation/evaluations/"""
    serializer_class, permission_classes = EvaluationSerializer, PERMISSIONS
    queryset = Evaluation.objects.select_related('projet')


class EvaluationDetailView(generics.RetrieveUpdateDestroyAPIView):
    """GET /api/suivi-evaluation/evaluations/<id>/ (avec les recommandations)  ·  PATCH  ·  DELETE"""
    serializer_class, permission_classes = EvaluationSerializer, PERMISSIONS
    queryset = Evaluation.objects.select_related('projet')

    def retrieve(self, request, *args, **kwargs):
        evaluation = self.get_object()
        recommandations = list(evaluation.recommandations.select_related('responsable'))
        aujourd_hui = date.today()
        return Response({
            **EvaluationSerializer(evaluation).data,
            'taux': calculs.taux_mise_en_oeuvre(recommandations),
            'recommandations': [{**RecommandationSerializer(r).data,
                                 'en_retard': calculs.recommandation_en_retard(r, aujourd_hui)}
                                for r in recommandations],
        })


class RecommandationCreateView(generics.CreateAPIView):
    """POST /api/suivi-evaluation/recommandations/"""
    serializer_class, permission_classes = RecommandationSerializer, PERMISSIONS


class RecommandationDetailView(generics.RetrieveUpdateDestroyAPIView):
    serializer_class, permission_classes = RecommandationSerializer, PERMISSIONS
    queryset = RecommandationEvaluation.objects.all()


# ─── Retours et plaintes ──────────────────────────────────────────────────────

class RetourListCreateView(generics.ListCreateAPIView):
    """GET /api/suivi-evaluation/retours/ (avec retard et délai de réponse)  ·  POST"""
    serializer_class, permission_classes = RetourSerializer, PERMISSIONS
    queryset = Retour.objects.select_related('projet', 'beneficiaire')

    def list(self, request, *args, **kwargs):
        aujourd_hui = date.today()
        return Response([{**RetourSerializer(r).data, 'en_retard': calculs.retour_en_retard(r, aujourd_hui),
                          'delai': calculs.delai_reponse(r)} for r in self.get_queryset()])


class RetourDetailView(generics.RetrieveUpdateDestroyAPIView):
    serializer_class, permission_classes = RetourSerializer, PERMISSIONS
    queryset = Retour.objects.select_related('projet', 'beneficiaire')
