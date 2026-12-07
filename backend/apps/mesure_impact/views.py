from datetime import date

from django.db.models import ProtectedError, Q
from django.shortcuts import get_object_or_404
from rest_framework import generics, status
from rest_framework.permissions import SAFE_METHODS, BasePermission
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.programmes.models import Cohorte
from apps.projets.models import Projet

from . import calculs
from .models import Enquete, Resultat, Suivi, ValeurReference
from .serializers import (EnqueteSerializer, ParametresSerializer, ReglageSerializer, ResultatSerializer, SuiviSerializer,
                          ValeurReferenceSerializer)

PILOTAGE = ('direction', 'responsable', 'merl', 'finances')


def droits(ecriture):
    """Lecture : le pilotage ; écriture : les rôles donnés."""
    class Droits(BasePermission):
        def has_permission(self, request, view):
            return request.user.is_authenticated and request.user.role in (PILOTAGE if request.method in SAFE_METHODS else ecriture)
    return Droits


SAISIR = droits(('direction', 'merl', 'responsable'))
PROPOSER = droits(('direction', 'merl', 'finances'))
REGLER = droits(('direction', 'finances'))
DIRIGER = droits(('direction',))


def _erreur(message):
    return Response({'detail': message}, status=status.HTTP_400_BAD_REQUEST)


def _avec_donnees():
    """Projets qui ont déjà un suivi, une carte d'impact ou des paramètres."""
    return (Projet.objects.filter(Q(suivis_impact__isnull=False) | Q(resultats_impact__isnull=False) | Q(parametres_impact__isnull=False))
            .distinct().select_related('programme').prefetch_related('actions__axe').order_by('code'))


# ─── Réglage et valeurs de référence ──────────────────────────────────────────

class ReglageView(APIView):
    """GET / PUT /api/mesure-impact/reglage/ — taux de frais de structure, écart des scénarios"""
    permission_classes = [REGLER]

    def get(self, request):
        return Response(ReglageSerializer(calculs.reglage()).data)

    def put(self, request):
        serializer = ReglageSerializer(calculs.reglage(), data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)


class ValeurListCreateView(generics.ListCreateAPIView):
    queryset, serializer_class, permission_classes = ValeurReference.objects.select_related('validee_par'), ValeurReferenceSerializer, [PROPOSER]


class ValeurDetailView(generics.RetrieveUpdateDestroyAPIView):
    queryset, serializer_class, permission_classes = ValeurReference.objects.all(), ValeurReferenceSerializer, [PROPOSER]

    def destroy(self, request, *args, **kwargs):
        try:
            return super().destroy(request, *args, **kwargs)
        except ProtectedError:
            return _erreur("Cette valeur sert dans une carte d'impact : retirez-la d'abord de la carte.")


class ValeurValiderView(APIView):
    """POST /api/mesure-impact/valeurs/<id>/valider/ — par la Direction"""
    permission_classes = [DIRIGER]

    def post(self, request, pk):
        valeur = get_object_or_404(ValeurReference, pk=pk)
        valeur.validee, valeur.validee_par, valeur.date_validation = True, request.user, date.today()
        valeur.save()
        return Response(ValeurReferenceSerializer(valeur).data)


# ─── Projets ──────────────────────────────────────────────────────────────────

class ProjetsView(APIView):
    """GET /api/mesure-impact/projets/ — comparaison, regroupements, et tous les projets pour en ouvrir un"""
    permission_classes = [SAISIR]

    def get(self, request):
        tous = Projet.objects.order_by('code').values('id', 'code', 'intitule')
        return Response({**calculs.comparaison(_avec_donnees(), calculs.reglage()), 'tous': list(tous)})


class ProjetView(APIView):
    """GET /api/mesure-impact/projets/<id>/?critere= — synthèse d'un projet"""
    permission_classes = [SAISIR]

    def get(self, request, pk):
        projet = get_object_or_404(Projet.objects.select_related('programme'), pk=pk)
        critere = request.query_params.get('critere')
        if critere not in calculs.CRITERES:
            critere = None
        r, jour, suivis = calculs.reglage(), date.today(), calculs.suivis_de(projet)
        eco = calculs.economie(projet, suivis, r)
        groupes = [s.groupe for s in suivis]
        return Response({
            'projet': {'id': projet.id, 'code': projet.code, 'intitule': projet.intitule, 'programme': projet.programme.nom,
                       'date_debut': projet.date_debut, 'date_fin': projet.date_fin},
            'reglage': ReglageSerializer(r).data,
            'parametres': ParametresSerializer(eco['parametres']).data,
            **{cle: eco[cle] for cle in ('quantites', 'cout', 'ratios', 'carte', 'scenarios')},
            'effectifs': {'suivi': groupes.count(Suivi.Groupe.SUIVI), 'comparaison': groupes.count(Suivi.Groupe.COMPARAISON)},
            'taux': calculs.taux([e for s in suivis for e in s.enquetes.all()], jour),
            'critere': critere, 'courbes': calculs.courbes(suivis, critere),
            'difference_de_differences': calculs.difference_de_differences(suivis),
            'cohortes': list(Cohorte.objects.filter(programme=projet.programme).values('id', 'nom', 'date_debut', 'date_fin')),
            'valeurs': list(ValeurReference.objects.filter(validee=True).values('id', 'libelle', 'unite', 'valeur')),
        })


