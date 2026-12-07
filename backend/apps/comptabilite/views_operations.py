"""API des recettes (C3), missions (C4), trésorerie (C5) et états (C6)."""
from django.shortcuts import get_object_or_404
from django.utils.dateparse import parse_date
from rest_framework import generics, serializers, status
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.users.permissions import EstFinancesOuDirection, LecturePilotageEcritureFinances

from . import operations
from .models import CompteTresorerie, Exercice, Journal, LigneEcriture, LigneReleve, Mission, Recette
from .regles import RegleNonRespectee
from .serializers import EcritureSerializer
from .views import LectureDirectionSaisieFinances, periode, refus


def _nom(utilisateur):
    return utilisateur and (utilisateur.get_full_name() or utilisateur.username)


# ─── C5 : trésorerie ─────────────────────────────────────────────────────────

class CompteTresorerieSerializer(serializers.ModelSerializer):
    compte_numero = serializers.CharField(source='compte.numero', read_only=True)
    type_libelle  = serializers.CharField(source='get_type_display', read_only=True)
    solde         = serializers.SerializerMethodField()

    class Meta:
        model = CompteTresorerie
        fields = ['id', 'libelle', 'type', 'type_libelle', 'compte', 'compte_numero', 'actif', 'solde']

    def get_solde(self, obj):
        return operations.solde(obj)

    def validate_compte(self, compte):
        if compte.classe != 5 or not compte.imputable or not compte.actif:
            raise serializers.ValidationError("Choisissez un compte imputable de la classe 5 (trésorerie).")
        return compte


class TresorerieListView(generics.ListCreateAPIView):
    """GET/POST /api/comptabilite/tresorerie/ : banques, caisses et mobile money, avec leur solde comptable."""
    serializer_class, permission_classes = CompteTresorerieSerializer, [LectureDirectionSaisieFinances]
    queryset = CompteTresorerie.objects.select_related('compte')


class TresorerieDetailView(generics.RetrieveUpdateAPIView):
    serializer_class, permission_classes = CompteTresorerieSerializer, [LectureDirectionSaisieFinances]
    queryset = CompteTresorerie.objects.all()


class TransfertView(APIView):
    """POST /api/comptabilite/tresorerie/transfert/ {source, destination, montant, date, piece, journal}"""
    permission_classes = [LectureDirectionSaisieFinances]

    def post(self, request):
        d = request.data
        try:
            ecriture = operations.transferer(request.user, get_object_or_404(CompteTresorerie, pk=d.get('source')),
                                             get_object_or_404(CompteTresorerie, pk=d.get('destination')), d.get('montant'), d.get('date'),
                                             d.get('piece'), get_object_or_404(Journal, pk=d.get('journal')))
        except RegleNonRespectee as erreur:
            return refus(erreur)
        return Response(EcritureSerializer(ecriture).data, status=status.HTTP_201_CREATED)


class ReleveView(APIView):
    """GET /api/comptabilite/tresorerie/<id>/releve/ : état de rapprochement  ·  POST fichier CSV (date ; libellé ; montant)"""
    permission_classes = [LectureDirectionSaisieFinances]

    def get(self, request, pk):
        return Response(operations.etat_rapprochement(get_object_or_404(CompteTresorerie, pk=pk)))

    def post(self, request, pk):
        compte = get_object_or_404(CompteTresorerie, pk=pk)
        fichier = request.FILES.get('fichier')
        if fichier is None:
            return refus("Joignez le relevé au format CSV.")
        try:
            contenu = fichier.read().decode('utf-8-sig')
        except UnicodeDecodeError:
            return refus("Le fichier doit être un CSV enregistré en UTF-8.")
        try:
            return Response(operations.importer_releve(compte, contenu))
        except RegleNonRespectee as erreur:
            return refus(erreur)


class RapprocherView(APIView):
    """POST /api/comptabilite/tresorerie/<id>/rapprocher/ {releve, ligne} ; ligne vide = annuler le rapprochement."""
    permission_classes = [LectureDirectionSaisieFinances]

    def post(self, request, pk):
        compte = get_object_or_404(CompteTresorerie, pk=pk)
        releve = get_object_or_404(LigneReleve, pk=request.data.get('releve'), compte_tresorerie=compte)
        if request.data.get('ligne') in (None, ''):
            releve.ligne_ecriture = None
        else:
            ligne = get_object_or_404(LigneEcriture, pk=request.data['ligne'], compte=compte.compte, ecriture__statut='validee')
            if ligne.debit - ligne.credit != releve.montant:
                return refus("Les montants diffèrent : seule une opération de même montant et de même sens peut être rapprochée.")
            if LigneReleve.objects.filter(ligne_ecriture=ligne).exclude(pk=releve.pk).exists():
                return refus("Cette ligne d'écriture est déjà rapprochée d'une autre ligne du relevé.")
            releve.ligne_ecriture = ligne
        releve.save(update_fields=['ligne_ecriture'])
        return Response(operations.etat_rapprochement(compte))


