import csv
import secrets

from django.conf import settings
from django.db.models import ProtectedError, Q
from django.http import HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import generics, status
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import SAFE_METHODS, BasePermission
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.beneficiaires.models import Beneficiaire
from config.pagination import PaginationStandard

from . import regles
from .authentification import CleApi
from .models import EVENEMENTS, PORTEES, Abonnement, Application, ComptePortail, Consentement, Envoi, Fusion, Identifiant, PaiementEnLigne
from .serializers import (AbonnementSerializer, AccesSerializer, ApplicationSerializer, ComptePortailSerializer, ConsentementSerializer,
                          EnvoiSerializer, FusionDemandeSerializer, FusionSerializer, IdentifiantSerializer, PaiementEnLigneSerializer,
                          RetourSerializer)


class Direction(BasePermission):
    def has_permission(self, request, view):
        return request.user.is_authenticated and request.user.role == 'direction'


class LectureFinances(BasePermission):
    """Lecture : Direction et Finances (rapprochement) ; le reste : Direction."""
    def has_permission(self, request, view):
        roles = ('direction', 'finances') if request.method in SAFE_METHODS else ('direction',)
        return request.user.is_authenticated and request.user.role in roles


class ComptePortailSeul(BasePermission):
    def has_permission(self, request, view):
        return request.user.is_authenticated and hasattr(request.user, 'compte_portail')


class Portee(BasePermission):
    """Application cliente dont la clé porte l'objet demandé, en lecture."""
    def has_permission(self, request, view):
        return isinstance(request.auth, Application) and view.kwargs.get('objet') in request.auth.portees


def _erreur(message, code=status.HTTP_400_BAD_REQUEST):
    return Response({'detail': message}, status=code)


class ChoixView(APIView):
    """GET /api/portail/choix/ — libellés des listes de l'écran d'administration"""
    permission_classes = [LectureFinances]

    def get(self, request):
        return Response({
            'plateformes': Application.Plateforme.choices, 'portees': PORTEES, 'evenements': EVENEMENTS,
            'espaces': ComptePortail.Espace.choices, 'sources': Consentement.Source.choices, 'objets': list(regles.EXPORTS),
        })


# ─── Applications clientes et clés d'API (M24-01) ─────────────────────────────

class ApplicationListView(generics.ListCreateAPIView):
    """GET/POST /api/portail/applications/ — la clé en clair n'est renvoyée qu'une fois, à la création"""
    queryset = Application.objects.select_related('cree_par')
    serializer_class, permission_classes = ApplicationSerializer, [Direction]

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        cle = regles.nouvelle_cle()
        serializer.save(cle_hachee=regles.hacher(cle), prefixe=cle[:10], cree_par=request.user)
        return Response({**serializer.data, 'cle': cle}, status=status.HTTP_201_CREATED)


class ApplicationRevoquerView(APIView):
    """POST /api/portail/applications/<id>/revoquer/ — définitif : une nouvelle clé se crée au besoin"""
    permission_classes = [Direction]

    def post(self, request, pk):
        application = get_object_or_404(Application, pk=pk)
        if not application.revoquee_le:
            application.revoquee_le = timezone.now()
            application.save(update_fields=['revoquee_le'])
        return Response(ApplicationSerializer(application).data)


class DonneesView(APIView):
    """GET /api/portail/donnees/<objet>/ — lecture par une plateforme, avec l'en-tête X-Cle-Api (bénéficiaires consentants seulement)"""
    authentication_classes, permission_classes = [CleApi], [Portee]

    def get(self, request, objet):
        pagination = PaginationStandard()
        page = pagination.paginate_queryset(regles.lignes(objet, externe=True), request, view=self)
        return pagination.get_paginated_response(page)


# ─── Webhooks (M24-02) ────────────────────────────────────────────────────────

class AbonnementListView(generics.ListCreateAPIView):
    """GET/POST /api/portail/abonnements/ — le secret de signature n'est renvoyé qu'à la création"""
    queryset = Abonnement.objects.all()
    serializer_class, permission_classes = AbonnementSerializer, [Direction]

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        secret = secrets.token_hex(32)
        serializer.save(secret=secret, cree_par=request.user)
        return Response({**serializer.data, 'secret': secret}, status=status.HTTP_201_CREATED)


class AbonnementDetailView(generics.RetrieveUpdateDestroyAPIView):
    """GET/PATCH/DELETE /api/portail/abonnements/<id>/"""
    queryset = Abonnement.objects.all()
    serializer_class, permission_classes = AbonnementSerializer, [Direction]


class AbonnementTesterView(APIView):
    """POST /api/portail/abonnements/<id>/tester/ — un envoi d'essai signé, inscrit au journal"""
    permission_classes = [Direction]

    def post(self, request, pk):
        abonnement = get_object_or_404(Abonnement, pk=pk)
        envoi = regles.envoyer(abonnement, 'test', {'message': "Essai depuis IMPACT'LAB 360"})
        return Response(EnvoiSerializer(envoi).data)


