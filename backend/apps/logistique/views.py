"""API du module Logistique, missions, courrier et archives (M19) : /api/logistique/."""
import os

from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import Max, ProtectedError, Q
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import generics, status
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.permissions import SAFE_METHODS, BasePermission, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.comptabilite.views_operations import MissionSerializer
from apps.decaissements.models import numero_suivant

from . import regles
from .models import Archive, Bareme, Immobilisation, Ressource, Reservation, Rubrique, Version, Visite
from .serializers import (ArchiveSerializer, ArticleSerializer, BaremeSerializer, CourrierSerializer, DemandeMissionSerializer,
                          ImmobilisationSerializer, MouvementSerializer, RessourceSerializer, ReservationSerializer,
                          RubriqueSerializer, VisiteSerializer, verifier_fichier)

TOUS = ('direction', 'responsable', 'merl', 'finances', 'terrain')


def droits(lecture, ecriture):
    class Droits(BasePermission):
        def has_permission(self, request, view):
            return request.user.is_authenticated and request.user.role in (lecture if request.method in SAFE_METHODS else ecriture)
    return Droits


SECRETARIAT = droits(regles.SECRETARIAT, regles.SECRETARIAT)
REFERENTIEL = droits(TOUS, regles.SECRETARIAT)               # barème, plan de classement, ressources : lus par tous
INVENTAIRE = droits(regles.ENCADREMENT, regles.SECRETARIAT)  # stocks et immobilisations


def _erreur(message, code=status.HTTP_400_BAD_REQUEST):
    return Response({'detail': message}, status=code)


def servir(fichier):
    """Fichier du stockage privé, remis seulement après le contrôle des droits de la vue."""
    if not fichier:
        raise Http404
    return FileResponse(fichier.open('rb'), as_attachment=True, filename=os.path.basename(fichier.name))


class ComptesView(APIView):
    """GET /api/logistique/comptes/ — comptes actifs, pour l'imputation du courrier et l'affectation des biens"""
    permission_classes = [SECRETARIAT]

    def get(self, request):
        comptes = get_user_model().objects.filter(is_active=True).order_by('last_name', 'first_name', 'username')
        return Response([{'id': c.id, 'nom': regles.nom(c)} for c in comptes])


# ─── Courrier (M19-01) et visites (M19-02) ────────────────────────────────────

class CourrierListCreateView(generics.ListCreateAPIView):
    """GET /api/logistique/courriers/?annee=&sens=&statut=&q=  ·  POST (secrétariat ; multipart avec la numérisation)"""
    serializer_class, permission_classes = CourrierSerializer, [IsAuthenticated]

    def get_queryset(self):
        courriers, p = regles.courriers_visibles(self.request.user), self.request.query_params
        if p.get('annee', '').isdigit():
            courriers = courriers.filter(numero__contains=f"-{p['annee']}-")  # l'année de la numérotation
        for champ in ('sens', 'statut'):
            if p.get(champ):
                courriers = courriers.filter(**{champ: p[champ]})
        for mot in p.get('q', '').split():
            courriers = courriers.filter(Q(numero__icontains=mot) | Q(objet__icontains=mot) | Q(correspondant__icontains=mot)
                                         | Q(reference__icontains=mot))
        return courriers

    def perform_create(self, serializer):
        if not regles.du_secretariat(self.request.user):
            raise PermissionDenied("L'enregistrement du courrier revient au secrétariat.")
        regles.enregistrer(serializer, self.request.user)


class CourrierDetailView(generics.RetrieveUpdateAPIView):
    """GET / PATCH /api/logistique/courriers/<id>/ — un courrier ne se supprime pas : son numéro reste au registre"""
    serializer_class, permission_classes = CourrierSerializer, [IsAuthenticated]

    def get_queryset(self):
        return regles.courriers_visibles(self.request.user)

    def retrieve(self, request, *args, **kwargs):
        courrier = self.get_object()
        return Response({**self.get_serializer(courrier).data,
                         'reponses': [{'id': r.id, 'numero': r.numero, 'date': r.date} for r in courrier.reponses.all()]})

    @transaction.atomic
    def perform_update(self, serializer):
        if not regles.du_secretariat(self.request.user):
            raise PermissionDenied("La fiche d'un courrier se corrige au secrétariat.")
        if serializer.validated_data.get('fichier'):
            serializer.instance.fichier.delete(save=False)
        regles.repondre(serializer.save(), self.request.user)


