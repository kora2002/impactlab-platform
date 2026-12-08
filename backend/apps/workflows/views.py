from datetime import date

from django.db import transaction
from django.db.models import ProtectedError, Q
from django.shortcuts import get_object_or_404
from rest_framework import generics, serializers, status
from rest_framework.permissions import SAFE_METHODS, BasePermission
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.ethique.regles import nom
from apps.users.models import Utilisateur

from . import regles
from .journal import Journalise, noter
from .models import Circuit, Delegation, Demande, Etape, Journal, Modele, Note, Procedure
from .serializers import (CircuitSerializer, DelegationSerializer, DemandeSerializer, EtapeSerializer, JournalSerializer,
                          ModeleSerializer, NoteSerializer, ProcedureSerializer, ValidationSerializer)

TOUS = tuple(Utilisateur.Role.values)
DIRECTION, PARAMETRAGE = ('direction',), ('direction', 'finances')


def droits(lecture, ecriture):
    class Droits(BasePermission):
        def has_permission(self, request, view):
            u = request.user
            return u.is_authenticated and u.role in (lecture if request.method in SAFE_METHODS else ecriture)
    return Droits


PARAMETRER = droits(TOUS, PARAMETRAGE)   # circuits, étapes, modèles : la DE et le RAF
PUBLIER = droits(TOUS, DIRECTION)        # notes, versions du manuel, délégations : la Direction
AUDITER = droits(DIRECTION, ())          # journal d'audit
PILOTER = droits(PARAMETRAGE, ())        # indicateurs de contrôle interne


def _erreur(message, code=status.HTTP_400_BAD_REQUEST):
    return Response({'detail': message}, status=code)


class ChoixView(APIView):
    """GET /api/workflows/choix/ — rôles et comptes actifs pour les formulaires"""
    permission_classes = [PILOTER]

    def get(self, request):
        comptes = Utilisateur.objects.filter(is_active=True).order_by('last_name', 'first_name')
        return Response({'roles': Utilisateur.Role.choices,
                         'comptes': [{'id': c.id, 'nom': nom(c), 'role': c.role} for c in comptes]})


# ─── Manuel : notes et versions des procédures (M20-01, M20-06) ───────────────

class NoteListCreateView(Journalise, generics.ListCreateAPIView):
    queryset, serializer_class, permission_classes, pagination_class = Note.objects.all(), NoteSerializer, [PUBLIER], None

    def champs_auteur(self):
        return {'saisie_par': self.request.user}


class ProcedureListCreateView(Journalise, generics.ListCreateAPIView):
    """GET /api/workflows/procedures/?code=  (toutes les versions)  ·  POST : publie une version (Direction)"""
    serializer_class, permission_classes, pagination_class = ProcedureSerializer, [PUBLIER], None

    def get_queryset(self):
        procedures = Procedure.objects.select_related('note').prefetch_related('modeles')
        code = self.request.query_params.get('code')
        return procedures.filter(code=code) if code else procedures

    def get_serializer_context(self):
        return {**super().get_serializer_context(), 'actuelles': regles.en_vigueur(Procedure.objects.all(), date.today())}

    def champs_auteur(self):
        return {'publiee_par': self.request.user}


class ProcedureDetailView(generics.RetrieveAPIView):
    """GET seul : une version publiée ne se modifie ni ne se supprime, une nouvelle version la remplace"""
    queryset, serializer_class = Procedure.objects.select_related('note').prefetch_related('modeles'), ProcedureSerializer


class AideView(APIView):
    """GET /api/workflows/aide/<code>/ — la version en vigueur d'une procédure, pour l'aide contextuelle des écrans"""

    def get(self, request, code):
        p = regles.procedure_applicable(code, date.today())
        if p is None:
            return _erreur("Aucune procédure publiée sous ce code.", status.HTTP_404_NOT_FOUND)
        return Response({**ProcedureSerializer(p).data, 'modeles': ModeleSerializer(p.modeles.all(), many=True).data})


# ─── Circuits, étapes, délégations (M20-02, M20-03) ───────────────────────────

class CircuitListCreateView(Journalise, generics.ListCreateAPIView):
    queryset, serializer_class = Circuit.objects.prefetch_related('etapes'), CircuitSerializer
    permission_classes, pagination_class = [PARAMETRER], None


class CircuitDetailView(Journalise, generics.RetrieveUpdateDestroyAPIView):
    queryset, serializer_class, permission_classes = Circuit.objects.prefetch_related('etapes'), CircuitSerializer, [PARAMETRER]

    def destroy(self, request, *args, **kwargs):
        try:
            return super().destroy(request, *args, **kwargs)
        except ProtectedError:
            return _erreur("Ce circuit a des demandes : désactivez-le plutôt.")


class EtapeCreateView(Journalise, generics.CreateAPIView):
    queryset, serializer_class, permission_classes = Etape.objects.all(), EtapeSerializer, [PARAMETRER]


class EtapeDetailView(Journalise, generics.RetrieveUpdateDestroyAPIView):
    queryset, serializer_class, permission_classes = Etape.objects.all(), EtapeSerializer, [PARAMETRER]


class DelegationListCreateView(Journalise, generics.ListCreateAPIView):
    queryset = Delegation.objects.select_related('titulaire', 'remplacant')
    serializer_class, permission_classes, pagination_class = DelegationSerializer, [PUBLIER], None

    def champs_auteur(self):
        return {'creee_par': self.request.user}


