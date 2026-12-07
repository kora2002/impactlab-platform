from datetime import date

from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from django.utils.dateparse import parse_date
from rest_framework import generics, status
from rest_framework.permissions import SAFE_METHODS, BasePermission
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.gouvernance.models import Resolution
from apps.users.permissions import EstDirection, LecturePilotageEcriturePlanification

from . import calculs
from .exports import exporter_rapport
from .models import (
    ActionTraitement, Categorie, Evaluation, Incident, Politique, Recommandation, Risque, SeuilAppetence,
)
from .serializers import (
    ActionSerializer, CategorieSerializer, EvaluationSerializer, IncidentSerializer, PolitiqueSerializer,
    RecommandationSerializer, RisqueSerializer,
)

PERMISSIONS = [LecturePilotageEcriturePlanification]
EXCEL = 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
FILTRES = ('programme', 'projet', 'categorie', 'niveau', 'statut')


class LecturePilotageEcritureDirection(BasePermission):
    """Lecture : Direction, MERL, Responsable ou Finances. Écriture : Direction (la politique est approuvée par le CA)."""
    def has_permission(self, request, view):
        if not request.user.is_authenticated:
            return False
        if request.method in SAFE_METHODS:
            return request.user.role in ['direction', 'merl', 'responsable', 'finances']
        return request.user.role == 'direction'


DIRECTION = [LecturePilotageEcritureDirection]


def risques_complets():
    """Risques avec tout ce que calculs.py parcourt, préchargé."""
    return Risque.objects.select_related(
        'categorie', 'proprietaire', 'projet', 'programme', 'bailleur').prefetch_related('evaluations')


def seuils_en_vigueur():
    """{id de catégorie: score maximal toléré} de la politique la plus récemment approuvée."""
    politique = Politique.objects.prefetch_related('seuils').first()
    return {seuil.categorie_id: seuil.score_max for seuil in politique.seuils.all()} if politique else {}


def _erreur(message):
    return Response({'detail': message}, status=status.HTTP_400_BAD_REQUEST)


def _filtrer(risques, params):
    return risques.filter(**{champ: params[champ] for champ in FILTRES if params.get(champ)})


# ─── Référentiel : catégories et politique (Direction) ────────────────────────

class CategorieListCreateView(generics.ListCreateAPIView):
    """GET/POST /api/risques/categories/"""
    serializer_class, permission_classes = CategorieSerializer, DIRECTION
    queryset = Categorie.objects.all()


class CategorieDetailView(generics.RetrieveUpdateDestroyAPIView):
    serializer_class, permission_classes = CategorieSerializer, DIRECTION
    queryset = Categorie.objects.all()


class PolitiqueListCreateView(generics.ListCreateAPIView):
    """GET/POST /api/risques/politiques/ — la première de la liste est en vigueur"""
    serializer_class, permission_classes = PolitiqueSerializer, DIRECTION
    queryset = Politique.objects.select_related('resolution').prefetch_related('seuils')


class PolitiqueDetailView(generics.RetrieveUpdateDestroyAPIView):
    serializer_class, permission_classes = PolitiqueSerializer, DIRECTION
    queryset = Politique.objects.select_related('resolution').prefetch_related('seuils')


class ResolutionsView(APIView):
    """GET /api/risques/resolutions/ : les résolutions auxquelles rattacher une politique (la gouvernance n'en liste pas)"""
    permission_classes = [EstDirection]

    def get(self, request):
        return Response([{'id': r.id, 'numero': r.numero, 'libelle': r.libelle}
                         for r in Resolution.objects.order_by('-numero')])


class SeuilView(APIView):
    """POST /api/risques/seuils/  {politique, categorie, score_max}  — score vide : le seuil est retiré"""
    permission_classes = DIRECTION

    def post(self, request):
        politique = get_object_or_404(Politique, pk=request.data.get('politique'))
        categorie = get_object_or_404(Categorie, pk=request.data.get('categorie'))
        brut = request.data.get('score_max')
        if brut in (None, ''):
            SeuilAppetence.objects.filter(politique=politique, categorie=categorie).delete()
            return Response({'politique': politique.id, 'categorie': categorie.id, 'score_max': None})
        try:
            score = int(brut)
        except (TypeError, ValueError):
            score = 0
        if not 1 <= score <= 25:
            return _erreur("Score entier de 1 à 25 attendu.")
        SeuilAppetence.objects.update_or_create(politique=politique, categorie=categorie, defaults={'score_max': score})
        return Response({'politique': politique.id, 'categorie': categorie.id, 'score_max': score})


# ─── Registre ─────────────────────────────────────────────────────────────────

class RisqueListCreateView(generics.ListCreateAPIView):
    """GET /api/risques/risques/?programme=&projet=&categorie=&niveau=&statut= (avec cotation courante)  ·  POST"""
    serializer_class, permission_classes = RisqueSerializer, PERMISSIONS
    queryset = Risque.objects.all()

    def list(self, request, *args, **kwargs):
        aujourd_hui, seuils = date.today(), seuils_en_vigueur()
        return Response([{**RisqueSerializer(risque).data, 'etat': calculs.etat(risque, aujourd_hui, seuils)}
                         for risque in _filtrer(risques_complets(), request.query_params)])