# ─── C3 : recettes ───────────────────────────────────────────────────────────

class RecetteSerializer(serializers.ModelSerializer):
    nature_libelle = serializers.CharField(source='get_nature_display', read_only=True)
    projet_code    = serializers.CharField(source='projet.code', read_only=True, default=None)
    tranche_libelle = serializers.CharField(source='tranche.libelle', read_only=True, default=None)
    situation      = serializers.SerializerMethodField()
    encaissements  = serializers.SerializerMethodField()

    class Meta:
        model = Recette
        fields = ['id', 'reference', 'nature', 'nature_libelle', 'tiers', 'libelle', 'projet', 'projet_code', 'tranche', 'tranche_libelle',
                  'montant', 'echeance', 'situation', 'encaissements', 'created_at']
        read_only_fields = ['reference']

    def get_situation(self, obj):
        return operations.situation_recette(obj)

    def get_encaissements(self, obj):
        return [{'id': e.id, 'date': e.date, 'montant': e.montant, 'compte': e.compte_tresorerie.libelle, 'reference': e.reference,
                 'auteur': _nom(e.auteur)} for e in obj.encaissements.all()]

    def validate(self, attrs):
        if attrs['montant'] <= 0:
            raise serializers.ValidationError({'montant': "Le montant attendu doit être positif."})
        if attrs.get('nature') == Recette.Nature.DON:
            raise serializers.ValidationError({'nature': "Un don s'enregistre dans le registre des dons, qui crée sa recette."})
        tranche, projet = attrs.get('tranche'), attrs.get('projet')
        if tranche and tranche.financement.projet_id and projet and tranche.financement.projet_id != projet.id:
            raise serializers.ValidationError({'tranche': "Cette tranche appartient à la convention d'un autre projet."})
        if tranche and attrs['nature'] != Recette.Nature.SUBVENTION:
            raise serializers.ValidationError({'tranche': "Seule une subvention se rattache à une tranche de convention."})
        return attrs


class RecetteListView(generics.ListCreateAPIView):
    """GET /api/comptabilite/recettes/?projet=  ·  POST"""
    serializer_class, permission_classes = RecetteSerializer, [LectureDirectionSaisieFinances]

    def get_queryset(self):
        recettes = Recette.objects.select_related('projet', 'tranche').prefetch_related('encaissements__compte_tresorerie', 'encaissements__auteur')
        projet = self.request.query_params.get('projet')
        return recettes.filter(projet_id=projet) if projet else recettes

    def perform_create(self, serializer):
        serializer.save(auteur=self.request.user)


class EncaisserView(APIView):
    """POST /api/comptabilite/recettes/<id>/encaisser/ {date, montant, compte_tresorerie, reference}"""
    permission_classes = [LectureDirectionSaisieFinances]

    def post(self, request, pk):
        recette, d = get_object_or_404(Recette, pk=pk), request.data
        try:
            operations.encaisser(recette, request.user, d.get('date'), d.get('montant'),
                                 get_object_or_404(CompteTresorerie, pk=d.get('compte_tresorerie')), d.get('reference'))
        except RegleNonRespectee as erreur:
            return refus(erreur)
        return Response(RecetteSerializer(Recette.objects.get(pk=pk)).data)


class TranchesView(APIView):
    """GET /api/comptabilite/tranches/ : tranches des conventions, pour rattacher une subvention attendue."""
    permission_classes = [EstFinancesOuDirection]

    def get(self, request):
        from apps.projets.models import Tranche
        return Response([{'id': t.id, 'libelle': f"{t.financement} · {t.libelle}", 'projet': t.financement.projet_id,
                          'montant': t.montant_prevu, 'date': t.date_prevue}
                         for t in Tranche.objects.select_related('financement').order_by('date_prevue')])


# ─── C4 : missions ───────────────────────────────────────────────────────────