class CourrierActionView(APIView):
    """POST /api/logistique/courriers/<id>/imputer|traiter/"""
    permission_classes = [IsAuthenticated]

    def post(self, request, pk, action):
        if action not in regles.ACTIONS_COURRIER:
            return _erreur("Action inconnue.", status.HTTP_404_NOT_FOUND)
        courrier = get_object_or_404(regles.courriers_visibles(request.user), pk=pk)
        message = regles.ACTIONS_COURRIER[action](courrier, request.user, request.data)
        return Response({**CourrierSerializer(courrier).data, 'message': message})


class CourrierFichierView(APIView):
    """GET /api/logistique/courriers/<id>/fichier/ — courrier numérisé"""
    permission_classes = [IsAuthenticated]

    def get(self, request, pk):
        return servir(get_object_or_404(regles.courriers_visibles(request.user), pk=pk).fichier)


class VisiteListCreateView(generics.ListCreateAPIView):
    queryset, serializer_class, permission_classes = Visite.objects.select_related('saisi_par'), VisiteSerializer, [SECRETARIAT]

    def perform_create(self, serializer):
        serializer.save(saisi_par=self.request.user)


class VisiteDetailView(generics.RetrieveUpdateDestroyAPIView):
    queryset, serializer_class, permission_classes = Visite.objects.select_related('saisi_par'), VisiteSerializer, [SECRETARIAT]


# ─── Archives (M19-03) ────────────────────────────────────────────────────────

class RubriqueListCreateView(generics.ListCreateAPIView):
    queryset, serializer_class, permission_classes = Rubrique.objects.all(), RubriqueSerializer, [REFERENTIEL]


class RubriqueDetailView(generics.RetrieveUpdateDestroyAPIView):
    queryset, serializer_class, permission_classes = Rubrique.objects.all(), RubriqueSerializer, [REFERENTIEL]

    def destroy(self, request, *args, **kwargs):
        try:
            return super().destroy(request, *args, **kwargs)
        except ProtectedError:
            return _erreur("Cette rubrique classe des archives : reclassez-les d'abord.")


class ArchiveListCreateView(generics.ListCreateAPIView):
    """GET /api/logistique/archives/?q=&rubrique=&echues=1  ·  POST (multipart : métadonnées et premier fichier)"""
    serializer_class, permission_classes = ArchiveSerializer, [IsAuthenticated]

    def get_queryset(self):
        p = self.request.query_params
        archives = regles.rechercher(regles.archives_visibles(self.request.user), p.get('q'))
        return archives.filter(rubrique_id=p['rubrique']) if p.get('rubrique', '').isdigit() else archives

    def list(self, request, *args, **kwargs):
        if request.query_params.get('echues'):  # échéance calculée par archive : liste complète, sans pagination
            return Response(self.get_serializer([a for a in self.get_queryset() if regles.eliminable(a)], many=True).data)
        return super().list(request, *args, **kwargs)

    @transaction.atomic
    def perform_create(self, serializer):
        fichier, commentaire = serializer.validated_data.pop('fichier'), serializer.validated_data.pop('commentaire', '')
        archive = serializer.save(depose_par=self.request.user, texte=regles.extraire_texte(fichier))
        Version.objects.create(archive=archive, numero=1, fichier=fichier, commentaire=commentaire or "Version initiale",
                               deposee_par=self.request.user)


class ArchiveDetailView(generics.RetrieveUpdateDestroyAPIView):
    """GET / PATCH (déposant ou secrétariat) / DELETE (Direction, conservation échue) /api/logistique/archives/<id>/"""
    serializer_class, permission_classes = ArchiveSerializer, [IsAuthenticated]

    def get_queryset(self):
        return regles.archives_visibles(self.request.user)

    def perform_update(self, serializer):
        if not regles.peut_modifier(serializer.instance, self.request.user):
            raise PermissionDenied("Seuls le déposant et le secrétariat modifient cette fiche.")
        serializer.validated_data.pop('fichier', None)  # un nouveau fichier passe par une nouvelle version
        serializer.validated_data.pop('commentaire', None)
        serializer.save()

    def perform_destroy(self, archive):
        if self.request.user.role != 'direction':
            raise PermissionDenied("L'élimination d'une archive revient à la Direction.")
        if not regles.eliminable(archive):
            raise ValidationError("Cette rubrique prévoit la conservation définitive." if archive.rubrique.sort_final == 'conserver'
                                  else f"Le document se conserve jusqu'au {regles.fin_conservation(archive):%d/%m/%Y}.")
        for version in archive.versions.all():
            version.fichier.delete(save=False)
        archive.delete()


