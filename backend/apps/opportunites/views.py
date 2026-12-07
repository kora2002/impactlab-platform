from datetime import date

from django.db import transaction
from django.shortcuts import get_object_or_404
from rest_framework import generics, status
from rest_framework.permissions import SAFE_METHODS, BasePermission
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.financements.models import Bailleur
from apps.planification.models import AxeStrategique
from apps.programmes.models import Programme
from apps.users.models import Utilisateur

from . import calculs
from .models import Avis, CritereGrille, Evenement, Note, Opportunite, Partenaire, Piece, Source, Tache
from .serializers import (AvisSerializer, CritereGrilleSerializer, EvenementSerializer, NoteSerializer, OpportuniteSerializer,
                          PartenaireSerializer, PieceSerializer, ReglageSerializer, SourceSerializer, TacheSerializer)

PILOTAGE = ('direction', 'responsable', 'merl', 'finances')
SAISIE = ('direction', 'responsable')
S = Opportunite.Statut


def droits(ecriture):
    """Lecture : le pilotage ; écriture : les rôles donnés."""
    class Droits(BasePermission):
        def has_permission(self, request, view):
            return request.user.is_authenticated and request.user.role in (PILOTAGE if request.method in SAFE_METHODS else ecriture)
    return Droits


AVISER, SAISIR, DIRIGER, PIECES = droits(PILOTAGE), droits(SAISIE), droits(('direction',)), droits(('direction', 'finances', 'responsable'))


def _erreur(message, code=status.HTTP_400_BAD_REQUEST):
    return Response({'detail': message}, status=code)


# ─── Réglages ─────────────────────────────────────────────────────────────────

class ReglageView(APIView):
    """GET / PUT /api/opportunites/reglage/ — seuil conseillé pour un Go"""
    permission_classes = [DIRIGER]

    def get(self, request):
        return Response(ReglageSerializer(calculs.reglage()).data)

    def put(self, request):
        serializer = ReglageSerializer(calculs.reglage(), data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)


class CritereListCreateView(generics.ListCreateAPIView):
    serializer_class, permission_classes = CritereGrilleSerializer, [DIRIGER]

    def get_queryset(self):
        return calculs.criteres_grille()


class CritereDetailView(generics.RetrieveUpdateDestroyAPIView):
    queryset, serializer_class, permission_classes = CritereGrille.objects.all(), CritereGrilleSerializer, [DIRIGER]


class SourceListCreateView(generics.ListCreateAPIView):
    queryset, serializer_class, permission_classes = Source.objects.select_related('bailleur'), SourceSerializer, [DIRIGER]


class SourceDetailView(generics.RetrieveUpdateDestroyAPIView):
    queryset, serializer_class, permission_classes = Source.objects.select_related('bailleur'), SourceSerializer, [DIRIGER]


class ChoixView(APIView):
    """GET /api/opportunites/choix/ — bailleurs, programmes, sources, axes du plan en vigueur, comptes"""
    permission_classes = [AVISER]

    def get(self, request):
        plan = calculs.plan_en_vigueur()
        axes = AxeStrategique.objects.filter(objectif__plan=plan) if plan else []
        comptes = Utilisateur.objects.filter(is_active=True, role__in=PILOTAGE).order_by('last_name', 'first_name')
        return Response({'bailleurs': [{'id': b.id, 'nom': b.nom} for b in Bailleur.objects.order_by('nom')],
                         'programmes': [{'id': p.id, 'nom': p.nom} for p in Programme.objects.order_by('nom')],
                         'sources': [{'id': s.id, 'nom': s.nom} for s in Source.objects.all()],
                         'axes': [{'id': a.id, 'nom': f"Axe {a.numero} — {a.libelle}"} for a in axes],
                         'comptes': [{'id': c.id, 'nom': c.get_full_name() or c.username} for c in comptes]})


# ─── Opportunités ─────────────────────────────────────────────────────────────

def _opportunites():
    return Opportunite.objects.select_related('bailleur', 'source', 'axe', 'programme', 'responsable', 'decide_par', 'proposition')


def fiche(o, request):
    jour, notes, taches = date.today(), list(o.notes.all()), list(o.taches.select_related('assignee'))
    return {**OpportuniteSerializer(o, context={'request': request}).data,  # liens de fichiers absolus
            'notes': NoteSerializer(notes, many=True).data, 'score': calculs.score(notes), 'seuil_go': calculs.reglage().seuil_go,
            'avis': AvisSerializer(o.avis.select_related('auteur'), many=True).data,
            'taches': TacheSerializer(taches, many=True).data,
            'partenaires': PartenaireSerializer(o.partenaires.all(), many=True).data,
            'evenements': EvenementSerializer(o.evenements.select_related('auteur'), many=True).data,
            'alertes': calculs.alertes(o, jour, taches), 'sollicite': calculs.sollicite(o)}


