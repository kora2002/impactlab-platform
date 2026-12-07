from django.shortcuts import get_object_or_404
from rest_framework import generics, status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.ethique.regles import conflit
from apps.users.permissions import EstDirection

from . import regles
from .models import ActionSuivi, Mandat, Organe, Participation, Resolution, Reunion, Vote
from .serializers import (
    ActionSuiviSerializer, MandatSerializer, OrganeSerializer, ResolutionSerializer, ReunionSerializer,
)

# Réservé à la direction en attendant les profils Gouvernance (administrateurs, secrétaire général) du socle
PERMISSIONS = [EstDirection]
CLOTUREE = "La réunion est clôturée : ses présences, ses votes et ses résolutions ne changent plus."


def _erreur(message):
    return Response({'detail': message}, status=status.HTTP_400_BAD_REQUEST)


def _reunion(pk):
    return get_object_or_404(Reunion.objects.select_related('organe'), pk=pk)


# ─── Organes et mandats ───────────────────────────────────────────────────────

class OrganeListCreateView(generics.ListCreateAPIView):
    """GET/POST /api/gouvernance/organes/"""
    serializer_class, permission_classes = OrganeSerializer, PERMISSIONS
    queryset = Organe.objects.all()


class OrganeDetailView(generics.RetrieveUpdateDestroyAPIView):
    serializer_class, permission_classes = OrganeSerializer, PERMISSIONS
    queryset = Organe.objects.all()


class MandatListCreateView(generics.ListCreateAPIView):
    """GET/POST /api/gouvernance/mandats/?organe="""
    serializer_class, permission_classes = MandatSerializer, PERMISSIONS

    def get_queryset(self):
        mandats = Mandat.objects.select_related('organe')
        organe = self.request.query_params.get('organe')
        return mandats.filter(organe=organe) if organe else mandats


class MandatDetailView(generics.RetrieveUpdateDestroyAPIView):
    serializer_class, permission_classes = MandatSerializer, PERMISSIONS
    queryset = Mandat.objects.select_related('organe')


# ─── Réunions ─────────────────────────────────────────────────────────────────

class ReunionListCreateView(generics.ListCreateAPIView):
    """GET /api/gouvernance/reunions/?organe=  ·  POST : crée la réunion et convie les mandataires de l'organe"""
    serializer_class, permission_classes = ReunionSerializer, PERMISSIONS

    def get_queryset(self):
        reunions = Reunion.objects.select_related('organe')
        organe = self.request.query_params.get('organe')
        return reunions.filter(organe=organe) if organe else reunions

    def perform_create(self, serializer):
        regles.creer_participations(serializer.save())


class ReunionDetailView(APIView):
    """GET /api/gouvernance/reunions/<id>/ (séance calculée)  ·  PATCH  ·  DELETE"""
    permission_classes = PERMISSIONS

    def get(self, request, pk):
        return Response(regles.detail_reunion(_reunion(pk)))

    def patch(self, request, pk):
        serializer = ReunionSerializer(_reunion(pk), data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)

    def delete(self, request, pk):
        _reunion(pk).delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class ParticipationView(APIView):
    """PATCH /api/gouvernance/participations/<id>/  {presence, represente_par?}"""
    permission_classes = PERMISSIONS

    def patch(self, request, pk):
        participation = get_object_or_404(Participation.objects.select_related('reunion__organe'), pk=pk)
        if participation.reunion.statut == Reunion.Statut.TENUE:
            return _erreur(CLOTUREE)
        presence = request.data.get('presence', participation.presence)
        if presence not in Participation.Presence.values:
            return _erreur("Présence inconnue.")
        mandataire = None
        if presence == Participation.Presence.REPRESENTE:
            mandataire = Participation.objects.filter(
                pk=request.data.get('represente_par'), reunion=participation.reunion).first()
            if mandataire is None:
                return _erreur("Choisissez le mandataire parmi les participants de la réunion.")
            erreur = regles.controler_procuration(participation, mandataire)
            if erreur:
                return _erreur(erreur)
        participation.presence, participation.represente_par = presence, mandataire
        participation.save()
        return Response({'id': participation.id, 'presence': presence, 'represente_par': mandataire and mandataire.id})


# ─── Résolutions, votes et actions de suivi ───────────────────────────────────

class ResolutionCreateView(generics.CreateAPIView):
    """POST /api/gouvernance/resolutions/  {reunion, type, libelle, texte?} — le numéro est attribué"""
    serializer_class, permission_classes = ResolutionSerializer, PERMISSIONS

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        reunion = serializer.validated_data['reunion']
        if reunion.statut == Reunion.Statut.TENUE:
            return _erreur(CLOTUREE)
        serializer.save(numero=regles.prochain_numero(reunion))
        return Response(serializer.data, status=status.HTTP_201_CREATED)


class ResolutionDetailView(generics.RetrieveUpdateDestroyAPIView):
    serializer_class, permission_classes = ResolutionSerializer, PERMISSIONS
    queryset = Resolution.objects.all()


class VoteView(APIView):
    """POST /api/gouvernance/resolutions/<id>/votes/  {participation, choix} — choix vide : le vote est retiré"""
    permission_classes = PERMISSIONS

    def post(self, request, pk):
        resolution = get_object_or_404(Resolution.objects.select_related('reunion__organe'), pk=pk)
        reunion = resolution.reunion
        if reunion.statut == Reunion.Statut.TENUE:
            return _erreur(CLOTUREE)
        etat = regles.etat_presences(reunion)
        if not etat['quorum_atteint']:
            return _erreur(f"Quorum non atteint ({etat['voix']} voix pour {etat['voix_requises']} requises) : "
                           "les délibérations ne peuvent pas s'ouvrir.")
        participation = Participation.objects.select_related('represente_par').filter(
            pk=request.data.get('participation'), reunion=reunion).first()
        if participation is None or not regles.a_une_voix(participation):
            return _erreur("Ce participant n'est ni présent ni valablement représenté.")
        choix = request.data.get('choix') or ''
        if choix and conflit(mandat=participation.mandat, resolution=resolution):
            return _erreur(f"{participation.mandat.personne} a déclaré un conflit d'intérêts sur cette résolution : "
                           "sa voix n'est pas recueillie.")
        if choix == '':
            Vote.objects.filter(resolution=resolution, participation=participation).delete()
        elif choix in Vote.Choix.values:
            Vote.objects.update_or_create(resolution=resolution, participation=participation, defaults={'choix': choix})
        else:
            return _erreur("Vote attendu : pour, contre ou abstention.")
        return Response({'resolution': resolution.id, 'participation': participation.id, 'choix': choix})


class ActionListCreateView(generics.ListCreateAPIView):
    """GET /api/gouvernance/actions/?ouvertes=1  ·  POST {resolution, libelle, responsable?, echeance?}"""
    serializer_class, permission_classes = ActionSuiviSerializer, PERMISSIONS

    def get_queryset(self):
        actions = ActionSuivi.objects.select_related('resolution')
        if self.request.query_params.get('ouvertes'):
            actions = actions.exclude(statut__in=ActionSuivi.CLOS)
        return actions


class ActionDetailView(generics.RetrieveUpdateDestroyAPIView):
    serializer_class, permission_classes = ActionSuiviSerializer, PERMISSIONS
    queryset = ActionSuivi.objects.select_related('resolution')


class TableauDeBordView(APIView):
    """GET /api/gouvernance/tableau-de-bord/"""
    permission_classes = PERMISSIONS

    def get(self, request):
        return Response(regles.tableau_de_bord())
