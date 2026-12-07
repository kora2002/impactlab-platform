from datetime import date

from django.db.models import ProtectedError, Sum
from django.shortcuts import get_object_or_404
from django.utils.dateparse import parse_date
from rest_framework import generics, status
from rest_framework.permissions import SAFE_METHODS, BasePermission
from rest_framework.response import Response
from rest_framework.views import APIView

from . import calculs
from .models import Affectation, Benevole, Indemnite, Pointage
from .serializers import AffectationSerializer, BenevoleSerializer, IndemniteSerializer, PointageSerializer, ReglageSerializer

LECTURE = ('direction', 'merl', 'responsable', 'finances')


def droits(ecriture):
    """Lecture : Direction, MERL, responsables, Finances ; écriture : les rôles donnés."""
    class Droits(BasePermission):
        def has_permission(self, request, view):
            return request.user.is_authenticated and request.user.role in (LECTURE if request.method in SAFE_METHODS else ecriture)
    return Droits


SUIVI, FINANCES, DIRECTION = droits(('direction', 'responsable')), droits(('direction', 'finances')), droits(('direction',))


def _erreur(message):
    return Response({'detail': message}, status=status.HTTP_400_BAD_REQUEST)


def _periode(request):
    """?du=&au= ; par défaut, du 1er janvier à aujourd'hui. None si une date est illisible."""
    aujourd_hui = date.today()
    du = parse_date(request.query_params.get('du') or '') or (None if request.query_params.get('du') else date(aujourd_hui.year, 1, 1))
    au = parse_date(request.query_params.get('au') or '') or (None if request.query_params.get('au') else aujourd_hui)
    return (du, au) if du and au and du <= au else None


def _avec_alertes(benevoles, regl):
    jour = date.today()
    return [{**BenevoleSerializer(b).data, 'alertes': calculs.alertes(b.indemnites.all(), jour, regl)} for b in benevoles]


# ─── Bénévoles et affectations ────────────────────────────────────────────────

class BenevoleListCreateView(generics.ListCreateAPIView):
    """GET (avec alertes de requalification) / POST /api/benevoles/benevoles/"""
    queryset, serializer_class, permission_classes = Benevole.objects.all(), BenevoleSerializer, [SUIVI]

    def list(self, request, *args, **kwargs):
        return Response(_avec_alertes(Benevole.objects.prefetch_related('indemnites'), calculs.reglage()))


class BenevoleDetailView(generics.RetrieveUpdateDestroyAPIView):
    """GET (fiche) / PATCH / DELETE /api/benevoles/benevoles/<id>/"""
    queryset, serializer_class, permission_classes = Benevole.objects.all(), BenevoleSerializer, [SUIVI]

    def retrieve(self, request, *args, **kwargs):
        b = self.get_object()
        pointages = b.pointages.select_related('affectation__projet', 'benevole')
        return Response({**BenevoleSerializer(b).data, 'alertes': calculs.alertes(b.indemnites.all(), date.today(), calculs.reglage()),
                         'affectations': AffectationSerializer(b.affectations.select_related('projet', 'activite', 'benevole'), many=True).data,
                         'pointages': PointageSerializer(pointages, many=True).data,
                         'heures': float(pointages.aggregate(t=Sum('heures'))['t'] or 0),
                         'indemnites': IndemniteSerializer(b.indemnites.select_related('benevole'), many=True).data})

    def destroy(self, request, *args, **kwargs):
        try:
            return super().destroy(request, *args, **kwargs)
        except ProtectedError:
            return _erreur("Ce bénévole a des heures ou des indemnités enregistrées : passez-le inactif.")


class AffectationListCreateView(generics.ListCreateAPIView):
    """GET /api/benevoles/affectations/?benevole=  ·  POST"""
    serializer_class, permission_classes = AffectationSerializer, [SUIVI]

    def get_queryset(self):
        affectations = Affectation.objects.select_related('benevole', 'projet', 'activite')
        benevole = self.request.query_params.get('benevole')
        return affectations.filter(benevole_id=benevole) if benevole else affectations