def _ligne(o, jour):
    return {**OpportuniteSerializer(o).data, 'score': calculs.score(list(o.notes.all())),
            'alertes': calculs.alertes(o, jour, list(o.taches.all())), 'sollicite': calculs.sollicite(o)}


class OpportuniteListCreateView(generics.ListCreateAPIView):
    """GET /api/opportunites/opportunites/?statut=  ·  POST (axe proposé d'office, grille copiée)"""
    serializer_class, permission_classes = OpportuniteSerializer, [SAISIR]

    def get_queryset(self):
        statut = self.request.query_params.get('statut')
        return _opportunites().filter(statut=statut) if statut else _opportunites()

    def list(self, request, *args, **kwargs):
        jour = date.today()
        opportunites = self.get_queryset().prefetch_related('notes', 'taches', 'proposition__lignes')
        return Response([_ligne(o, jour) for o in opportunites])

    @transaction.atomic
    def perform_create(self, serializer):
        donnees = serializer.validated_data
        axe = donnees.get('axe') or calculs.axe_suggere(donnees['intitule'], donnees.get('theme', ''))
        calculs.initialiser(serializer.save(axe=axe))


class OpportuniteDetailView(generics.RetrieveUpdateDestroyAPIView):
    """GET (fiche complète) / PATCH / DELETE (en veille) /api/opportunites/opportunites/<id>/"""
    queryset, serializer_class, permission_classes = _opportunites(), OpportuniteSerializer, [SAISIR]

    def retrieve(self, request, *args, **kwargs):
        return Response(fiche(self.get_object(), request))

    def update(self, request, *args, **kwargs):
        super().update(request, *args, **kwargs)
        return Response(fiche(self.get_object(), request))

    def destroy(self, request, *args, **kwargs):
        if self.get_object().statut != S.VEILLE:
            return _erreur("Seule une opportunité en veille se supprime ; sinon, abandonnez-la.")
        return super().destroy(request, *args, **kwargs)


class OpportuniteActionView(APIView):
    """POST /api/opportunites/opportunites/<id>/<action>/ — circuit Go / No-Go et suivi sans proposition liée (M30-03, M30-07)"""
    permission_classes = [SAISIR]

    @transaction.atomic
    def post(self, request, pk, action):
        o = get_object_or_404(_opportunites().select_for_update(of=('self',)), pk=pk)
        jour, commentaire = date.today(), (request.data.get('commentaire') or '').strip()
        if action != 'transmettre' and request.user.role != 'direction':
            return _erreur("Cette décision revient à la Direction.", status.HTTP_403_FORBIDDEN)
        if action == 'transmettre':
            if o.statut != S.VEILLE:
                return _erreur("Seule une opportunité en veille se transmet.")
            if calculs.score(list(o.notes.all())) is None:
                return _erreur("Notez tous les critères de la grille avant de transmettre à la DE.")
            o.statut = S.DE
        elif action in ('go', 'no_go', 'renvoyer'):
            if o.statut != S.DE:
                return _erreur("L'opportunité n'attend pas la décision de la DE.")
            if action == 'renvoyer':
                if not commentaire:
                    return _erreur("Dites pourquoi l'opportunité revient en veille.")
                Avis.objects.create(opportunite=o, auteur=request.user, avis=Avis.Valeur.RESERVE, commentaire=f"Renvoyée en veille : {commentaire}")
                o.statut = S.VEILLE
            elif action == 'no_go':
                if not commentaire:
                    return _erreur("Le motif du No-Go est obligatoire.")
                o.statut = S.NO_GO
            else:
                if not o.programme_id:
                    return _erreur("Choisissez le programme qui portera la réponse avant le Go.")
                if o.date_limite < jour:
                    return _erreur("La date de dépôt est passée.")
                calculs.go(o, request.user, jour)
                o.statut = S.GO
            if action != 'renvoyer':
                o.date_decision, o.decide_par, o.motif_decision = jour, request.user, commentaire
        elif action in ('soumettre', 'retenir', 'rejeter', 'abandonner'):
            if o.proposition_id:
                return _erreur(f"La suite se gère dans la proposition {o.proposition.reference} : l'opportunité suit.")
            if action == 'abandonner':
                if o.statut not in calculs.ACTIVES:
                    return _erreur("Une opportunité décidée ou soumise ne s'abandonne plus.")
                o.statut = S.ABANDONNEE
            elif action == 'soumettre':
                if o.statut != S.GO:
                    return _erreur("Seule une opportunité en Go se soumet.")
                o.statut, o.date_soumission = S.SOUMISE, jour
            elif o.statut != S.SOUMISE:
                return _erreur("Le résultat ne se saisit qu'après la soumission.")
            elif action == 'retenir':
                try:
                    montant = int(request.data.get('montant_obtenu') or 0)
                except (TypeError, ValueError):
                    montant = 0
                if montant <= 0:
                    return _erreur("Indiquez le montant obtenu.")
                o.statut, o.montant_obtenu = S.RETENUE, montant
            else:
                lecons = (request.data.get('lecons') or '').strip()
                if not lecons:
                    return _erreur("Les leçons apprises sont obligatoires.")
                o.statut, o.lecons = S.REJETEE, lecons
                o.debriefing = (request.data.get('debriefing') or '').strip() or o.debriefing
        else:
            return _erreur("Action inconnue.", status.HTTP_404_NOT_FOUND)
        o.save()
        return Response(fiche(o, request))


