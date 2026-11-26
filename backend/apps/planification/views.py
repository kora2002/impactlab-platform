from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from rest_framework import generics, status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.users.permissions import LecturePilotageEcriturePlanification

from . import calculs, exports
from .models import (
    PTBA, Action, AxeStrategique, BudgetAnnuel, CibleAnnuelle, Indicateur, LignePTBA, ObjectifStrategique,
    PlanStrategique,
)
from .serializers import (
    ActionSerializer, AxeSerializer, IndicateurSerializer, LignePTBASerializer, ObjectifSerializer,
    PlanSerializer, PTBASerializer,
)

PERMISSIONS = [LecturePilotageEcriturePlanification]
EXCEL = 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'


def plan_complet(pk):
    return get_object_or_404(PlanStrategique.objects.prefetch_related(
        'objectifs__axes__actions__budgets', 'objectifs__axes__actions__indicateurs__cibles',
        'objectifs__axes__actions__indicateurs__realisations__activite'), pk=pk)


def ptba_complet(pk):
    return get_object_or_404(PTBA.objects.select_related('plan').prefetch_related(
        'lignes__action__axe__objectif', 'lignes__action__budgets', 'lignes__action__indicateurs__cibles'), pk=pk)


def _classeur(classeur, nom_fichier):
    reponse = HttpResponse(content_type=EXCEL)
    reponse['Content-Disposition'] = f'attachment; filename="{nom_fichier}"'
    classeur.save(reponse)
    return reponse


def _erreur(message):
    return Response({'detail': message}, status=status.HTTP_400_BAD_REQUEST)


# ─── Plan, objectifs, axes, actions, indicateurs ──────────────────────────────

class PlanListCreateView(generics.ListCreateAPIView):
    """GET/POST /api/planification/plans/"""
    serializer_class, permission_classes = PlanSerializer, PERMISSIONS
    queryset = PlanStrategique.objects.all()


class PlanDetailView(generics.RetrieveUpdateDestroyAPIView):
    """GET/PATCH/DELETE /api/planification/plans/<id>/"""
    serializer_class, permission_classes = PlanSerializer, PERMISSIONS
    queryset = PlanStrategique.objects.all()


class ObjectifCreateView(generics.CreateAPIView):
    """POST /api/planification/objectifs/"""
    serializer_class, permission_classes = ObjectifSerializer, PERMISSIONS


class ObjectifDetailView(generics.RetrieveUpdateDestroyAPIView):
    serializer_class, permission_classes = ObjectifSerializer, PERMISSIONS
    queryset = ObjectifStrategique.objects.all()


class AxeCreateView(generics.CreateAPIView):
    """POST /api/planification/axes/"""
    serializer_class, permission_classes = AxeSerializer, PERMISSIONS


class AxeDetailView(generics.RetrieveUpdateDestroyAPIView):
    serializer_class, permission_classes = AxeSerializer, PERMISSIONS
    queryset = AxeStrategique.objects.all()


class ActionCreateView(generics.CreateAPIView):
    """POST /api/planification/actions/"""
    serializer_class, permission_classes = ActionSerializer, PERMISSIONS


class ActionDetailView(generics.RetrieveUpdateDestroyAPIView):
    serializer_class, permission_classes = ActionSerializer, PERMISSIONS
    queryset = Action.objects.all()


class IndicateurCreateView(generics.CreateAPIView):
    """POST /api/planification/indicateurs/"""
    serializer_class, permission_classes = IndicateurSerializer, PERMISSIONS


class IndicateurDetailView(generics.RetrieveUpdateDestroyAPIView):
    serializer_class, permission_classes = IndicateurSerializer, PERMISSIONS
    queryset = Indicateur.objects.all()


# ─── MAB ──────────────────────────────────────────────────────────────────────

class MabView(APIView):
    """GET /api/planification/plans/<id>/mab/"""
    permission_classes = PERMISSIONS

    def get(self, request, pk):
        plan = plan_complet(pk)
        return Response({'plan': PlanSerializer(plan).data, **calculs.mab(plan)})


class MabExportView(APIView):
    """GET /api/planification/plans/<id>/mab/export/"""
    permission_classes = PERMISSIONS

    def get(self, request, pk):
        plan = plan_complet(pk)
        return _classeur(exports.exporter_mab(plan), f'MAB_{plan.code}.xlsx')


def _entier_positif(valeur):
    try:
        entier = int(valeur)
    except (TypeError, ValueError):
        return None
    return entier if entier >= 0 else None


