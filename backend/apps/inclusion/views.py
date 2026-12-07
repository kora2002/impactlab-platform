from datetime import date

from django.db.models import Q
from django.shortcuts import get_object_or_404
from rest_framework import generics
from rest_framework.permissions import SAFE_METHODS, BasePermission
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.beneficiaires.models import Beneficiaire
from apps.inscriptions.models import Inscription
from apps.programmes.models import Cohorte
from apps.users.permissions import EstDirectionOuMERL

from . import calculs
from .models import CibleInclusion, CritereVulnerabilite, ProfilInclusion
from .serializers import CibleSerializer, CritereSerializer, ProfilSerializer

SUIVI = ['direction', 'merl', 'responsable']


class SuiviInclusion(BasePermission):
    """Chiffres agrégés et cibles : Direction, MERL ou Responsable."""
    def has_permission(self, request, view):
        return request.user.is_authenticated and request.user.role in SUIVI


class LectureSuiviEcritureDirection(BasePermission):
    """Critères : lecture par la Direction, le MERL ou un Responsable ; écriture par la Direction."""
    def has_permission(self, request, view):
        if not request.user.is_authenticated:
            return False
        return request.user.role in SUIVI if request.method in SAFE_METHODS else request.user.role == 'direction'


SENSIBLE = [EstDirectionOuMERL]  # profils d'inclusion : données de santé et de vulnérabilité


def inscriptions_completes():
    """Inscriptions avec la personne, son profil d'inclusion et ses critères, préchargés."""
    return Inscription.objects.select_related('beneficiaire__profil_inclusion', 'cohorte').prefetch_related(
        'beneficiaire__profil_inclusion__criteres')


# ─── Critères et profils ──────────────────────────────────────────────────────

class CritereListCreateView(generics.ListCreateAPIView):
    """GET/POST /api/inclusion/criteres/"""
    serializer_class, permission_classes = CritereSerializer, [LectureSuiviEcritureDirection]
    queryset = CritereVulnerabilite.objects.all()


class CritereDetailView(generics.RetrieveUpdateDestroyAPIView):
    serializer_class, permission_classes = CritereSerializer, [LectureSuiviEcritureDirection]
    queryset = CritereVulnerabilite.objects.all()


class ProfilListView(APIView):
    """GET /api/inclusion/profils/?q= : les bénéficiaires et ce que l'on sait de leur situation d'inclusion"""
    permission_classes = SENSIBLE

    def get(self, request):
        beneficiaires = Beneficiaire.objects.select_related('profil_inclusion').prefetch_related(
            'profil_inclusion__criteres').order_by('nom', 'prenom')
        recherche = request.query_params.get('q', '').strip()
        if recherche:
            beneficiaires = beneficiaires.filter(Q(nom__icontains=recherche) | Q(prenom__icontains=recherche))
        aujourd_hui = date.today()
        lignes = []
        for b in beneficiaires:
            profil = calculs.profil_de(b)
            lignes.append({'id': b.id, 'nom': b.nom, 'prenom': b.prenom, 'genre': b.genre,
                           'consentement': profil.consentement if profil else None,
                           **calculs.situation(b, aujourd_hui)})
        return Response(lignes)


class ProfilView(APIView):
    """GET/PUT /api/inclusion/profils/<id du bénéficiaire>/ — sans consentement, rien n'est gardé"""
    permission_classes = SENSIBLE

    def _reponse(self, beneficiaire, profil):
        # sans profil enregistré, on renvoie un profil vierge : un profil non sauvé ne peut pas lire ses critères
        donnees = ProfilSerializer(profil).data if profil else {
            **dict.fromkeys(calculs.DOMAINES), 'consentement': False, 'date_consentement': None, 'criteres': [],
            'handicap': None, 'vulnerable': None}
        return Response({'beneficiaire': {'id': beneficiaire.id, 'nom': beneficiaire.nom, 'prenom': beneficiaire.prenom,
                                          'genre': beneficiaire.genre, 'date_naissance': beneficiaire.date_naissance},
                         **donnees})

    def get(self, request, pk):
        beneficiaire = get_object_or_404(Beneficiaire, pk=pk)
        return self._reponse(beneficiaire, calculs.profil_de(beneficiaire))

    def put(self, request, pk):
        beneficiaire = get_object_or_404(Beneficiaire, pk=pk)
        profil = calculs.profil_de(beneficiaire) or ProfilInclusion(beneficiaire=beneficiaire)
        serializer = ProfilSerializer(profil, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        return self._reponse(beneficiaire, serializer.save())


# ─── Cohortes, cibles, tableau de bord ────────────────────────────────────────

class CohorteListView(APIView):
    """GET /api/inclusion/cohortes/ : cible, composition et alertes de chaque cohorte"""
    permission_classes = [SuiviInclusion]

    def get(self, request):
        par_cohorte = {}
        for inscription in inscriptions_completes():
            par_cohorte.setdefault(inscription.cohorte_id, []).append(inscription)
        cohortes = Cohorte.objects.select_related('programme', 'cible_inclusion').order_by('-date_debut', 'nom')
        return Response([{'id': c.id, 'nom': c.nom, 'programme': c.programme_id, 'programme_nom': c.programme.nom,
                          'date_debut': c.date_debut, **calculs.etat_cohorte(c, par_cohorte.get(c.id, []))}
                         for c in cohortes])


class CibleView(APIView):
    """PUT /api/inclusion/cibles/<id de la cohorte>/  {part_femmes?, part_handicap?, part_vulnerables?, part_jeunes?}"""
    permission_classes = [SuiviInclusion]

    def put(self, request, pk):
        cohorte = get_object_or_404(Cohorte, pk=pk)
        cible = CibleInclusion.objects.filter(cohorte=cohorte).first() or CibleInclusion(cohorte=cohorte)
        serializer = CibleSerializer(cible, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)


class TableauDeBordView(APIView):
    """GET /api/inclusion/tableau-de-bord/?programme=&cohorte="""
    permission_classes = [SuiviInclusion]

    def get(self, request):
        inscriptions = inscriptions_completes()
        if request.query_params.get('programme'):
            inscriptions = inscriptions.filter(cohorte__programme=request.query_params['programme'])
        if request.query_params.get('cohorte'):
            inscriptions = inscriptions.filter(cohorte=request.query_params['cohorte'])
        return Response(calculs.tableau_de_bord(inscriptions, date.today()))