class EnvoiListView(generics.ListAPIView):
    """GET /api/portail/envois/?abonnement= — journal des envois"""
    serializer_class, permission_classes = EnvoiSerializer, [Direction]

    def get_queryset(self):
        envois = Envoi.objects.select_related('abonnement')
        abonnement = self.request.query_params.get('abonnement')
        if abonnement and not abonnement.isdecimal():
            raise ValidationError({'abonnement': "Numéro d'abonnement attendu."})
        return envois.filter(abonnement=abonnement) if abonnement else envois


# ─── Registre des bénéficiaires (M24-03) ──────────────────────────────────────

class RegistreView(APIView):
    """GET /api/portail/registre/?recherche= — 50 fiches au plus, avec identifiants et dernier consentement"""
    permission_classes = [Direction]

    def get(self, request):
        recherche = (request.query_params.get('recherche') or '').strip()
        ids = Beneficiaire.objects.order_by('-id')
        if recherche:
            ids = ids.filter(Q(nom__icontains=recherche) | Q(prenom__icontains=recherche) | Q(telephone__icontains=recherche)
                             | Q(email__icontains=recherche) | Q(identifiants__valeur__icontains=recherche)).distinct()
        return Response(regles.fiches(list(ids.values_list('id', flat=True)[:50])))


class RegistreDetailView(APIView):
    """GET /api/portail/registre/<id>/ — fiche, historique du consentement et fusions reçues"""
    permission_classes = [Direction]

    def get(self, request, pk):
        beneficiaire = get_object_or_404(Beneficiaire, pk=pk)
        fiche = regles.fiches([pk])[0]
        return Response({**fiche, 'consentements': ConsentementSerializer(beneficiaire.consentements.select_related('saisi_par'), many=True).data,
                         'fusions': FusionSerializer(beneficiaire.fusions.select_related('par', 'principal'), many=True).data})


class ConsentementView(generics.CreateAPIView):
    """POST /api/portail/registre/<id>/consentement/ — accord ou retrait, tracé avec sa source, son auteur et sa date"""
    serializer_class, permission_classes = ConsentementSerializer, [Direction]

    def perform_create(self, serializer):
        serializer.save(beneficiaire=get_object_or_404(Beneficiaire, pk=self.kwargs['pk']), saisi_par=self.request.user)


class IdentifiantView(generics.CreateAPIView):
    """POST /api/portail/registre/<id>/identifiants/"""
    serializer_class, permission_classes = IdentifiantSerializer, [Direction]

    def perform_create(self, serializer):
        serializer.save(beneficiaire=get_object_or_404(Beneficiaire, pk=self.kwargs['pk']))


class IdentifiantDetailView(generics.DestroyAPIView):
    """DELETE /api/portail/identifiants/<id>/"""
    queryset = Identifiant.objects.all()
    serializer_class, permission_classes = IdentifiantSerializer, [Direction]


class DoublonsView(APIView):
    """GET /api/portail/doublons/ — fiches qui partagent un téléphone, un e-mail ou un identifiant"""
    permission_classes = [Direction]

    def get(self, request):
        return Response(regles.doublons())


class FusionView(generics.ListCreateAPIView):
    """GET /api/portail/fusions/ — journal · POST { principal, doublon } — fusion par la Direction"""
    queryset = Fusion.objects.select_related('par', 'principal')
    serializer_class, permission_classes = FusionSerializer, [Direction]

    def create(self, request, *args, **kwargs):
        demande = FusionDemandeSerializer(data=request.data)
        demande.is_valid(raise_exception=True)
        principal, doublon = demande.validated_data['principal'], demande.validated_data['doublon']
        try:
            regles.fusionner(principal, doublon, request.user)
        except ValueError as erreur:
            return _erreur(str(erreur))
        except ProtectedError:
            return _erreur("Fusion impossible : une donnée protégée du doublon ne peut pas passer sur la fiche gardée. Rien n'a été changé.")
        return Response(regles.fiches([principal.pk])[0], status=status.HTTP_201_CREATED)


# ─── Comptes du portail (M24-04) ──────────────────────────────────────────────

class CompteListView(generics.ListCreateAPIView):
    """GET/POST /api/portail/comptes/"""
    queryset = ComptePortail.objects.select_related('utilisateur')
    serializer_class, permission_classes = ComptePortailSerializer, [Direction]


class CompteDetailView(APIView):
    """PATCH /api/portail/comptes/<id>/ { actif } — ouvrir ou fermer l'accès au portail"""
    permission_classes = [Direction]

    def patch(self, request, pk):
        compte = get_object_or_404(ComptePortail.objects.select_related('utilisateur'), pk=pk)
        acces = AccesSerializer(data=request.data)
        acces.is_valid(raise_exception=True)
        compte.utilisateur.is_active = acces.validated_data['actif']
        compte.utilisateur.save(update_fields=['is_active'])
        return Response(ComptePortailSerializer(compte).data)