class AffectationDetailView(generics.RetrieveUpdateDestroyAPIView):
    queryset, serializer_class, permission_classes = Affectation.objects.all(), AffectationSerializer, [SUIVI]


# ─── Heures ───────────────────────────────────────────────────────────────────

class PointageListCreateView(generics.ListCreateAPIView):
    """GET /api/benevoles/pointages/?mois=AAAA-MM&benevole=  ·  POST (taux du réglage copié)"""
    serializer_class, permission_classes = PointageSerializer, [SUIVI]

    def get_queryset(self):
        pointages = Pointage.objects.select_related('benevole', 'affectation__projet')
        mois, benevole = self.request.query_params.get('mois'), self.request.query_params.get('benevole')
        if mois:
            annee, _, numero = mois.partition('-')
            if annee.isdigit() and numero.isdigit():
                pointages = pointages.filter(date__year=int(annee), date__month=int(numero))
        return pointages.filter(benevole_id=benevole) if benevole else pointages

    def perform_create(self, serializer):
        serializer.save(taux=calculs.reglage().taux_horaire)


class PointageDetailView(generics.RetrieveUpdateDestroyAPIView):
    queryset, serializer_class, permission_classes = Pointage.objects.all(), PointageSerializer, [SUIVI]


# ─── Indemnités et alertes ────────────────────────────────────────────────────

class IndemniteListCreateView(generics.ListCreateAPIView):
    """GET /api/benevoles/indemnites/?annee=&benevole=  ·  POST"""
    serializer_class, permission_classes = IndemniteSerializer, [FINANCES]

    def get_queryset(self):
        indemnites = Indemnite.objects.select_related('benevole')
        annee, benevole = self.request.query_params.get('annee'), self.request.query_params.get('benevole')
        if annee and annee.isdigit():
            indemnites = indemnites.filter(date__year=int(annee))
        return indemnites.filter(benevole_id=benevole) if benevole else indemnites

    def perform_create(self, serializer):
        serializer.save(auteur=self.request.user)


class IndemniteDetailView(generics.RetrieveUpdateDestroyAPIView):
    queryset, serializer_class, permission_classes = Indemnite.objects.all(), IndemniteSerializer, [FINANCES]


class AlertesView(APIView):
    """GET /api/benevoles/alertes/ — bénévoles exposés à un risque de requalification"""
    permission_classes = [FINANCES]

    def get(self, request):
        lignes = _avec_alertes(Benevole.objects.filter(indemnites__isnull=False).distinct().prefetch_related('indemnites'), calculs.reglage())
        return Response([l for l in lignes if l['alertes']])


# ─── Valorisation, attestation, réglage ───────────────────────────────────────

class ValorisationView(APIView):
    """GET /api/benevoles/valorisation/?du=&au="""
    permission_classes = [SUIVI]

    def get(self, request):
        periode = _periode(request)
        return Response(calculs.valorisation(*periode)) if periode else _erreur("Période attendue : du et au au format AAAA-MM-JJ, du avant au.")


class AttestationView(APIView):
    """GET /api/benevoles/attestation/<id>/?du=&au="""
    permission_classes = [SUIVI]

    def get(self, request, pk):
        benevole, periode = get_object_or_404(Benevole, pk=pk), _periode(request)
        if not periode:
            return _erreur("Période attendue : du et au au format AAAA-MM-JJ, du avant au.")
        donnees = calculs.attestation(benevole, *periode)
        return Response({**donnees, 'benevole': BenevoleSerializer(benevole).data,
                         'affectations': AffectationSerializer(donnees['affectations'], many=True).data})


class ReglageView(APIView):
    """GET / PUT /api/benevoles/reglage/"""
    permission_classes = [DIRECTION]

    def get(self, request):
        return Response(ReglageSerializer(calculs.reglage()).data)

    def put(self, request):
        serializer = ReglageSerializer(calculs.reglage(), data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)
