from django.db.models import ProtectedError
from django.shortcuts import get_object_or_404
from rest_framework import generics, status
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.projets.models import Projet
from apps.users.permissions import LecturePilotageEcritureFinances

from . import regles
from .models import LigneBudgetaire, Requisition
from .serializers import LigneBudgetaireSerializer, RequisitionSerializer, fiche

VOIENT_TOUT = ['direction', 'finances']


def requisitions_visibles(utilisateur):
    """La direction et les finances voient toutes les demandes, les autres leurs propres demandes."""
    requisitions = Requisition.objects.select_related('projet', 'activite', 'demandeur')
    return requisitions if utilisateur.role in VOIENT_TOUT else requisitions.filter(demandeur=utilisateur)


class ProjetsView(APIView):
    """GET /api/decaissements/projets/ : projets et activités où imputer une demande (tout utilisateur connecté)."""
    permission_classes = [IsAuthenticated]

    def get(self, request):
        projets = Projet.objects.prefetch_related('activites').order_by('code')
        return Response([{'id': projet.id, 'libelle': f"{projet.code} {projet.intitule}",
                          'activites': [{'id': a.id, 'libelle': a.libelle} for a in projet.activites.all()]}
                         for projet in projets])


# ─── Lignes budgétaires ───────────────────────────────────────────────────────

class LigneListCreateView(generics.ListCreateAPIView):
    """GET /api/decaissements/lignes/?projet=<id>  ·  POST"""
    serializer_class, permission_classes = LigneBudgetaireSerializer, [LecturePilotageEcritureFinances]

    def get_queryset(self):
        lignes = LigneBudgetaire.objects.all()
        projet = self.request.query_params.get('projet')
        return lignes.filter(projet_id=projet) if projet else lignes


class LigneDetailView(generics.RetrieveUpdateDestroyAPIView):
    serializer_class, permission_classes = LigneBudgetaireSerializer, [LecturePilotageEcritureFinances]
    queryset = LigneBudgetaire.objects.all()

    def destroy(self, request, *args, **kwargs):
        try:
            return super().destroy(request, *args, **kwargs)
        except ProtectedError:
            return Response({'detail': "Des demandes sont imputées sur cette ligne : elle ne peut pas être supprimée."},
                            status=status.HTTP_400_BAD_REQUEST)


# ─── Réquisitions ─────────────────────────────────────────────────────────────

class RequisitionListCreateView(generics.ListCreateAPIView):
    """GET /api/decaissements/requisitions/?statut=  ·  POST (toute personne connectée)"""
    serializer_class, permission_classes = RequisitionSerializer, [IsAuthenticated]

    def list(self, request, *args, **kwargs):
        requisitions = requisitions_visibles(request.user).prefetch_related('besoins')
        if request.query_params.get('statut'):
            requisitions = requisitions.filter(statut=request.query_params['statut'])
        return Response([{
            'id': r.id, 'reference': r.reference, 'objet': r.objet, 'statut': r.statut,
            'statut_libelle': r.get_statut_display(), 'projet_libelle': f"{r.projet.code} {r.projet.intitule}",
            'demandeur_nom': r.demandeur.get_full_name() or r.demandeur.username,
            'total': regles.montant_total(r.besoins.all()), 'created_at': r.created_at,
        } for r in requisitions])

    def perform_create(self, serializer):
        serializer.save(demandeur=self.request.user)

    def create(self, request, *args, **kwargs):
        reponse = super().create(request, *args, **kwargs)
        reponse.data = fiche(Requisition.objects.get(pk=reponse.data['id']), request.user)
        return reponse


class RequisitionDetailView(generics.RetrieveUpdateDestroyAPIView):
    """GET (fiche)  ·  PATCH et DELETE : le demandeur, au brouillon seulement."""
    serializer_class, permission_classes = RequisitionSerializer, [IsAuthenticated]

    def get_queryset(self):
        return requisitions_visibles(self.request.user)

    def retrieve(self, request, *args, **kwargs):
        return Response(fiche(self.get_object(), request.user))

    def _exiger_brouillon(self, requisition, action):
        if action not in regles.actions_permises(requisition, self.request.user):
            raise ValidationError("Seul le demandeur peut changer sa demande, et seulement tant qu'elle est au brouillon.")

    def perform_update(self, serializer):
        self._exiger_brouillon(serializer.instance, 'modifier')
        serializer.save()

    def update(self, request, *args, **kwargs):
        super().update(request, *args, **kwargs)
        return Response(fiche(self.get_object(), request.user))

    def perform_destroy(self, requisition):
        self._exiger_brouillon(requisition, 'supprimer')
        requisition.delete()


class RequisitionActionView(APIView):
    """POST /api/decaissements/requisitions/<id>/<action>/ : soumettre, verifier, approuver, renvoyer, rejeter."""
    permission_classes = [IsAuthenticated]

    def post(self, request, pk, action):
        if action not in regles.ACTIONS:
            return Response({'detail': "Action inconnue."}, status=status.HTTP_404_NOT_FOUND)
        requisition = get_object_or_404(requisitions_visibles(request.user), pk=pk)
        arguments = {'commentaire': request.data.get('commentaire', '')} if action != 'soumettre' else {}
        if action == 'verifier':
            arguments['imputations'] = request.data.get('imputations') or []
        regles.ACTIONS[action](requisition, request.user, **arguments)
        requisition.refresh_from_db()
        return Response(fiche(requisition, request.user))