class DelegationDetailView(Journalise, generics.RetrieveDestroyAPIView):
    queryset, serializer_class, permission_classes = Delegation.objects.all(), DelegationSerializer, [PUBLIER]


# ─── Demandes du moteur ───────────────────────────────────────────────────────

def demandes_visibles(compte):
    """La Direction et les Finances voient tout ; les autres, leurs demandes et celles qui passent par leur rôle, comme
    rôle de l'étape ou comme rôle d'escalade."""
    demandes = Demande.objects.select_related('circuit', 'procedure', 'demandeur').prefetch_related('validations')
    if compte.role in PARAMETRAGE:
        return demandes
    jour = date.today()
    roles = {compte.role, *Delegation.objects.filter(remplacant=compte, debut__lte=jour, fin__gte=jour)
             .values_list('titulaire__role', flat=True)}
    return demandes.filter(Q(demandeur=compte) | Q(validations__role__in=roles) | Q(validations__role_escalade=compte.role)
                           | Q(validations__auteur=compte)).distinct()


def fiche_demande(d, compte):
    d = demandes_visibles(compte).get(pk=d.pk)  # étapes fraîches après une décision
    return {**DemandeSerializer(d).data, 'validations': ValidationSerializer(d.validations.all(), many=True).data,
            'peut_decider': regles.peut_decider(d, compte)}


class DemandeListCreateView(generics.ListCreateAPIView):
    """GET /api/workflows/demandes/?statut=  ·  POST {circuit, objet, montant, description}"""
    serializer_class, pagination_class = DemandeSerializer, None

    def get_queryset(self):
        demandes, statut = demandes_visibles(self.request.user), self.request.query_params.get('statut')
        return demandes.filter(statut=statut) if statut else demandes

    @transaction.atomic
    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        donnees = serializer.validated_data
        demande = regles.creer_demande(donnees['circuit'], request.user, donnees['objet'], donnees.get('montant', 0),
                                       donnees.get('description', ''))
        fiche = fiche_demande(demande, request.user)
        noter(request, demande, apres=fiche)
        return Response(fiche, status=status.HTTP_201_CREATED)


class DemandeDetailView(APIView):
    def get(self, request, pk):
        return Response(fiche_demande(get_object_or_404(demandes_visibles(request.user), pk=pk), request.user))


class DemandeDecisionView(APIView):
    """POST /api/workflows/demandes/<id>/approuver|rejeter/ {etape (ordre de l'étape visée), commentaire}"""

    @transaction.atomic
    def post(self, request, pk, decision):
        decision = {'approuver': regles.APPROUVEE, 'rejeter': regles.REJETEE}.get(decision)
        if decision is None:
            return _erreur("Action inconnue.", status.HTTP_404_NOT_FOUND)
        commentaire = serializers.CharField(allow_blank=True).run_validation(request.data.get('commentaire') or '')
        get_object_or_404(demandes_visibles(request.user), pk=pk)
        demande = Demande.objects.select_for_update().get(pk=pk)  # verrou sans DISTINCT, refusé par PostgreSQL
        avant = {'statut': demande.statut, 'etape': getattr(regles.en_cours(demande), 'libelle', None)}
        v = regles.decider(demande, request.user, decision, commentaire, request.data.get('etape'))
        noter(request, demande, avant, {'statut': demande.statut, 'validation': ValidationSerializer(v).data})
        return Response(fiche_demande(demande, request.user))


# ─── Modèles de documents (M20-07) ────────────────────────────────────────────

class ModeleListCreateView(Journalise, generics.ListCreateAPIView):
    queryset, serializer_class, permission_classes, pagination_class = Modele.objects.all(), ModeleSerializer, [PARAMETRER], None


class ModeleDetailView(Journalise, generics.RetrieveUpdateDestroyAPIView):
    """GET ?demande=<id> : le modèle et les valeurs déjà connues de la demande, pour le document pré-rempli"""
    queryset, serializer_class, permission_classes = Modele.objects.all(), ModeleSerializer, [PARAMETRER]

    def retrieve(self, request, *args, **kwargs):
        modele, demande = self.get_object(), request.query_params.get('demande')
        if demande and not demande.isdecimal():
            return _erreur("Le paramètre « demande » est le numéro d'une demande.")
        valeurs = regles.valeurs_demande(get_object_or_404(demandes_visibles(request.user), pk=demande)) if demande else {}
        return Response({**ModeleSerializer(modele).data, 'valeurs': valeurs})


# ─── Journal d'audit et indicateurs (M20-05, M20-08) ──────────────────────────

class JournalListView(generics.ListAPIView):
    """GET /api/workflows/journal/?compte=&chemin=&du=&au= — paginé ; aucune écriture possible"""
    serializer_class, permission_classes = JournalSerializer, [AUDITER]

    def get_queryset(self):
        lignes, p = Journal.objects.all(), self.request.query_params
        jour = serializers.DateField().to_internal_value  # date mal formée : 400
        filtres = {'compte_nom__icontains': p.get('compte'), 'chemin__icontains': p.get('chemin'),
                   'date__date__gte': p.get('du') and jour(p['du']), 'date__date__lte': p.get('au') and jour(p['au'])}
        return lignes.filter(**{cle: valeur for cle, valeur in filtres.items() if valeur})


class IndicateursView(APIView):
    """GET /api/workflows/indicateurs/ — délai moyen, rejets et dossiers bloqués par circuit du moteur"""
    permission_classes = [PILOTER]

    def get(self, request):
        circuits = Circuit.objects.filter(module='').prefetch_related('demandes__validations')
        return Response(regles.indicateurs(circuits))