class VersionCreateView(APIView):
    """POST /api/logistique/archives/<id>/versions/ — nouvelle version (multipart : fichier, commentaire)"""
    permission_classes = [IsAuthenticated]

    @transaction.atomic
    def post(self, request, pk):
        archive = get_object_or_404(regles.archives_visibles(request.user), pk=pk)
        if not regles.peut_modifier(archive, request.user):
            return _erreur("Seuls le déposant et le secrétariat versionnent ce document.", status.HTTP_403_FORBIDDEN)
        fichier = verifier_fichier(request.FILES.get('fichier'))
        if not fichier:
            return _erreur("Joignez le fichier de la nouvelle version.")
        Archive.objects.select_for_update().get(pk=pk)  # deux dépôts simultanés ne prennent pas le même numéro
        numero = (archive.versions.aggregate(n=Max('numero'))['n'] or 0) + 1
        Version.objects.create(archive=archive, numero=numero, fichier=fichier, deposee_par=request.user,
                               commentaire=str(request.data.get('commentaire') or '')[:300])
        archive.texte = regles.extraire_texte(fichier)
        archive.save(update_fields=['texte'])
        archive = regles.archives_visibles(request.user).get(pk=pk)
        return Response(ArchiveSerializer(archive).data, status=status.HTTP_201_CREATED)


class VersionFichierView(APIView):
    """GET /api/logistique/versions/<id>/fichier/"""
    permission_classes = [IsAuthenticated]

    def get(self, request, pk):
        visibles = regles.archives_visibles(request.user).values('pk')
        return servir(get_object_or_404(Version, pk=pk, archive__in=visibles).fichier)


# ─── Missions (M19-06) ────────────────────────────────────────────────────────

def _mission(m, request):
    """La mission de la comptabilité, avec ses frais au barème et son visa d'accueil quand elle en a."""
    fm = getattr(m, 'frais', None)
    frais = fm and {**regles.frais_de(fm), 'zone': fm.zone, 'indemnite_jour': fm.indemnite_jour,
                    'hebergement_nuit': fm.hebergement_nuit, 'structure_accueil': fm.structure_accueil,
                    'visa_nom': fm.visa_nom, 'visa_date': fm.visa_date, 'visa_observations': fm.visa_observations,
                    'visa_fichier': bool(fm.visa_fichier), 'visa_extension': os.path.splitext(fm.visa_fichier.name)[1],
                    'visa_par_nom': regles.nom(fm.visa_par)}
    return {**MissionSerializer(m, context={'request': request}).data, 'frais': frais}


class BaremeListCreateView(generics.ListCreateAPIView):
    queryset, serializer_class, permission_classes = Bareme.objects.all(), BaremeSerializer, [REFERENTIEL]


class BaremeDetailView(generics.RetrieveUpdateDestroyAPIView):
    queryset, serializer_class, permission_classes = Bareme.objects.all(), BaremeSerializer, [REFERENTIEL]


class MissionListCreateView(APIView):
    """GET /api/logistique/missions/ — missions visibles et leurs frais  ·  POST — demande avec les frais au barème"""
    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response([_mission(m, request) for m in regles.missions_visibles(request.user)])

    def post(self, request):
        demande = DemandeMissionSerializer(data=request.data)
        demande.is_valid(raise_exception=True)
        mission = MissionSerializer(data=request.data, context={'request': request})
        mission.is_valid(raise_exception=True)
        m = regles.demander_mission(mission, demande.validated_data['bareme'], demande.validated_data, request.user)
        return Response(_mission(regles.missions_visibles(request.user).get(pk=m.pk), request), status=status.HTTP_201_CREATED)


class MissionDetailView(APIView):
    """GET /api/logistique/missions/<id>/ — ordre de mission"""
    permission_classes = [IsAuthenticated]

    def get(self, request, pk):
        m = get_object_or_404(regles.missions_visibles(request.user), pk=pk)
        return Response({**_mission(m, request), 'fonction': regles.fonction(m.missionnaire)})