# ─── Grille, avis, rétroplanning, consortium, suivi ───────────────────────────

class NoteDetailView(generics.UpdateAPIView):
    queryset, serializer_class, permission_classes = Note.objects.select_related('opportunite'), NoteSerializer, [SAISIR]


class AvisCreateView(generics.CreateAPIView):
    queryset, serializer_class, permission_classes = Avis.objects.all(), AvisSerializer, [AVISER]

    def perform_create(self, serializer):
        serializer.save(auteur=self.request.user)


class TacheCreateView(generics.CreateAPIView):
    queryset, serializer_class, permission_classes = Tache.objects.all(), TacheSerializer, [SAISIR]


class TacheDetailView(generics.RetrieveUpdateDestroyAPIView):
    queryset, serializer_class, permission_classes = Tache.objects.select_related('assignee'), TacheSerializer, [SAISIR]


class PartenaireCreateView(generics.CreateAPIView):
    queryset, serializer_class, permission_classes = Partenaire.objects.all(), PartenaireSerializer, [SAISIR]


class PartenaireDetailView(generics.RetrieveUpdateDestroyAPIView):
    queryset, serializer_class, permission_classes = Partenaire.objects.all(), PartenaireSerializer, [SAISIR]


class EvenementCreateView(generics.CreateAPIView):
    queryset, serializer_class, permission_classes = Evenement.objects.all(), EvenementSerializer, [SAISIR]

    def perform_create(self, serializer):
        serializer.save(auteur=self.request.user)


class EvenementDetailView(generics.RetrieveDestroyAPIView):
    queryset, serializer_class, permission_classes = Evenement.objects.select_related('auteur'), EvenementSerializer, [SAISIR]


# ─── Pièces administratives, alertes, pipeline ────────────────────────────────

class PieceListCreateView(generics.ListCreateAPIView):
    """GET (avec l'alerte d'expiration de chaque pièce) / POST /api/opportunites/pieces/"""
    queryset, serializer_class, permission_classes = Piece.objects.all(), PieceSerializer, [PIECES]

    def list(self, request, *args, **kwargs):
        jour = date.today()
        return Response([{**self.get_serializer(p).data, 'alerte': calculs.alerte_piece(p, jour)} for p in self.get_queryset()])


class PieceDetailView(generics.RetrieveUpdateDestroyAPIView):
    queryset, serializer_class, permission_classes = Piece.objects.all(), PieceSerializer, [PIECES]


class AlertesView(APIView):
    """GET /api/opportunites/alertes/ — dépôts proches, tâches en retard, pièces expirées ou bientôt expirées"""
    permission_classes = [AVISER]

    def get(self, request):
        jour = date.today()
        opportunites = [{'id': o.id, 'reference': o.reference, 'intitule': o.intitule, 'alertes': a}
                        for o in _opportunites().filter(statut__in=calculs.ACTIVES).prefetch_related('taches')
                        if (a := calculs.alertes(o, jour, list(o.taches.all())))]
        pieces = [{'id': p.id, 'libelle': p.libelle, 'alerte': a} for p in Piece.objects.all() if (a := calculs.alerte_piece(p, jour))]
        return Response({'opportunites': opportunites, 'pieces': pieces})


class PipelineView(APIView):
    """GET /api/opportunites/pipeline/?annee= — mobilisation des ressources de l'année (M30-08)"""
    permission_classes = [AVISER]

    def get(self, request):
        try:
            annee = int(request.query_params.get('annee') or date.today().year)
        except ValueError:
            return _erreur("Année invalide.")
        return Response(calculs.pipeline(annee))