class ProgrammerView(APIView):
    """POST /api/mesure-impact/projets/<id>/programmer/ {cohorte}"""
    permission_classes = [SAISIR]

    def post(self, request, pk):
        projet = get_object_or_404(Projet, pk=pk)
        cohorte = Cohorte.objects.filter(pk=request.data.get('cohorte'), programme=projet.programme_id).first()
        if not cohorte:
            return _erreur("Choisissez une cohorte du programme du projet.")
        return Response(calculs.programmer(projet, cohorte))


class ParametresView(APIView):
    """GET / PUT /api/mesure-impact/parametres/<projet>/"""
    permission_classes = [SAISIR]

    def get(self, request, projet):
        return Response(ParametresSerializer(calculs.parametres(get_object_or_404(Projet, pk=projet))).data)

    def put(self, request, projet):
        serializer = ParametresSerializer(calculs.parametres(get_object_or_404(Projet, pk=projet)), data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save(modifie_par=request.user)
        return Response(serializer.data)


class ResultatCreateView(generics.CreateAPIView):
    queryset, serializer_class, permission_classes = Resultat.objects.all(), ResultatSerializer, [SAISIR]


class ResultatDetailView(generics.RetrieveUpdateDestroyAPIView):
    queryset, serializer_class, permission_classes = Resultat.objects.all(), ResultatSerializer, [SAISIR]


# ─── Suivis et enquêtes ───────────────────────────────────────────────────────

class SuiviListView(generics.ListAPIView):
    """GET /api/mesure-impact/suivis/?projet="""
    serializer_class, permission_classes = SuiviSerializer, [SAISIR]

    def get_queryset(self):
        return Suivi.objects.filter(projet=self.request.query_params.get('projet')).select_related('beneficiaire').prefetch_related('enquetes')


class SuiviDetailView(generics.RetrieveUpdateDestroyAPIView):
    """PATCH date_sortie : recale les enquêtes encore à faire ; DELETE retire le bénéficiaire du suivi"""
    queryset, serializer_class, permission_classes = Suivi.objects.all(), SuiviSerializer, [SAISIR]

    def perform_update(self, serializer):
        calculs.recaler(serializer.save())


class EnqueteListView(APIView):
    """GET /api/mesure-impact/enquetes/?etat=&projet= — enquêtes avec le bénéficiaire et le projet"""
    permission_classes = [SAISIR]

    def get(self, request):
        enquetes = Enquete.objects.select_related('suivi__beneficiaire', 'suivi__projet').order_by('date_prevue', 'id')
        if request.query_params.get('projet'):
            enquetes = enquetes.filter(suivi__projet=request.query_params['projet'])
        etat, jour = request.query_params.get('etat'), date.today()
        lignes = []
        for e in enquetes:
            if etat and calculs.etat(e, jour) != etat:
                continue
            b = e.suivi.beneficiaire
            lignes.append({**EnqueteSerializer(e).data, 'nom': f"{b.prenom} {b.nom}", 'telephone': b.telephone,
                           'groupe': e.suivi.groupe, 'projet': e.suivi.projet_id, 'projet_code': e.suivi.projet.code})
        return Response(lignes)


class EnqueteDetailView(generics.RetrieveUpdateAPIView):
    queryset, serializer_class, permission_classes = Enquete.objects.all(), EnqueteSerializer, [SAISIR]

    def perform_update(self, serializer):
        serializer.save(auteur=self.request.user)


class EnqueteRelancerView(APIView):
    """POST /api/mesure-impact/enquetes/<id>/relancer/ — compte une relance d'une enquête encore à faire"""
    permission_classes = [SAISIR]

    def post(self, request, pk):
        enquete = get_object_or_404(Enquete, pk=pk)
        if enquete.statut != Enquete.Statut.A_FAIRE:
            return _erreur("Seule une enquête encore à faire se relance.")
        enquete.relances += 1
        enquete.derniere_relance = date.today()
        enquete.save(update_fields=['relances', 'derniere_relance'])
        return Response(EnqueteSerializer(enquete).data)


class RapportView(APIView):
    """GET /api/mesure-impact/rapport/?annee= — rapport d'impact annuel de l'organisation"""
    permission_classes = [SAISIR]

    def get(self, request):
        try:
            annee = int(request.query_params.get('annee') or date.today().year)
        except ValueError:
            return _erreur("Année invalide.")
        fin = min(date(annee, 12, 31), date.today())
        prevues = list(Enquete.objects.filter(date_prevue__year=annee, suivi__groupe=Suivi.Groupe.SUIVI))
        repondues = [e for e in prevues if e.statut == Enquete.Statut.REPONDUE]
        par_vague = {v: [e for e in repondues if e.vague == v] for v in calculs.VAGUES}
        return Response({
            'annee': annee, **calculs.comparaison(_avec_donnees(), calculs.reglage()),
            'beneficiaires_suivis': Suivi.objects.filter(groupe=Suivi.Groupe.SUIVI, date_sortie__lte=fin).count(),
            'taux': calculs.taux(prevues, fin),
            'indicateurs': [{'vague': v, **calculs.point(par_vague[v])} for v in calculs.VAGUES],
        })
