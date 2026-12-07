from datetime import date

from django.db.models import ProtectedError
from django.shortcuts import get_object_or_404
from rest_framework import generics, status
from rest_framework.permissions import SAFE_METHODS, BasePermission, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.decaissements.models import Requisition
from apps.ethique.regles import conflit
from apps.users.models import Utilisateur

from . import calculs
from .models import Intervenant, Livrable, Mission
from .serializers import CnpsSerializer, IntervenantSerializer, LivrableSerializer, MissionSerializer, ReglageSerializer

LECTURE = ('direction', 'merl', 'responsable', 'finances')
ECRITURE_SUIVI, ECRITURE_FINANCES = ('direction', 'responsable'), ('direction', 'finances')


def droits(ecriture):
    """Lecture : Direction, MERL, responsables, Finances ; écriture : les rôles donnés."""
    class Droits(BasePermission):
        def has_permission(self, request, view):
            return request.user.is_authenticated and request.user.role in (LECTURE if request.method in SAFE_METHODS else ecriture)
    return Droits


SUIVI, FINANCES = droits(ECRITURE_SUIVI), droits(ECRITURE_FINANCES)


def _erreur(message, code=status.HTTP_400_BAD_REQUEST):
    return Response({'detail': message}, status=code)


def _intervenants():
    return Intervenant.objects.select_related('fournisseur').prefetch_related('missions')


# ─── Vivier ───────────────────────────────────────────────────────────────────

class IntervenantListCreateView(generics.ListCreateAPIView):
    """GET (avec note moyenne et nombre de missions) / POST /api/consultants/intervenants/"""
    queryset, serializer_class, permission_classes = Intervenant.objects.all(), IntervenantSerializer, [SUIVI]

    def list(self, request, *args, **kwargs):
        return Response([{**IntervenantSerializer(i, context={'request': request}).data, 'note_moyenne': calculs.note_moyenne(i), 'missions': len(i.missions.all())}
                         for i in _intervenants()])


class IntervenantDetailView(generics.RetrieveUpdateDestroyAPIView):
    """GET (fiche et missions) / PATCH / DELETE /api/consultants/intervenants/<id>/"""
    queryset, serializer_class, permission_classes = _intervenants(), IntervenantSerializer, [SUIVI]

    def retrieve(self, request, *args, **kwargs):
        i = self.get_object()
        missions = i.missions.select_related('intervenant', 'projet', 'activite', 'point_focal')
        return Response({**IntervenantSerializer(i, context={'request': request}).data, 'note_moyenne': calculs.note_moyenne(i),
                         'missions': MissionSerializer(missions, many=True, context={'request': request}).data})

    def destroy(self, request, *args, **kwargs):
        try:
            return super().destroy(request, *args, **kwargs)
        except ProtectedError:
            return _erreur("Cet intervenant a des missions : passez-le inactif.")


