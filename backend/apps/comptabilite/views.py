from django.db.models import Count
from django.shortcuts import get_object_or_404
from django.utils.dateparse import parse_date
from rest_framework import generics, status
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import BasePermission
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.users.permissions import EstFinancesOuDirection

from . import regles
from .models import Compte, CompteLigne, Ecriture, Exercice, ImportPlan, Journal, Schema
from .serializers import CompteSerializer, EcritureSerializer, ExerciceSerializer, JournalSerializer, SchemaSerializer


class LectureDirectionSaisieFinances(BasePermission):
    """Lecture : Direction et Finances. Saisie des écritures : Finances (le comptable) ; la Direction valide."""
    def has_permission(self, request, view):
        role = request.user.is_authenticated and request.user.role
        return role in ['direction', 'finances'] and (request.method in ['GET', 'HEAD', 'OPTIONS'] or role == 'finances')


def refus(erreur):
    return Response({'detail': str(erreur)}, status=status.HTTP_400_BAD_REQUEST)


class PlanView(APIView):
    """GET /api/comptabilite/plan/ : dernier import du plan SYCEBNL et nombre de comptes par classe."""
    permission_classes = [EstFinancesOuDirection]

    def get(self, request):
        trace = ImportPlan.objects.first()
        return Response({
            'import': trace and {'date': trace.date, 'nom_fichier': trace.nom_fichier, 'empreinte': trace.empreinte,
                                 'nb_comptes': trace.nb_comptes, 'rapport': trace.rapport, 'auteur': trace.auteur},
            'classes': list(Compte.objects.filter(actif=True).values('classe').annotate(comptes=Count('id')).order_by('classe')),
        })


class CompteListView(generics.ListAPIView):
    """GET /api/comptabilite/comptes/?q=&classe=&imputable=1"""
    serializer_class, permission_classes = CompteSerializer, [EstFinancesOuDirection]

    def get_queryset(self):
        comptes, p = Compte.objects.filter(actif=True), self.request.query_params
        if p.get('q'):
            q = p['q'].strip()
            comptes = comptes.filter(numero__startswith=q) if q.isdigit() else comptes.filter(intitule__icontains=q)
        if p.get('classe'):
            comptes = comptes.filter(classe=p['classe'])
        if p.get('imputable'):
            comptes = comptes.filter(imputable=True)
        return comptes


class JournalListView(generics.ListAPIView):
    serializer_class, permission_classes, queryset = JournalSerializer, [EstFinancesOuDirection], Journal.objects.all()


class ExerciceListCreateView(generics.ListCreateAPIView):
    serializer_class, permission_classes, queryset = ExerciceSerializer, [EstFinancesOuDirection], Exercice.objects.all()


class ExerciceCloturerView(APIView):
    """POST /api/comptabilite/exercices/<id>/cloturer/ : verrouille l'exercice (refusé s'il reste des brouillards)."""
    permission_classes = [EstFinancesOuDirection]

    def post(self, request, pk):
        exercice = get_object_or_404(Exercice, pk=pk)
        try:
            regles.cloturer(exercice, request.user)
        except regles.RegleNonRespectee as erreur:
            return refus(erreur)
        return Response(ExerciceSerializer(exercice).data)


class EcritureListCreateView(generics.ListCreateAPIView):
    """GET /api/comptabilite/ecritures/?exercice=&journal=&statut=  ·  POST (brouillard)"""
    serializer_class, permission_classes = EcritureSerializer, [LectureDirectionSaisieFinances]

    def get_queryset(self):
        ecritures = Ecriture.objects.select_related('journal', 'exercice', 'auteur', 'valideur', 'origine').prefetch_related(
            'lignes__compte', 'contrepassations')
        for cle in ['exercice', 'journal', 'statut']:
            if self.request.query_params.get(cle):
                ecritures = ecritures.filter(**{cle: self.request.query_params[cle]})
        return ecritures


class EcritureDetailView(generics.RetrieveUpdateDestroyAPIView):
    """GET/PUT/DELETE /api/comptabilite/ecritures/<id>/ : modification et suppression des seuls brouillards."""
    serializer_class, permission_classes = EcritureSerializer, [LectureDirectionSaisieFinances]
    queryset = Ecriture.objects.all()

    def perform_destroy(self, instance):
        if instance.statut != Ecriture.Statut.BROUILLARD:
            raise ValidationError("Une écriture validée ne se supprime pas : contrepassez-la.")
        instance.delete()


class EcritureActionView(APIView):
    """POST /api/comptabilite/ecritures/<id>/valider/ ou /contrepasser/ {motif}"""
    permission_classes = [EstFinancesOuDirection]

    def post(self, request, pk, action):
        ecriture = get_object_or_404(Ecriture, pk=pk)
        try:
            if action == 'valider':
                ecriture = regles.valider(ecriture, request.user)
            elif action == 'contrepasser':
                ecriture = regles.contrepasser(ecriture, request.user, request.data.get('motif', ''))
            else:
                return Response({'detail': "Action inconnue."}, status=status.HTTP_404_NOT_FOUND)
        except regles.RegleNonRespectee as erreur:
            return refus(erreur)
        return Response(EcritureSerializer(ecriture).data)


