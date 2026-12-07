from datetime import date

from django.db import transaction
from django.db.models import ProtectedError
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from rest_framework import generics, status
from rest_framework.permissions import SAFE_METHODS, BasePermission
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.users.permissions import EstFinancesOuDirection

from . import calculs, exports
from .models import Don, Donateur, Reglage
from .serializers import DonateurSerializer, DonSerializer, ReglageSerializer

EXCEL = 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'


class LectureFinancesEcritureDirection(BasePermission):
    """Lecture : Direction et Finances. Écriture : Direction (contrôle éthique, seuil)."""
    def has_permission(self, request, view):
        if not request.user.is_authenticated:
            return False
        return request.user.role in ('direction', 'finances') if request.method in SAFE_METHODS else request.user.role == 'direction'


def _erreur(message):
    return Response({'detail': message}, status=status.HTTP_400_BAD_REQUEST)


def _annee(request):
    try:
        return int(request.query_params.get('annee') or date.today().year)
    except ValueError:
        return None


# ─── Donateurs ────────────────────────────────────────────────────────────────

class DonateurListCreateView(generics.ListCreateAPIView):
    """GET/POST /api/dons/donateurs/"""
    queryset, serializer_class, permission_classes = Donateur.objects.all(), DonateurSerializer, [EstFinancesOuDirection]


class DonateurDetailView(generics.RetrieveUpdateDestroyAPIView):
    """GET (fiche et dons) / PATCH / DELETE /api/dons/donateurs/<id>/"""
    queryset, serializer_class, permission_classes = Donateur.objects.all(), DonateurSerializer, [EstFinancesOuDirection]

    def retrieve(self, request, *args, **kwargs):
        donateur = self.get_object()
        dons = donateur.dons.select_related('projet', 'programme', 'recette', 'donateur').prefetch_related('recette__encaissements')
        return Response({**DonateurSerializer(donateur).data, 'dons': DonSerializer(dons, many=True).data,
                         'annees': sorted({d.date.year for d in dons if d.statut == Don.Statut.VALIDE}, reverse=True)})

    def destroy(self, request, *args, **kwargs):
        try:
            return super().destroy(request, *args, **kwargs)
        except ProtectedError:
            return _erreur("Ce donateur a des dons enregistrés : il ne se supprime pas.")


# ─── Dons ─────────────────────────────────────────────────────────────────────

class DonListCreateView(generics.ListCreateAPIView):
    """GET /api/dons/dons/?annee=&statut=&donateur=  ·  POST (contrôle éthique selon le seuil)"""
    serializer_class, permission_classes = DonSerializer, [EstFinancesOuDirection]

    def get_queryset(self):
        dons = Don.objects.select_related('donateur', 'projet', 'programme', 'recette').prefetch_related('recette__encaissements')
        filtres = {'date__year': 'annee', 'statut': 'statut', 'donateur': 'donateur'}
        return dons.filter(**{champ: self.request.query_params[p] for champ, p in filtres.items() if self.request.query_params.get(p)})

    @transaction.atomic
    def perform_create(self, serializer):
        calculs.enregistrer(serializer.save(auteur=self.request.user), self.request.user)


class DonDetailView(generics.RetrieveUpdateDestroyAPIView):
    """GET / PATCH / DELETE /api/dons/dons/<id>/ (suppression : seulement un don à vérifier)"""
    queryset = Don.objects.select_related('donateur', 'projet', 'programme', 'recette').prefetch_related('recette__encaissements')
    serializer_class, permission_classes = DonSerializer, [EstFinancesOuDirection]

    def destroy(self, request, *args, **kwargs):
        if self.get_object().statut != Don.Statut.A_VERIFIER:
            return _erreur("Un don contrôlé reste au registre : il ne se supprime pas.")
        return super().destroy(request, *args, **kwargs)


class DonControleView(APIView):
    """POST /api/dons/dons/<id>/<valider|refuser>/ {note} — Direction"""
    permission_classes = [LectureFinancesEcritureDirection]

    @transaction.atomic
    def post(self, request, pk, action):
        if action not in ('valider', 'refuser'):
            return Response({'detail': "Décision inconnue."}, status=status.HTTP_404_NOT_FOUND)
        don = get_object_or_404(Don, pk=pk)
        try:
            calculs.controler(don, action, request.user, date.today(), request.data.get('note', ''))
        except ValueError as erreur:
            return _erreur(str(erreur))
        return Response(DonSerializer(don).data)


# ─── Synthèse, registre, attestation, réglage ─────────────────────────────────

class SyntheseView(APIView):
    """GET /api/dons/synthese/?annee="""
    permission_classes = [EstFinancesOuDirection]

    def get(self, request):
        annee = _annee(request)
        return Response(calculs.synthese(annee)) if annee else _erreur("Année attendue.")


class RegistreView(APIView):
    """GET /api/dons/registre/?annee= — registre des dons au modèle du manuel, en Excel"""
    permission_classes = [EstFinancesOuDirection]

    def get(self, request):
        annee = _annee(request)
        if not annee:
            return _erreur("Année attendue.")
        reponse = HttpResponse(content_type=EXCEL)
        reponse['Content-Disposition'] = f'attachment; filename="Registre_des_dons_{annee}.xlsx"'
        exports.exporter_registre(annee, calculs.registre(annee)).save(reponse)
        return reponse


class AttestationView(APIView):
    """GET /api/dons/attestation/<donateur>/<annee>/ — dons validés de l'année et totaux"""
    permission_classes = [EstFinancesOuDirection]

    def get(self, request, donateur, annee):
        donateur = get_object_or_404(Donateur, pk=donateur)
        donnees = calculs.attestation(donateur, annee)
        return Response({**donnees, 'donateur': DonateurSerializer(donateur).data, 'dons': DonSerializer(donnees['dons'], many=True).data})


class ReglageView(APIView):
    """GET / PUT /api/dons/reglage/ {seuil_alerte}"""
    permission_classes = [LectureFinancesEcritureDirection]

    def get(self, request):
        return Response(ReglageSerializer(Reglage.objects.get_or_create(pk=1)[0]).data)

    def put(self, request):
        serializer = ReglageSerializer(Reglage.objects.get_or_create(pk=1)[0], data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)
