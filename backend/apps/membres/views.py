from datetime import date

from django.shortcuts import get_object_or_404
from django.utils.dateparse import parse_date
from rest_framework import generics, status
from rest_framework.permissions import SAFE_METHODS, BasePermission
from rest_framework.response import Response
from rest_framework.views import APIView

from . import calculs
from .models import Bareme, Membre, Paiement, Sanction
from .serializers import BaremeSerializer, MembreSerializer, PaiementSerializer, SanctionSerializer

LECTURE = ['direction', 'finances']


class LectureFinancesEcritureDirection(BasePermission):
    """Lecture : Direction ou Finances. Écriture : Direction (secrétariat général)."""
    def has_permission(self, request, view):
        if not request.user.is_authenticated:
            return False
        return request.user.role in LECTURE if request.method in SAFE_METHODS else request.user.role == 'direction'


class DirectionOuFinances(BasePermission):
    """Paiements : Direction ou Finances, en lecture comme en écriture."""
    def has_permission(self, request, view):
        return request.user.is_authenticated and request.user.role in LECTURE


REGISTRE = [LectureFinancesEcritureDirection]


def _erreur(message):
    return Response({'detail': message}, status=status.HTTP_400_BAD_REQUEST)


def _date(valeur, defaut=None):
    return parse_date(str(valeur)) if valeur else defaut


def _resume(m, jour):
    return {**MembreSerializer(m).data, 'a_jour': calculs.a_jour(m, jour) if calculs.membre_a(m, jour) else None,
            'suspendu': calculs.suspendu(m, jour)}


# ─── Registre ─────────────────────────────────────────────────────────────────

class MembreListCreateView(generics.ListCreateAPIView):
    """GET /api/membres/membres/?statut=&categorie= (avec le statut à jour du jour)  ·  POST : nouvelle demande"""
    serializer_class, permission_classes = MembreSerializer, REGISTRE
    queryset = Membre.objects.all()

    def list(self, request, *args, **kwargs):
        membres = calculs.membres_complets()
        for champ in ('statut', 'categorie'):
            if request.query_params.get(champ):
                membres = membres.filter(**{champ: request.query_params[champ]})
        aujourd_hui = date.today()
        return Response([_resume(m, aujourd_hui) for m in membres])


class MembreDetailView(generics.RetrieveUpdateDestroyAPIView):
    """GET (fiche avec paiements et sanctions)  ·  PATCH  ·  DELETE (seulement une demande : sinon on archive)"""
    serializer_class, permission_classes = MembreSerializer, REGISTRE
    queryset = Membre.objects.all()

    def retrieve(self, request, *args, **kwargs):
        m = get_object_or_404(calculs.membres_complets(), pk=kwargs['pk'])
        aujourd_hui = date.today()
        return Response({**_resume(m, aujourd_hui), 'votant': bool(calculs.votants([m], aujourd_hui)),
                         'paiements': PaiementSerializer(m.paiements.all(), many=True).data,
                         'sanctions': SanctionSerializer(m.sanctions.all(), many=True).data})

    def destroy(self, request, *args, **kwargs):
        if self.get_object().statut != Membre.Statut.DEMANDE:
            return _erreur("Un membre ne se supprime pas : enregistrez sa démission, son décès ou sa radiation.")
        return super().destroy(request, *args, **kwargs)


class MembreActionView(APIView):
    """POST /api/membres/membres/<id>/<verifier|avis-be|agreer|refuser|activer|fin>/"""
    permission_classes = REGISTRE

    def post(self, request, pk, action):
        membre = get_object_or_404(Membre, pk=pk)
        try:
            if action == 'fin':
                jour = _date(request.data.get('date'))
                if not jour:
                    return _erreur("Date d'effet attendue au format AAAA-MM-JJ.")
                calculs.mettre_fin(membre, request.data.get('nature'), jour, request.data.get('motif', ''))
            elif action in calculs.CIRCUIT:
                calculs.avancer(membre, action, date.today(), request.data.get('avis'), request.data.get('resolution'))
            else:
                return Response({'detail': "Étape inconnue."}, status=status.HTTP_404_NOT_FOUND)
        except ValueError as erreur:
            return _erreur(str(erreur))
        return Response(MembreSerializer(membre).data)


