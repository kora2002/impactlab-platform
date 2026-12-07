from datetime import date

from django.db import transaction
from django.db.models import ProtectedError, Q
from django.shortcuts import get_object_or_404
from rest_framework import generics, status
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import SAFE_METHODS, BasePermission
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.projets.models import Projet

from . import calculs
from .models import Absence, Agent, AjustementConge, Contrat, FeuilleTemps, LigneTemps, Piece
from .serializers import (AbsenceSerializer, AgentSerializer, AjustementSerializer, ContratSerializer, FeuilleSerializer,
                          LigneTempsSerializer, PieceSerializer, ReglageSerializer)

GESTION = ('direction', 'finances')
Feuille = FeuilleTemps.Statut


class Dossier(BasePermission):
    """Dossiers, salaires, imputation, réglage : lecture Direction et Finances, écriture Direction."""
    def has_permission(self, request, view):
        return request.user.is_authenticated and request.user.role in (GESTION if request.method in SAFE_METHODS else ('direction',))


class EcritureDirection(BasePermission):
    """Lecture par tout compte connecté (filtrée par get_queryset), écriture par la Direction."""
    def has_permission(self, request, view):
        return request.user.is_authenticated and (request.method in SAFE_METHODS or request.user.role == 'direction')


def _erreur(message):
    return Response({'detail': message}, status=status.HTTP_400_BAD_REQUEST)


def _mois(texte):
    """AAAA-MM → 1er du mois, None si illisible."""
    annee, _, numero = (texte or '').partition('-')
    return date(int(annee), int(numero), 1) if annee.isdigit() and numero.isdigit() and 1 <= int(numero) <= 12 else None


def agents_visibles(utilisateur):
    """Direction et Finances : tous ; les autres : eux-mêmes et leur équipe directe."""
    if utilisateur.role in GESTION:
        return Agent.objects.all()
    return Agent.objects.filter(Q(compte=utilisateur) | Q(superieur__compte=utilisateur))


def _proprietaire(utilisateur, agent):
    return utilisateur.role == 'direction' or agent.compte_id == utilisateur.id


def _peut_modifier(utilisateur, feuille):
    return feuille.statut in (Feuille.BROUILLON, Feuille.REJETEE) and _proprietaire(utilisateur, feuille.agent)


class MoiView(APIView):
    """GET /api/personnel/moi/ — l'agent relié au compte et ce que l'écran doit proposer"""

    def get(self, request):
        agent = Agent.objects.filter(compte=request.user).first()
        return Response({'agent': agent and agent.id, 'nom': agent and str(agent), 'equipe': agent.equipe.count() if agent else 0,
                         'gestion': request.user.role in GESTION, 'direction': request.user.role == 'direction'})


# ─── Agents et dossier ────────────────────────────────────────────────────────

def _ligne_agent(agent, jour, regl):
    contrat = next((c for c in agent.contrats.all() if c.debut <= jour and (c.fin is None or c.fin >= jour)), None)
    return {**AgentSerializer(agent).data, 'poste': contrat and contrat.poste, 'type_contrat': contrat and contrat.get_type_display(),
            'solde': calculs.solde(agent, jour, regl)['solde']}


class AgentListCreateView(generics.ListCreateAPIView):
    """GET (agents visibles, poste et solde de congés) / POST (Direction) /api/personnel/agents/"""
    serializer_class, permission_classes = AgentSerializer, [EcritureDirection]

    def get_queryset(self):
        return agents_visibles(self.request.user).select_related('superieur', 'compte').prefetch_related('contrats')

    def list(self, request, *args, **kwargs):
        regl, jour = calculs.reglage(), date.today()
        return Response([_ligne_agent(a, jour, regl) for a in self.get_queryset()])


class AgentDetailView(generics.RetrieveUpdateDestroyAPIView):
    """GET (fiche : Direction, Finances ou l'agent lui-même) / PATCH / DELETE (Direction) /api/personnel/agents/<id>/"""
    serializer_class, permission_classes = AgentSerializer, [EcritureDirection]

    def get_queryset(self):
        u = self.request.user
        return Agent.objects.all() if u.role in GESTION else Agent.objects.filter(compte=u)

    def retrieve(self, request, *args, **kwargs):
        a = self.get_object()
        return Response({**AgentSerializer(a).data, 'solde': calculs.solde(a, date.today(), calculs.reglage()),
                         'contrats': ContratSerializer(a.contrats.all(), many=True).data,
                         'pieces': PieceSerializer(a.pieces.all(), many=True, context={'request': request}).data,
                         'ajustements': AjustementSerializer(a.ajustements.all(), many=True).data,
                         'absences': AbsenceSerializer(a.absences.select_related('agent'), many=True).data,
                         'feuilles': FeuilleSerializer(a.feuilles.select_related('agent').prefetch_related('lignes'), many=True).data,
                         'equipe': [{'id': m.id, 'nom': str(m)} for m in a.equipe.all()]})

    def destroy(self, request, *args, **kwargs):
        try:
            return super().destroy(request, *args, **kwargs)
        except ProtectedError:
            return _erreur("Cet agent a des feuilles de temps ou des absences : renseignez sa date de sortie.")