class MissionSerializer(serializers.ModelSerializer):
    missionnaire_nom = serializers.SerializerMethodField()
    statut_libelle   = serializers.CharField(source='get_statut_display', read_only=True)
    projet_code      = serializers.CharField(source='projet.code', read_only=True)
    ligne_code       = serializers.CharField(source='ligne.code', read_only=True)
    approuve_par_nom = serializers.SerializerMethodField()
    compte_avance_libelle = serializers.CharField(source='compte_avance.libelle', read_only=True, default=None)
    actions          = serializers.SerializerMethodField()
    duree            = serializers.SerializerMethodField()

    class Meta:
        model = Mission
        fields = ['id', 'reference', 'missionnaire', 'missionnaire_nom', 'destination', 'objet', 'debut', 'fin', 'duree', 'projet',
                  'projet_code', 'ligne', 'ligne_code', 'avance', 'statut', 'statut_libelle', 'approuve_par_nom', 'compte_avance_libelle',
                  'avance_le', 'depenses', 'rapport', 'regularise_le', 'motif_rejet', 'actions', 'created_at']
        read_only_fields = ['reference', 'missionnaire', 'statut', 'avance_le', 'depenses', 'rapport', 'regularise_le', 'motif_rejet']

    def get_missionnaire_nom(self, obj):
        return _nom(obj.missionnaire)

    def get_approuve_par_nom(self, obj):
        return _nom(obj.approuve_par)

    def get_actions(self, obj):
        return operations.actions_mission(obj, self.context['request'].user)

    def get_duree(self, obj):
        return (obj.fin - obj.debut).days + 1

    def validate(self, attrs):
        if attrs['fin'] < attrs['debut']:
            raise serializers.ValidationError({'fin': "La date de retour doit suivre la date de départ."})
        if attrs['ligne'].projet_id != attrs['projet'].id:
            raise serializers.ValidationError({'ligne': "Cette ligne budgétaire n'appartient pas au projet choisi."})
        return attrs


class MissionListView(generics.ListCreateAPIView):
    """GET /api/comptabilite/missions/ (chacun voit les siennes ; Direction et Finances voient tout)  ·  POST"""
    serializer_class, permission_classes = MissionSerializer, [IsAuthenticated]

    def get_queryset(self):
        missions = Mission.objects.select_related('missionnaire', 'projet', 'ligne', 'approuve_par', 'compte_avance')
        return missions if self.request.user.role in ['direction', 'finances'] else missions.filter(missionnaire=self.request.user)

    def perform_create(self, serializer):
        serializer.save(missionnaire=self.request.user)


class MissionDetailView(generics.RetrieveAPIView):
    serializer_class, permission_classes = MissionSerializer, [IsAuthenticated]

    def get_queryset(self):
        return MissionListView.get_queryset(self)


class MissionActionView(APIView):
    """POST /api/comptabilite/missions/<id>/<action>/ : approuver, rejeter, verser, justifier, regulariser"""
    permission_classes = [IsAuthenticated]

    def post(self, request, pk, action):
        mission = get_object_or_404(MissionListView.get_queryset(self), pk=pk)
        try:
            operations.agir_mission(mission, action, request.user, request.data)
        except RegleNonRespectee as erreur:
            return refus(erreur)
        return Response(MissionSerializer(mission, context={'request': request}).data)


# ─── C6 : états financiers ───────────────────────────────────────────────────

class CompteResultatView(APIView):
    """GET /api/comptabilite/etats/resultat/?exercice=&du=&au="""
    permission_classes = [EstFinancesOuDirection]

    def get(self, request):
        exercice, du, au = periode(request)
        return Response({'exercice': exercice.code, 'du': du, 'au': au, **operations.compte_de_resultat(exercice, du, au)})


class BilanView(APIView):
    """GET /api/comptabilite/etats/bilan/?exercice=&au="""
    permission_classes = [EstFinancesOuDirection]

    def get(self, request):
        exercice, _, au = periode(request)
        return Response({'exercice': exercice.code, 'au': au, **operations.bilan(exercice, au)})


class RapportProjetView(APIView):
    """GET /api/comptabilite/etats/projet/<id>/ : rapport financier du projet (pilotage)."""
    permission_classes = [LecturePilotageEcritureFinances]

    def get(self, request, pk):
        from apps.projets.models import Projet
        return Response(operations.rapport_projet(get_object_or_404(Projet, pk=pk)))


class ANouveauxView(APIView):
    """POST /api/comptabilite/exercices/<id>/a-nouveaux/ {suivant} : brouillard AN dans l'exercice suivant."""
    permission_classes = [EstFinancesOuDirection]

    def post(self, request, pk):
        suivant = Exercice.objects.filter(pk=request.data.get('suivant')).first()
        if suivant is None:
            raise ValidationError("Choisissez l'exercice qui reçoit les à-nouveaux.")
        try:
            ecriture = operations.generer_a_nouveaux(get_object_or_404(Exercice, pk=pk), suivant, request.user)
        except RegleNonRespectee as erreur:
            return refus(erreur)
        return Response(EcritureSerializer(ecriture).data, status=status.HTTP_201_CREATED)