class RisqueDetailView(generics.RetrieveUpdateDestroyAPIView):
    """GET /api/risques/risques/<id>/ (fiche, historique des cotations, actions)  ·  PATCH  ·  DELETE"""
    serializer_class, permission_classes = RisqueSerializer, PERMISSIONS
    queryset = Risque.objects.all()

    def retrieve(self, request, *args, **kwargs):
        risque = get_object_or_404(risques_complets(), pk=kwargs['pk'])
        return Response({
            **RisqueSerializer(risque).data,
            'etat': calculs.etat(risque, date.today(), seuils_en_vigueur()),
            'evaluations': [{
                **EvaluationSerializer(e).data,
                'inherent': calculs.cotation(e.probabilite_inherente, e.impact_inherent),
                'residuel': calculs.cotation(e.probabilite_residuelle, e.impact_residuel),
            } for e in risque.evaluations.all()],
            'actions': ActionSerializer(risque.actions.select_related('responsable'), many=True).data,
            'enfants': [{'id': r.id, 'reference': r.reference, 'intitule': r.intitule} for r in risque.enfants.all()],
        })


class EvaluationCreateView(generics.CreateAPIView):
    """POST /api/risques/evaluations/"""
    serializer_class, permission_classes = EvaluationSerializer, PERMISSIONS


class EvaluationDetailView(generics.RetrieveUpdateDestroyAPIView):
    serializer_class, permission_classes = EvaluationSerializer, PERMISSIONS
    queryset = Evaluation.objects.all()


class ActionCreateView(generics.CreateAPIView):
    """POST /api/risques/actions/"""
    serializer_class, permission_classes = ActionSerializer, PERMISSIONS


class ActionDetailView(generics.RetrieveUpdateDestroyAPIView):
    serializer_class, permission_classes = ActionSerializer, PERMISSIONS
    queryset = ActionTraitement.objects.all()


class CarteView(APIView):
    """GET /api/risques/carte/?date=&comparer=&programme=&projet=&categorie="""
    permission_classes = PERMISSIONS

    def get(self, request):
        jour = parse_date(request.query_params.get('date') or date.today().isoformat())
        comparer = request.query_params.get('comparer')
        autre = parse_date(comparer) if comparer else None
        if not jour or (comparer and not autre):
            return _erreur("Date attendue au format AAAA-MM-JJ.")
        risques = list(_filtrer(risques_complets(), request.query_params))
        reponse = {**calculs.carte(risques, jour), 'comparaison': None}
        if autre:
            avant, apres = sorted([jour, autre])  # le mouvement se lit toujours du plus ancien au plus récent
            reponse.update(comparaison=calculs.comparaison(risques, avant, apres), comparaison_du=avant, comparaison_au=apres)
        return Response(reponse)


# ─── Incidents et recommandations d'audit ─────────────────────────────────────

class IncidentListCreateView(generics.ListCreateAPIView):
    """GET/POST /api/risques/incidents/"""
    serializer_class, permission_classes = IncidentSerializer, PERMISSIONS
    queryset = Incident.objects.select_related('projet', 'risque')


class IncidentDetailView(generics.RetrieveUpdateDestroyAPIView):
    serializer_class, permission_classes = IncidentSerializer, PERMISSIONS
    queryset = Incident.objects.select_related('projet', 'risque')


class RecommandationListCreateView(generics.ListCreateAPIView):
    """GET /api/risques/recommandations/ ({taux, recommandations} avec le retard de chacune)  ·  POST"""
    serializer_class, permission_classes = RecommandationSerializer, PERMISSIONS
    queryset = Recommandation.objects.select_related('responsable', 'risque')

    def list(self, request, *args, **kwargs):
        aujourd_hui, recommandations = date.today(), list(self.get_queryset())
        return Response({
            'taux': calculs.taux_mise_en_oeuvre([r.statut for r in recommandations]),
            'recommandations': [{**RecommandationSerializer(r).data, 'en_retard': calculs.en_retard(r, aujourd_hui)}
                                for r in recommandations],
        })


class RecommandationDetailView(generics.RetrieveUpdateDestroyAPIView):
    serializer_class, permission_classes = RecommandationSerializer, PERMISSIONS
    queryset = Recommandation.objects.select_related('responsable', 'risque')


# ─── Rapport trimestriel au CA ────────────────────────────────────────────────

def _rapport(params):
    """Rapport du trimestre demandé, ou None si l'année ou le trimestre est invalide."""
    try:
        annee, trimestre = int(params.get('annee')), int(params.get('trimestre'))
    except (TypeError, ValueError):
        return None
    if not (2000 <= annee <= 2100 and 1 <= trimestre <= 4):
        return None
    return calculs.rapport(
        annee, trimestre, list(risques_complets()), Incident.objects.all(),
        ActionTraitement.objects.select_related('risque'), Recommandation.objects.all(),
        seuils_en_vigueur(), date.today())


class RapportView(APIView):
    """GET /api/risques/rapport/?annee=&trimestre="""
    permission_classes = PERMISSIONS

    def get(self, request):
        rapport = _rapport(request.query_params)
        return Response(rapport) if rapport else _erreur("Année et trimestre (1 à 4) attendus.")


class RapportExportView(APIView):
    """GET /api/risques/rapport/export/?annee=&trimestre="""
    permission_classes = PERMISSIONS

    def get(self, request):
        rapport = _rapport(request.query_params)
        if not rapport:
            return _erreur("Année et trimestre (1 à 4) attendus.")
        reponse = HttpResponse(content_type=EXCEL)
        reponse['Content-Disposition'] = f'attachment; filename="Risques_{rapport["annee"]}_T{rapport["trimestre"]}.xlsx"'
        exporter_rapport(rapport).save(reponse)
        return reponse