class ContratCreateView(generics.CreateAPIView):
    serializer_class, permission_classes = ContratSerializer, [Dossier]


class ContratDetailView(generics.RetrieveUpdateDestroyAPIView):
    queryset, serializer_class, permission_classes = Contrat.objects.all(), ContratSerializer, [Dossier]


class PieceCreateView(generics.CreateAPIView):
    serializer_class, permission_classes = PieceSerializer, [Dossier]


class PieceDetailView(generics.RetrieveDestroyAPIView):
    queryset, serializer_class, permission_classes = Piece.objects.all(), PieceSerializer, [Dossier]


class AjustementCreateView(generics.CreateAPIView):
    serializer_class, permission_classes = AjustementSerializer, [Dossier]


class AjustementDetailView(generics.RetrieveUpdateDestroyAPIView):
    queryset, serializer_class, permission_classes = AjustementConge.objects.all(), AjustementSerializer, [Dossier]


# ─── Feuilles de temps ────────────────────────────────────────────────────────

class FeuilleListCreateView(generics.ListCreateAPIView):
    """GET /api/personnel/feuilles/?mois=AAAA-MM&agent=  ·  POST (ses propres feuilles, ou la Direction)"""
    serializer_class = FeuilleSerializer

    def get_queryset(self):
        feuilles = FeuilleTemps.objects.filter(agent__in=agents_visibles(self.request.user)).select_related('agent').prefetch_related('lignes')
        mois, agent = _mois(self.request.query_params.get('mois')), self.request.query_params.get('agent')
        if mois:
            feuilles = feuilles.filter(mois=mois)
        return feuilles.filter(agent_id=agent) if agent else feuilles

    def perform_create(self, serializer):
        if not _proprietaire(self.request.user, serializer.validated_data['agent']):
            raise PermissionDenied("Vous ne pouvez ouvrir que vos propres feuilles de temps.")
        serializer.save()


class FeuilleDetailView(generics.RetrieveDestroyAPIView):
    """GET (lignes, coût imputé pour Direction et Finances) / DELETE (tant qu'elle est modifiable)"""
    serializer_class = FeuilleSerializer

    def get_queryset(self):
        return FeuilleTemps.objects.filter(agent__in=agents_visibles(self.request.user)).select_related('agent__superieur')

    def retrieve(self, request, *args, **kwargs):
        f, u = self.get_object(), request.user
        regl, gestion = calculs.reglage(), u.role in GESTION
        lignes = [{**LigneTempsSerializer(l).data, 'cout': m if gestion else None} for l, m in calculs.imputation_feuille(f, regl)]
        return Response({**FeuilleSerializer(f).data, 'lignes': lignes, 'cout': calculs.cout_mensuel(f.agent, f.mois, regl) if gestion else None,
                         'taux_charges': float(regl.taux_charges) if gestion else None,
                         'peut_modifier': _peut_modifier(u, f), 'peut_decider': calculs.peut_decider(u, f.agent)})

    def perform_destroy(self, instance):
        if not _peut_modifier(self.request.user, instance):
            raise PermissionDenied("Seule une feuille en brouillon ou rejetée se supprime, par son agent ou la Direction.")
        instance.delete()


class FeuilleActionView(APIView):
    """POST /api/personnel/feuilles/<id>/<soumettre|valider|rejeter>/ {note}"""

    @transaction.atomic
    def post(self, request, pk, action):
        if action not in ('soumettre', 'valider', 'rejeter'):
            return Response({'detail': "Action inconnue."}, status=status.HTTP_404_NOT_FOUND)
        feuille = get_object_or_404(FeuilleTemps.objects.filter(agent__in=agents_visibles(request.user)).select_related('agent__superieur'), pk=pk)
        autorise = _proprietaire(request.user, feuille.agent) if action == 'soumettre' else calculs.peut_decider(request.user, feuille.agent)
        if not autorise:
            raise PermissionDenied("Seuls la Direction et le supérieur de l'agent décident, jamais l'agent lui-même."
                                   if action != 'soumettre' else "Seuls l'agent et la Direction soumettent cette feuille.")
        try:
            if action == 'soumettre':
                calculs.soumettre(feuille)
            else:
                calculs.decider_feuille(feuille, action, request.user, date.today(), request.data.get('note', ''))
        except ValueError as erreur:
            return _erreur(str(erreur))
        return Response(FeuilleSerializer(feuille).data)


class ProjetsView(APIView):
    """GET /api/personnel/projets/ — projets et activités proposés sur les feuilles (tout compte connecté, le terrain compris)"""

    def get(self, request):
        projets = Projet.objects.prefetch_related('activites').order_by('code')
        return Response([{'id': p.id, 'code': p.code, 'activites': [{'id': a.id, 'libelle': a.libelle} for a in p.activites.all()]}
                         for p in projets])


class LigneCreateView(generics.CreateAPIView):
    serializer_class = LigneTempsSerializer

    def perform_create(self, serializer):
        if not _proprietaire(self.request.user, serializer.validated_data['feuille'].agent):
            raise PermissionDenied("Cette feuille n'est pas la vôtre.")
        serializer.save()