def periode(request):
    """Exercice demandé (ou le plus récent) et période du / au, bornée à l'exercice."""
    p = request.query_params
    exercice = get_object_or_404(Exercice, pk=p['exercice']) if p.get('exercice') else Exercice.objects.first()
    if exercice is None:
        raise ValidationError("Aucun exercice comptable : créez-en un d'abord.")
    du, au = parse_date(p.get('du') or '') or exercice.debut, parse_date(p.get('au') or '') or exercice.fin
    return exercice, max(du, exercice.debut), min(au, exercice.fin)


class BalanceView(APIView):
    """GET /api/comptabilite/balance/?exercice=&du=&au="""
    permission_classes = [EstFinancesOuDirection]

    def get(self, request):
        exercice, du, au = periode(request)
        return Response({'exercice': exercice.code, 'du': du, 'au': au, **regles.balance(exercice, du, au)})


class GrandLivreView(APIView):
    """GET /api/comptabilite/grand-livre/?exercice=&du=&au=&compte=<numéro ou début de numéro>"""
    permission_classes = [EstFinancesOuDirection]

    def get(self, request):
        exercice, du, au = periode(request)
        prefixe = request.query_params.get('compte', '').strip()
        return Response({'exercice': exercice.code, 'du': du, 'au': au, 'comptes': regles.grand_livre(exercice, du, au, prefixe)})



# ─── Lot C2 : moteur comptable et analytique ─────────────────────────────────

class SchemaView(APIView):
    """GET /api/comptabilite/schemas/ : les événements et leur paramétrage  ·  PUT {evenement, journal, compte_debit, compte_credit}"""
    permission_classes = [LectureDirectionSaisieFinances]

    def get(self, request):
        faits = {s.evenement: SchemaSerializer(s).data for s in Schema.objects.select_related('compte_debit', 'compte_credit', 'modifie_par')}
        return Response([{'evenement': cle, 'evenement_libelle': libelle, **(faits.get(cle) or {}),
                          'debit': regles.COMPTES_DU_SCHEMA[cle][0], 'credit': regles.COMPTES_DU_SCHEMA[cle][1],
                          'aide': regles.AIDE_SCHEMA.get(cle, "Débit : dette fournisseur. Crédit : compte de trésorerie du mode de paiement.")}
                         for cle, libelle in Schema.Evenement.choices])

    def put(self, request):
        instance = Schema.objects.filter(evenement=request.data.get('evenement')).first()
        serializer = SchemaSerializer(instance, data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save(modifie_par=request.user)
        return Response(serializer.data)


class ComptesLignesView(APIView):
    """GET /api/comptabilite/comptes-lignes/ : lignes budgétaires et leur compte de charge  ·  PUT {ligne, compte}"""
    permission_classes = [LectureDirectionSaisieFinances]

    def get(self, request):
        from apps.decaissements.models import LigneBudgetaire
        lignes = LigneBudgetaire.objects.select_related('projet', 'compte_charge__compte').order_by('projet__code', 'code')
        return Response([{'ligne': l.id, 'projet': l.projet.code, 'code': l.code, 'libelle': l.libelle,
                          'compte': l.compte_charge.compte.numero if hasattr(l, 'compte_charge') else None,
                          'compte_intitule': l.compte_charge.compte.intitule if hasattr(l, 'compte_charge') else None}
                         for l in lignes])

    def put(self, request):
        from apps.decaissements.models import LigneBudgetaire
        ligne = get_object_or_404(LigneBudgetaire, pk=request.data.get('ligne'))
        compte = Compte.objects.filter(numero=str(request.data.get('compte', '')).strip(), actif=True).first()
        if compte is None or not compte.imputable:
            return refus("Choisissez un compte imputable du plan (un compte sans sous-compte).")
        if compte.classe != 6:
            return refus(f"Le compte {compte.numero} n'est pas un compte de charges (classe 6).")
        CompteLigne.objects.update_or_create(ligne=ligne, defaults={'compte': compte, 'modifie_par': request.user})
        return Response({'ligne': ligne.id, 'compte': compte.numero, 'compte_intitule': compte.intitule})


class AComptabiliserView(APIView):
    """GET /api/comptabilite/a-comptabiliser/ : factures et paiements des réquisitions sans écriture  ·  POST {type, id}"""
    permission_classes = [LectureDirectionSaisieFinances]

    def get(self, request):
        return Response(regles.a_comptabiliser())

    def post(self, request):
        try:
            ecriture = regles.generer(request.data.get('type'), request.data.get('id'), request.user)
        except regles.RegleNonRespectee as erreur:
            return refus(erreur)
        return Response(EcritureSerializer(ecriture).data, status=status.HTTP_201_CREATED)


class AnalytiqueView(APIView):
    """GET /api/comptabilite/analytique/?exercice=&du=&au="""
    permission_classes = [EstFinancesOuDirection]

    def get(self, request):
        exercice, du, au = periode(request)
        return Response({'exercice': exercice.code, 'du': du, 'au': au, **regles.analytique(exercice, du, au)})