class BudgetView(APIView):
    """POST /api/planification/budgets/  {action, annee, budget?, financement_exterieur?, fonds_propres?}

    Crée ou met à jour le budget d'une action pour une année : seules les mesures envoyées changent.
    """
    permission_classes = PERMISSIONS

    def post(self, request):
        action = get_object_or_404(Action.objects.select_related('axe__objectif__plan'), pk=request.data.get('action'))
        annee = _entier_positif(request.data.get('annee'))
        if annee not in action.axe.objectif.plan.annees:
            return _erreur("Année hors de la période du plan.")
        valeurs = {}
        for mesure in calculs.MESURES:
            if mesure in request.data:
                valeurs[mesure] = _entier_positif(request.data[mesure] or 0)
                if valeurs[mesure] is None:
                    return _erreur("Montant entier positif attendu, en FCFA.")
        BudgetAnnuel.objects.update_or_create(action=action, annee=annee, defaults=valeurs)
        return Response({'action': action.id, 'annee': annee, **valeurs})


class CibleView(APIView):
    """POST /api/planification/cibles/  {indicateur, annee, valeur}  — valeur vide : la cible est supprimée"""
    permission_classes = PERMISSIONS

    def post(self, request):
        indicateur = get_object_or_404(
            Indicateur.objects.select_related('action__axe__objectif__plan'), pk=request.data.get('indicateur'))
        annee = _entier_positif(request.data.get('annee'))
        if annee not in indicateur.action.axe.objectif.plan.annees:
            return _erreur("Année hors de la période du plan.")
        valeur = request.data.get('valeur')
        if valeur in (None, ''):
            CibleAnnuelle.objects.filter(indicateur=indicateur, annee=annee).delete()
            return Response({'indicateur': indicateur.id, 'annee': annee, 'valeur': None})
        try:
            valeur = float(valeur)
        except (TypeError, ValueError):
            return _erreur("Valeur numérique attendue.")
        CibleAnnuelle.objects.update_or_create(indicateur=indicateur, annee=annee, defaults={'valeur': valeur})
        return Response({'indicateur': indicateur.id, 'annee': annee, 'valeur': valeur})


# ─── PTBA ─────────────────────────────────────────────────────────────────────

class PtbaListCreateView(APIView):
    """GET /api/planification/ptbas/?plan=  ·  POST {plan, annee} : génère le projet de PTBA depuis le plan"""
    permission_classes = PERMISSIONS

    def get(self, request):
        ptbas = PTBA.objects.all()
        if request.query_params.get('plan'):
            ptbas = ptbas.filter(plan=request.query_params['plan'])
        return Response(PTBASerializer(ptbas, many=True).data)

    def post(self, request):
        plan = get_object_or_404(PlanStrategique, pk=request.data.get('plan'))
        annee = _entier_positif(request.data.get('annee'))
        if annee not in plan.annees:
            return _erreur("Année hors de la période du plan.")
        if PTBA.objects.filter(plan=plan, annee=annee).exists():
            return _erreur(f"Le PTBA {annee} existe déjà.")
        ptba = calculs.generer_ptba(plan, annee)
        return Response(PTBASerializer(ptba).data, status=status.HTTP_201_CREATED)


class PtbaDetailView(APIView):
    """GET /api/planification/ptbas/<id>/ (matrice calculée)  ·  PATCH statut, plafond  ·  DELETE"""
    permission_classes = PERMISSIONS

    def get(self, request, pk):
        return Response(calculs.ptba(ptba_complet(pk)))

    def patch(self, request, pk):
        serializer = PTBASerializer(get_object_or_404(PTBA, pk=pk), data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)

    def delete(self, request, pk):
        get_object_or_404(PTBA, pk=pk).delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class LignePtbaView(generics.UpdateAPIView):
    """PATCH /api/planification/lignes-ptba/<id>/  (natures, financement extérieur, mois)"""
    serializer_class, permission_classes = LignePTBASerializer, PERMISSIONS
    queryset = LignePTBA.objects.all()


class PtbaExportView(APIView):
    """GET /api/planification/ptbas/<id>/export/"""
    permission_classes = PERMISSIONS

    def get(self, request, pk):
        ptba = ptba_complet(pk)
        return _classeur(exports.exporter_ptba(ptba), f'PTBA_{ptba.annee}_{ptba.plan.code}.xlsx')