class MissionVisaView(APIView):
    """POST /api/logistique/missions/<id>/visa/ (multipart)  ·  GET — scan du visa"""
    permission_classes = [IsAuthenticated]

    def _frais(self, request, pk):
        fm = getattr(get_object_or_404(regles.missions_visibles(request.user), pk=pk), 'frais', None)
        if not fm:
            raise ValidationError("Mission saisie sans barème : son ordre de mission et son visa ne sont pas suivis ici.")
        return fm

    def get(self, request, pk):
        return servir(self._frais(request, pk).visa_fichier)

    def post(self, request, pk):
        fm = self._frais(request, pk)
        regles.viser(fm, request.user, request.data, verifier_fichier(request.FILES.get('fichier')))
        return MissionDetailView().get(request, pk)


# ─── Stocks (M19-04) et immobilisations (M19-05) ──────────────────────────────

class ArticleListCreateView(generics.ListCreateAPIView):
    serializer_class, permission_classes = ArticleSerializer, [INVENTAIRE]

    def get_queryset(self):
        return regles.articles()


class ArticleDetailView(generics.RetrieveUpdateDestroyAPIView):
    """GET (fiche de stock et mouvements) / PATCH / DELETE (sans mouvement) /api/logistique/articles/<id>/"""
    serializer_class, permission_classes = ArticleSerializer, [INVENTAIRE]

    def get_queryset(self):
        return regles.articles()

    def retrieve(self, request, *args, **kwargs):
        article = self.get_object()
        mouvements = article.mouvements.select_related('auteur')
        return Response({**self.get_serializer(article).data, 'mouvements': MouvementSerializer(mouvements, many=True).data})

    def destroy(self, request, *args, **kwargs):
        try:
            return super().destroy(request, *args, **kwargs)
        except ProtectedError:
            return _erreur("Cette fiche a des mouvements : elle reste au registre.")


class MouvementCreateView(generics.CreateAPIView):
    """POST /api/logistique/mouvements/ — entrée, ou sortie avec son bon de sortie"""
    serializer_class, permission_classes = MouvementSerializer, [SECRETARIAT]

    def perform_create(self, serializer):
        regles.mouvementer(serializer, self.request.user)


class ImmobilisationListCreateView(generics.ListCreateAPIView):
    queryset, serializer_class = Immobilisation.objects.select_related('affecte_a'), ImmobilisationSerializer
    permission_classes = [INVENTAIRE]

    def perform_create(self, serializer):
        serializer.save(code=numero_suivant(Immobilisation, 'code', 'IM'))


class ImmobilisationDetailView(generics.RetrieveUpdateDestroyAPIView):
    queryset, serializer_class = Immobilisation.objects.select_related('affecte_a'), ImmobilisationSerializer
    permission_classes = [INVENTAIRE]


# ─── Parc automobile, salles et équipements (M19-07) ──────────────────────────

class RessourceListCreateView(generics.ListCreateAPIView):
    queryset, serializer_class, permission_classes = Ressource.objects.all(), RessourceSerializer, [REFERENTIEL]


class RessourceDetailView(generics.RetrieveUpdateDestroyAPIView):
    queryset, serializer_class, permission_classes = Ressource.objects.all(), RessourceSerializer, [REFERENTIEL]


class ReservationListCreateView(generics.ListCreateAPIView):
    """GET /api/logistique/reservations/?ressource= (en cours et à venir)  ·  POST"""
    serializer_class, permission_classes = ReservationSerializer, [IsAuthenticated]

    def get_queryset(self):
        reservations = Reservation.objects.select_related('ressource', 'demandeur').filter(fin__gte=timezone.now())
        ressource = self.request.query_params.get('ressource', '')
        return reservations.filter(ressource_id=ressource) if ressource.isdigit() else reservations

    @transaction.atomic
    def perform_create(self, serializer):
        # ressource verrouillée, contrôle refait : deux demandes simultanées du même créneau passent l'une après l'autre
        ressource = Ressource.objects.select_for_update().get(pk=serializer.validated_data['ressource'].pk)
        serializer.validate({**serializer.validated_data, 'ressource': ressource})
        serializer.save(demandeur=self.request.user)


class ReservationDetailView(generics.DestroyAPIView):
    """DELETE /api/logistique/reservations/<id>/ — par le demandeur ou le secrétariat"""
    queryset, permission_classes = Reservation.objects.all(), [IsAuthenticated]

    def perform_destroy(self, reservation):
        if not (regles.du_secretariat(self.request.user) or reservation.demandeur_id == self.request.user.pk):
            raise PermissionDenied("Seuls le demandeur et le secrétariat annulent une réservation.")
        reservation.delete()