class LigneDetailView(generics.RetrieveUpdateDestroyAPIView):
    serializer_class = LigneTempsSerializer

    def get_queryset(self):
        return LigneTemps.objects.filter(feuille__agent__in=agents_visibles(self.request.user)).select_related('feuille__agent')

    def perform_update(self, serializer):
        if not _peut_modifier(self.request.user, serializer.instance.feuille):
            raise PermissionDenied("Cette feuille ne se modifie plus, ou n'est pas la vôtre.")
        serializer.save(feuille=serializer.instance.feuille)

    def perform_destroy(self, instance):
        if not _peut_modifier(self.request.user, instance.feuille):
            raise PermissionDenied("Cette feuille ne se modifie plus, ou n'est pas la vôtre.")
        instance.delete()


# ─── Congés et absences ───────────────────────────────────────────────────────

class AbsenceListCreateView(generics.ListCreateAPIView):
    """GET /api/personnel/absences/?mois=AAAA-MM&agent= (avec le solde de congés de l'agent)  ·  POST (ses demandes, ou la Direction)"""
    serializer_class = AbsenceSerializer

    def get_queryset(self):
        absences = Absence.objects.filter(agent__in=agents_visibles(self.request.user)).select_related('agent')
        mois, agent = _mois(self.request.query_params.get('mois')), self.request.query_params.get('agent')
        if mois:
            absences = absences.filter(debut__lte=calculs.fin_de_mois(mois), fin__gte=mois)
        return absences.filter(agent_id=agent) if agent else absences

    def list(self, request, *args, **kwargs):
        regl, jour, soldes = calculs.reglage(), date.today(), {}
        lignes = []
        for a in self.get_queryset():
            if a.agent_id not in soldes:
                soldes[a.agent_id] = calculs.solde(a.agent, jour, regl)['solde']
            lignes.append({**AbsenceSerializer(a).data, 'solde': soldes[a.agent_id], 'peut_decider': calculs.peut_decider(request.user, a.agent)})
        return Response(lignes)

    def perform_create(self, serializer):
        if not _proprietaire(self.request.user, serializer.validated_data['agent']):
            raise PermissionDenied("Vous ne pouvez demander une absence que pour vous-même.")
        serializer.save()


class AbsenceActionView(APIView):
    """POST /api/personnel/absences/<id>/<valider|refuser|annuler>/ {note}"""

    @transaction.atomic
    def post(self, request, pk, action):
        if action not in ('valider', 'refuser', 'annuler'):
            return Response({'detail': "Action inconnue."}, status=status.HTTP_404_NOT_FOUND)
        absence = get_object_or_404(Absence.objects.filter(agent__in=agents_visibles(request.user)).select_related('agent__superieur'), pk=pk)
        autorise = _proprietaire(request.user, absence.agent) if action == 'annuler' else calculs.peut_decider(request.user, absence.agent)
        if not autorise:
            raise PermissionDenied("Seuls la Direction et le supérieur de l'agent décident, jamais l'agent lui-même."
                                   if action != 'annuler' else "Seuls l'agent et la Direction annulent cette demande.")
        try:
            calculs.decider_absence(absence, action, request.user, date.today(), request.data.get('note', ''))
        except ValueError as erreur:
            return _erreur(str(erreur))
        return Response(AbsenceSerializer(absence).data)


class CalendrierView(APIView):
    """GET /api/personnel/calendrier/?mois=AAAA-MM — absences validées du mois, pour toute l'équipe"""

    def get(self, request):
        mois = _mois(request.query_params.get('mois')) or date.today().replace(day=1)
        absences = Absence.objects.filter(statut=Absence.Statut.VALIDEE, debut__lte=calculs.fin_de_mois(mois), fin__gte=mois).select_related('agent')
        return Response([{'agent': a.agent_id, 'agent_nom': str(a.agent), 'debut': a.debut, 'fin': a.fin, 'jours': a.jours,
                          'type_libelle': 'Absence' if a.type == Absence.Type.MALADIE else a.get_type_display()}  # pas de donnée de santé ici
                         for a in absences.order_by('debut')])


# ─── Imputation et réglage ────────────────────────────────────────────────────

class ImputationView(APIView):
    """GET /api/personnel/imputation/?du=AAAA-MM&au=AAAA-MM — par défaut, de janvier au mois en cours"""
    permission_classes = [Dossier]

    def get(self, request):
        aujourd_hui = date.today()
        du = _mois(request.query_params.get('du')) or date(aujourd_hui.year, 1, 1)
        au = _mois(request.query_params.get('au')) or aujourd_hui.replace(day=1)
        if du > au:
            return _erreur("Le premier mois doit précéder le dernier.")
        return Response(calculs.imputation(du, au, calculs.reglage()))


class ReglageView(APIView):
    """GET / PUT /api/personnel/reglage/"""
    permission_classes = [Dossier]

    def get(self, request):
        return Response(ReglageSerializer(calculs.reglage()).data)

    def put(self, request):
        serializer = ReglageSerializer(calculs.reglage(), data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)