# ─── Paiements, sanctions, barèmes ────────────────────────────────────────────

class PaiementCreateView(generics.CreateAPIView):
    """POST /api/membres/paiements/ — le numéro de reçu est attribué"""
    serializer_class, permission_classes = PaiementSerializer, [DirectionOuFinances]


class PaiementDetailView(generics.RetrieveUpdateDestroyAPIView):
    serializer_class, permission_classes = PaiementSerializer, [DirectionOuFinances]
    queryset = Paiement.objects.select_related('membre')


class SanctionListCreateView(generics.ListCreateAPIView):
    """GET/POST /api/membres/sanctions/"""
    serializer_class, permission_classes = SanctionSerializer, REGISTRE
    queryset = Sanction.objects.select_related('membre')


class SanctionDetailView(generics.RetrieveUpdateDestroyAPIView):
    serializer_class, permission_classes = SanctionSerializer, REGISTRE
    queryset = Sanction.objects.select_related('membre')


class SanctionActionView(APIView):
    """POST /api/membres/sanctions/<id>/prononcer/ {date_decision, resolution?, fin_suspension?}  ·  …/classer/"""
    permission_classes = REGISTRE

    def post(self, request, pk, action):
        sanction = get_object_or_404(Sanction.objects.select_related('membre'), pk=pk)
        try:
            if action == 'prononcer':
                jour = _date(request.data.get('date_decision'))
                if not jour:
                    return _erreur("Date de décision attendue au format AAAA-MM-JJ.")
                calculs.prononcer(sanction, jour, request.data.get('resolution'), _date(request.data.get('fin_suspension')))
            elif action == 'classer':
                if sanction.statut != 'instruction':
                    raise ValueError("Cette sanction a déjà été tranchée.")
                sanction.statut = 'classee'
                sanction.save()
            else:
                return Response({'detail': "Étape inconnue."}, status=status.HTTP_404_NOT_FOUND)
        except ValueError as erreur:
            return _erreur(str(erreur))
        return Response(SanctionSerializer(sanction).data)


class BaremeListView(generics.ListAPIView):
    """GET /api/membres/baremes/"""
    serializer_class, permission_classes = BaremeSerializer, REGISTRE
    queryset = Bareme.objects.all()


class BaremeView(APIView):
    """PUT /api/membres/baremes/<année>/ : crée ou met à jour le barème d'une année"""
    permission_classes = REGISTRE

    def put(self, request, annee):
        bareme = Bareme.objects.filter(annee=annee).first() or Bareme(annee=annee)
        serializer = BaremeSerializer(bareme, data={**request.data, 'annee': annee}, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)


# ─── Cotisations et votants ───────────────────────────────────────────────────

class CotisationsView(APIView):
    """GET /api/membres/cotisations/?annee= : appel de l'année (dû, payé, reste, taux de recouvrement)"""
    permission_classes = REGISTRE

    def get(self, request):
        aujourd_hui = date.today()
        try:
            annee = int(request.query_params.get('annee') or aujourd_hui.year)
        except ValueError:
            return _erreur("Année attendue.")
        return Response(calculs.appel(annee, calculs.membres_complets(), aujourd_hui))


class VotantsView(APIView):
    """GET /api/membres/votants/?date= : membres qui peuvent voter à l'AG ce jour-là"""
    permission_classes = REGISTRE

    def get(self, request):
        jour = _date(request.query_params.get('date'), date.today())
        if not jour:
            return _erreur("Date attendue au format AAAA-MM-JJ.")
        votants = calculs.votants(calculs.membres_complets(), jour)
        return Response({'date': jour, 'votants': [MembreSerializer(m).data for m in votants]})