class FichesView(APIView):
    """GET /api/portail/fiches/<espace>/ — fiches qu'un compte du portail peut viser"""
    permission_classes = [Direction]

    def get(self, request, espace):
        if espace not in regles.FICHES:
            return _erreur("Espace inconnu.", status.HTTP_404_NOT_FOUND)
        return Response([{'id': f.pk, 'nom': str(f)} for f in regles.FICHES[espace].objects.all()])


# ─── Espace d'un compte du portail (M24-04, M24-05) ───────────────────────────

class EspaceView(APIView):
    """GET /api/portail/espace/ — sa fiche et ses propres données, en lecture"""
    permission_classes = [ComptePortailSeul]

    def get(self, request):
        compte = request.user.compte_portail
        try:
            contenu = regles.espace(compte)
        except regles.FICHES[compte.espace].DoesNotExist:
            return _erreur("Votre fiche n'est plus au registre. Contactez Impact'Lab.", status.HTTP_404_NOT_FOUND)
        return Response({**contenu, 'identifiant': request.user.username, 'paiement': compte.espace in regles.OBJET_DE})


class EspacePaiementsView(generics.ListCreateAPIView):
    """GET/POST /api/portail/espace/paiements/ — ses paiements en ligne ; POST crée l'intention de paiement"""
    serializer_class, permission_classes = PaiementEnLigneSerializer, [ComptePortailSeul]

    def get_queryset(self):
        return PaiementEnLigne.objects.filter(compte=self.request.user.compte_portail).select_related(
            'compte', 'projet', 'cotisation', 'don', 'ligne_releve__compte_tresorerie')

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            paiement = regles.payer(request.user.compte_portail, **{c: serializer.validated_data.get(c) for c in
                                                                     ('operateur', 'telephone', 'montant', 'projet')})
        except ValueError as erreur:
            return _erreur(str(erreur))
        return Response(PaiementEnLigneSerializer(paiement).data, status=status.HTTP_201_CREATED)


class EspaceSimulerView(APIView):
    """POST /api/portail/espace/paiements/<id>/simuler/ { reussi } — retour simulé de l'opérateur Mobile Money"""
    permission_classes = [ComptePortailSeul]

    def post(self, request, pk):
        if not settings.PAIEMENT_SIMULE:  # en production, seul le retour signé de l'agrégateur confirme un paiement
            return _erreur("La confirmation simulée est désactivée sur cette plateforme.", status.HTTP_403_FORBIDDEN)
        paiement = get_object_or_404(PaiementEnLigne, pk=pk, compte=request.user.compte_portail)
        retour = RetourSerializer(data=request.data)
        retour.is_valid(raise_exception=True)
        try:
            paiement = regles.simuler_retour(paiement, reussi=retour.validated_data['reussi'])
        except ValueError as erreur:
            return _erreur(str(erreur))
        return Response(PaiementEnLigneSerializer(paiement).data)


class PaiementListView(generics.ListAPIView):
    """GET /api/portail/paiements/ — tous les paiements en ligne et leur rapprochement (Direction, Finances)"""
    queryset = PaiementEnLigne.objects.select_related('compte__utilisateur', 'projet', 'cotisation', 'don', 'ligne_releve__compte_tresorerie')
    serializer_class, permission_classes = PaiementEnLigneSerializer, [LectureFinances]


# ─── Import et export (M24-06) ────────────────────────────────────────────────

class ExportView(APIView):
    """GET /api/portail/export/<objet>/<csv|json>/ — membres, bénéficiaires, projets ou dons"""
    permission_classes = [Direction]

    def get(self, request, objet, extension):
        if objet not in regles.EXPORTS or extension not in ('csv', 'json'):
            return _erreur("Export inconnu.", status.HTTP_404_NOT_FOUND)
        if extension == 'csv':
            reponse = HttpResponse(regles.en_csv(objet), content_type='text/csv; charset=utf-8')
        else:
            reponse = JsonResponse(list(regles.lignes(objet)), safe=False, json_dumps_params={'ensure_ascii': False})
        reponse['Content-Disposition'] = f'attachment; filename="{objet}-{timezone.localdate():%Y-%m-%d}.{extension}"'
        return reponse


class ImportView(APIView):
    """POST /api/portail/import/beneficiaires/ (fichier CSV) — rapport : créés, doublons écartés, lignes en erreur"""
    permission_classes = [Direction]

    def post(self, request):
        fichier = request.FILES.get('fichier')
        if not fichier:
            return _erreur("Joignez un fichier CSV.")
        if fichier.size > 5 * 1024 * 1024:
            return _erreur("Fichier trop lourd : 5 Mo au plus.")
        try:
            return Response(regles.importer(fichier.read(), request.user))
        except (ValueError, csv.Error) as erreur:
            return _erreur(f"Fichier illisible : {erreur}")