class CnpsView(APIView):
    """PATCH /api/consultants/intervenants/<id>/cnps/ — attestation CNPS et date de fin de validité"""
    permission_classes = [FINANCES]

    def patch(self, request, pk):
        serializer = CnpsSerializer(get_object_or_404(Intervenant, pk=pk), data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(IntervenantSerializer(serializer.instance, context={'request': request}).data)


class PointsFocauxView(APIView):
    """GET /api/consultants/points-focaux/ — comptes actifs pouvant suivre une mission"""
    permission_classes = [SUIVI]

    def get(self, request):
        comptes = Utilisateur.objects.filter(is_active=True, role__in=ECRITURE_SUIVI).order_by('last_name', 'first_name')
        return Response([{'id': c.id, 'nom': c.get_full_name() or c.username} for c in comptes])


# ─── Missions et livrables ────────────────────────────────────────────────────

def _missions():
    return Mission.objects.select_related('intervenant', 'projet', 'activite', 'point_focal')


def _livrables():
    return Livrable.objects.select_related('mission__intervenant', 'valide_par', 'requisition')


class MissionListCreateView(generics.ListCreateAPIView):
    """GET /api/consultants/missions/?intervenant=&statut=  ·  POST"""
    serializer_class, permission_classes = MissionSerializer, [SUIVI]

    def get_queryset(self):
        missions, params = _missions(), self.request.query_params
        for champ in ('intervenant', 'statut'):
            if params.get(champ):
                missions = missions.filter(**{champ: params[champ]})
        return missions


class MissionDetailView(generics.RetrieveUpdateDestroyAPIView):
    """GET (fiche, livrables, totaux) / PATCH / DELETE /api/consultants/missions/<id>/"""
    queryset, serializer_class, permission_classes = _missions(), MissionSerializer, [SUIVI]

    def retrieve(self, request, *args, **kwargs):
        m = self.get_object()
        return Response({**MissionSerializer(m, context={'request': request}).data, 'livrables': LivrableSerializer(_livrables().filter(mission=m), many=True, context={'request': request}).data,
                         'totaux': calculs.ligne_honoraires(m), 'prevu': calculs.total_livrables(m),
                         'cnps_valide': calculs.cnps_valide(m.intervenant)})

    def destroy(self, request, *args, **kwargs):
        if self.get_object().livrables.exclude(statut=Livrable.Statut.ATTENDU).exists():
            return _erreur("Un livrable de cette mission a déjà été remis : passez-la annulée.")
        return super().destroy(request, *args, **kwargs)


class LivrableListCreateView(generics.ListCreateAPIView):
    """GET /api/consultants/livrables/?mission=  ·  POST"""
    serializer_class, permission_classes = LivrableSerializer, [SUIVI]

    def get_queryset(self):
        mission = self.request.query_params.get('mission')
        return _livrables().filter(mission_id=mission) if mission else _livrables()


class LivrableDetailView(generics.RetrieveUpdateDestroyAPIView):
    queryset, serializer_class, permission_classes = _livrables(), LivrableSerializer, [SUIVI]

    def destroy(self, request, *args, **kwargs):
        if self.get_object().statut == Livrable.Statut.VALIDE:
            return _erreur("Un livrable validé ne se supprime pas.")
        return super().destroy(request, *args, **kwargs)


class LivrableActionView(APIView):
    """POST /api/consultants/livrables/<id>/remettre|valider|rejeter|lier/"""
    permission_classes = [IsAuthenticated]

    def post(self, request, pk, action):
        livrable = get_object_or_404(_livrables(), pk=pk)
        role, interdit = request.user.role, status.HTTP_403_FORBIDDEN
        if action == 'remettre':
            if role not in ECRITURE_SUIVI:
                return _erreur("La remise est enregistrée par la Direction ou un responsable.", interdit)
            if livrable.statut not in (Livrable.Statut.ATTENDU, Livrable.Statut.REJETE):
                return _erreur("Ce livrable n'est pas en attente de remise.")
            if request.FILES.get('fichier'):
                livrable.fichier = request.FILES['fichier']
            livrable.statut, livrable.date_remise = Livrable.Statut.REMIS, date.today()
        elif action in ('valider', 'rejeter'):
            if role != 'direction' and livrable.mission.point_focal_id != request.user.id:
                return _erreur("Seuls le point focal de la mission et la Direction valident un livrable.", interdit)
            if conflit(compte=request.user, intervenant=livrable.mission.intervenant):
                return _erreur("Vous avez déclaré un conflit d'intérêts avec cet intervenant : "
                               "la Direction ou un autre point focal tranche ce livrable.", interdit)
            if livrable.statut != Livrable.Statut.REMIS:
                return _erreur("Seul un livrable remis se valide ou se rejette.")
            if action == 'valider':
                livrable.statut, livrable.motif = Livrable.Statut.VALIDE, ''
                livrable.valide_par, livrable.date_validation = request.user, date.today()
                livrable.taux_retenue = calculs.reglage().taux_retenue
            else:
                motif = (request.data.get('motif') or '').strip()
                if not motif:
                    return _erreur("Le motif du rejet est obligatoire.")
                livrable.statut, livrable.motif = Livrable.Statut.REJETE, motif
        elif action == 'lier':
            if role not in ECRITURE_FINANCES:
                return _erreur("Le lien avec une réquisition est réservé à la Direction et aux Finances.", interdit)
            requisition = request.data.get('requisition')
            if requisition:
                requisition = get_object_or_404(Requisition, pk=requisition)
                refus = calculs.motif_refus_lien(livrable, requisition)
                if refus:
                    return _erreur(refus)
            livrable.requisition = requisition or None
        else:
            return _erreur("Action inconnue.", status.HTTP_404_NOT_FOUND)
        livrable.save()
        return Response(LivrableSerializer(livrable, context={'request': request}).data)


# ─── Échéances, honoraires, réglage ───────────────────────────────────────────

class EcheancesView(APIView):
    """GET /api/consultants/echeances/ — livrables non validés des missions en cours, retards en tête"""
    permission_classes = [SUIVI]

    def get(self, request):
        livrables = _livrables().exclude(statut=Livrable.Statut.VALIDE).exclude(mission__statut=Mission.Statut.ANNULEE)
        donnees = LivrableSerializer(livrables, many=True, context={'request': request}).data
        return Response(sorted(donnees, key=lambda l: (not l['en_retard'], l['echeance'])))


class HonorairesView(APIView):
    """GET /api/consultants/honoraires/"""
    permission_classes = [SUIVI]

    def get(self, request):
        return Response(calculs.honoraires())


class ReglageView(APIView):
    """GET / PUT /api/consultants/reglage/"""
    permission_classes = [FINANCES]

    def get(self, request):
        return Response(ReglageSerializer(calculs.reglage()).data)

    def put(self, request):
        serializer = ReglageSerializer(calculs.reglage(), data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)
