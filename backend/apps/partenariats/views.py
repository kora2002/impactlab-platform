from datetime import date

from django.db import transaction
from django.db.models import Prefetch, ProtectedError
from django.shortcuts import get_object_or_404
from rest_framework import generics, status
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import SAFE_METHODS, BasePermission
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.financements.models import Bailleur
from apps.opportunites.models import Opportunite
from apps.projets.models import Projet
from apps.users.models import Utilisateur

from . import calculs
from .models import (Avenant, Capacite, Contact, Convention, Evaluation, Interaction, ModeleConvention, Obligation, Partenaire,
                     Tranche, Verification, Visa)
from .serializers import (AvenantSerializer, CapaciteSerializer, ContactSerializer, ConventionSerializer, EvaluationSerializer,
                          InteractionSerializer, ModeleConventionSerializer, ObligationSerializer, PartenaireSerializer,
                          ReglageSerializer, TrancheSerializer, VerificationSerializer, VisaSerializer)

PILOTAGE = ('direction', 'responsable', 'merl', 'finances')
SAISIE, FINANCES = ('direction', 'responsable'), ('direction', 'finances')
E, C = Partenaire.Etape, Convention.Statut
INTERDIT = status.HTTP_403_FORBIDDEN


def droits(ecriture):
    """Lecture : le pilotage ; écriture : les rôles donnés."""
    class Droits(BasePermission):
        def has_permission(self, request, view):
            return request.user.is_authenticated and request.user.role in (PILOTAGE if request.method in SAFE_METHODS else ecriture)
    return Droits


LIRE, SAISIR, PAYER, DIRIGER = droits(PILOTAGE), droits(SAISIE), droits(FINANCES), droits(('direction',))


def _erreur(message, code=status.HTTP_400_BAD_REQUEST):
    return Response({'detail': message}, status=code)


def _nom(compte):
    return compte.get_full_name() or compte.username


# ─── Réglage, modèles, choix ──────────────────────────────────────────────────

class ReglageView(APIView):
    """GET / PUT /api/partenariats/reglage/ — seuil de la deuxième signature"""
    permission_classes = [DIRIGER]

    def get(self, request):
        return Response(ReglageSerializer(calculs.reglage()).data)

    def put(self, request):
        serializer = ReglageSerializer(calculs.reglage(), data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)


class ModeleListCreateView(generics.ListCreateAPIView):
    queryset, serializer_class, permission_classes = ModeleConvention.objects.all(), ModeleConventionSerializer, [DIRIGER]


class ModeleDetailView(generics.RetrieveUpdateDestroyAPIView):
    queryset, serializer_class, permission_classes = ModeleConvention.objects.all(), ModeleConventionSerializer, [DIRIGER]


class ChoixView(APIView):
    """GET /api/partenariats/choix/ — bailleurs (avec le partenaire déjà lié), projets, opportunités, comptes"""
    permission_classes = [LIRE]

    def get(self, request):
        comptes = Utilisateur.objects.filter(is_active=True, role__in=PILOTAGE).order_by('last_name', 'first_name')
        lies = dict(Partenaire.objects.filter(bailleur__isnull=False).values_list('bailleur_id', 'id'))
        return Response({
            'bailleurs': [{'id': b.id, 'nom': b.nom, 'partenaire': lies.get(b.id)} for b in Bailleur.objects.order_by('nom')],
            'projets': [{'id': p.id, 'nom': str(p)} for p in Projet.objects.order_by('-id')],
            'opportunites': [{'id': o.id, 'nom': f"{o.reference} — {o.intitule}"} for o in Opportunite.objects.order_by('-id')],
            'comptes': [{'id': c.id, 'nom': _nom(c)} for c in comptes],
        })


# ─── Partenaires ──────────────────────────────────────────────────────────────

def _conventions():
    return Convention.objects.prefetch_related('obligations', Prefetch('tranches', Tranche.objects.select_related('condition')))


def _partenaires():
    return Partenaire.objects.select_related('bailleur', 'responsable').prefetch_related(
        'verifications', 'capacites', 'evaluations', Prefetch('conventions', _conventions()))


def _synthese(p, jour):
    return {'quadrant': calculs.quadrant(p), 'niveau_risque': calculs.niveau_risque(p.capacites.all()),
            'sante': calculs.sante(p, jour), 'alertes': calculs.alertes_partenaire(p, jour)}


def fiche_partenaire(p, request):
    p = _partenaires().get(pk=p.pk)  # relations fraîches après une action
    jour = date.today()
    return {**PartenaireSerializer(p, context={'request': request}).data, **_synthese(p, jour),
            'contacts': ContactSerializer(p.contacts.all(), many=True).data,
            'interactions': InteractionSerializer(p.interactions.select_related('auteur'), many=True).data,
            'verifications': VerificationSerializer(p.verifications.select_related('auteur'), many=True, context={'request': request}).data,
            'capacites': CapaciteSerializer(p.capacites.all(), many=True).data,
            'evaluations': EvaluationSerializer(p.evaluations.select_related('auteur'), many=True).data,
            'conventions': [{'id': c.id, 'reference': c.reference, 'objet': c.objet, 'type_libelle': c.get_type_display(),
                             'statut': c.statut, 'statut_libelle': c.get_statut_display(), 'montant': c.montant,
                             'date_fin': c.date_fin} for c in p.conventions.all()],
            'refus_avancer': calculs.motif_refus_avancer(p)}


class PartenaireListCreateView(generics.ListCreateAPIView):
    """GET /api/partenariats/partenaires/?categorie=&etape=  ·  POST (diligence et grille créées)"""
    serializer_class, permission_classes = PartenaireSerializer, [SAISIR]

    def get_queryset(self):
        partenaires, params = _partenaires(), self.request.query_params
        for champ in ('categorie', 'etape'):
            if params.get(champ):
                partenaires = partenaires.filter(**{champ: params[champ]})
        return partenaires

    def list(self, request, *args, **kwargs):
        jour = date.today()
        return Response([{**PartenaireSerializer(p).data, **_synthese(p, jour)} for p in self.get_queryset()])

    @transaction.atomic
    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        partenaire = serializer.save()
        calculs.initialiser(partenaire)
        return Response(fiche_partenaire(partenaire, request), status=status.HTTP_201_CREATED)


class PartenaireDetailView(generics.RetrieveUpdateDestroyAPIView):
    """GET (fiche complète) / PATCH / DELETE (sans convention) /api/partenariats/partenaires/<id>/"""
    queryset, serializer_class, permission_classes = Partenaire.objects.all(), PartenaireSerializer, [SAISIR]

    def retrieve(self, request, *args, **kwargs):
        return Response(fiche_partenaire(self.get_object(), request))

    def update(self, request, *args, **kwargs):
        super().update(request, *args, **kwargs)
        return Response(fiche_partenaire(self.get_object(), request))

    def destroy(self, request, *args, **kwargs):
        try:
            return super().destroy(request, *args, **kwargs)
        except ProtectedError:
            return _erreur("Ce partenaire a des conventions : clôturez-le plutôt.")


class PartenaireActionView(APIView):
    """POST /api/partenariats/partenaires/<id>/avancer|clore/ — cycle de vie (M31-02)"""
    permission_classes = [SAISIR]

    @transaction.atomic
    def post(self, request, pk, action):
        p = get_object_or_404(Partenaire.objects.select_for_update(), pk=pk)
        if action == 'avancer':
            refus = calculs.motif_refus_avancer(p)
            if refus:
                return _erreur(refus)
            p.etape = calculs.suivante(p.etape)
        elif action == 'clore':
            if request.user.role != 'direction':
                return _erreur("La clôture d'un partenariat revient à la Direction.", INTERDIT)
            motif = (request.data.get('motif') or '').strip()
            if p.etape == E.CLOTURE:
                return _erreur("Le partenariat est déjà clôturé.")
            if not motif:
                return _erreur("Le motif de la clôture est obligatoire.")
            p.etape, p.motif_cloture = E.CLOTURE, motif
        else:
            return _erreur("Action inconnue.", status.HTTP_404_NOT_FOUND)
        p.save()
        return Response(fiche_partenaire(p, request))


class Vue360View(APIView):
    """GET /api/partenariats/partenaires/<id>/vue360/ (M31-07)"""
    permission_classes = [LIRE]

    def get(self, request, pk):
        p = get_object_or_404(Partenaire.objects.select_related('bailleur').prefetch_related(
            Prefetch('conventions', _conventions()), 'interactions'), pk=pk)
        return Response(calculs.vue360(p, date.today()))


class ContactCreateView(generics.CreateAPIView):
    queryset, serializer_class, permission_classes = Contact.objects.all(), ContactSerializer, [SAISIR]


class ContactDetailView(generics.RetrieveUpdateDestroyAPIView):
    queryset, serializer_class, permission_classes = Contact.objects.all(), ContactSerializer, [SAISIR]


class InteractionCreateView(generics.CreateAPIView):
    queryset, serializer_class, permission_classes = Interaction.objects.all(), InteractionSerializer, [SAISIR]

    def perform_create(self, serializer):
        serializer.save(auteur=self.request.user)


class InteractionDetailView(generics.RetrieveUpdateDestroyAPIView):
    queryset, serializer_class, permission_classes = Interaction.objects.select_related('auteur'), InteractionSerializer, [SAISIR]


class _HorsCloture:
    def perform_update(self, serializer):
        if serializer.instance.partenaire.etape == E.CLOTURE:
            raise ValidationError("Le partenariat est clôturé.")
        serializer.save(**self.extra())

    def extra(self):
        return {}


class VerificationDetailView(_HorsCloture, generics.UpdateAPIView):
    queryset, serializer_class, permission_classes = Verification.objects.select_related('partenaire'), VerificationSerializer, [SAISIR]

    def extra(self):
        return {'date': date.today(), 'auteur': self.request.user}


class CapaciteDetailView(_HorsCloture, generics.UpdateAPIView):
    queryset, serializer_class, permission_classes = Capacite.objects.select_related('partenaire'), CapaciteSerializer, [SAISIR]


class EvaluationCreateView(generics.CreateAPIView):
    """POST /api/partenariats/evaluations/ — la décision renouvelle ou clôt le partenariat (M31-06)"""
    queryset, serializer_class, permission_classes = Evaluation.objects.all(), EvaluationSerializer, [SAISIR]

    @transaction.atomic
    def perform_create(self, serializer):
        evaluation = serializer.save(auteur=self.request.user)
        p = evaluation.partenaire
        if evaluation.decision == Evaluation.Decision.CLORE:
            p.etape, p.motif_cloture = E.CLOTURE, evaluation.commentaire
        else:
            p.etape = E.MISE_EN_OEUVRE
        p.save()


# ─── Conventions ──────────────────────────────────────────────────────────────

def fiche_convention(c, request):
    c = _conventions().select_related('partenaire', 'projet', 'opportunite').get(pk=c.pk)
    jour, ctx = date.today(), {'context': {'request': request}}
    tranches = list(c.tranches.all())
    signataire = next((v.auteur_id for v in reversed(c.visas.all()) if v.etape == C.DE and v.decision == Visa.Decision.SIGNEE), None)
    return {**ConventionSerializer(c, **ctx).data,
            'visas': VisaSerializer(c.visas.select_related('auteur'), many=True).data,
            'obligations': [{**ObligationSerializer(o, **ctx).data, 'alerte': calculs.alerte_obligation(o, jour)}
                            for o in c.obligations.select_related('verifie_par')],
            'avenants': AvenantSerializer(c.avenants.all(), many=True, **ctx).data,
            'tranches': [{**TrancheSerializer(t).data, 'condition_remplie': calculs.condition_remplie(t),
                          'bloquee': calculs.tranche_bloquee(t, jour)} for t in tranches],
            'total_tranches': sum(t.montant for t in tranches),
            'alertes': calculs.alertes_convention(c, jour),
            'seuil_pca': calculs.reglage().seuil_pca,
            'premier_signataire': signataire,
            'partenaire_etape': c.partenaire.etape,
            'niveau_risque': calculs.niveau_risque(c.partenaire.capacites.all())}


class ConventionListCreateView(generics.ListCreateAPIView):
    """GET /api/partenariats/conventions/?statut=&partenaire=  ·  POST"""
    serializer_class, permission_classes = ConventionSerializer, [SAISIR]

    def get_queryset(self):
        conventions, params = _conventions().select_related('partenaire', 'projet', 'opportunite'), self.request.query_params
        for champ in ('statut', 'partenaire'):
            if params.get(champ):
                conventions = conventions.filter(**{champ: params[champ]})
        return conventions

    def list(self, request, *args, **kwargs):
        jour = date.today()
        return Response([{**ConventionSerializer(c).data, 'alertes': calculs.alertes_convention(c, jour)} for c in self.get_queryset()])


class ConventionDetailView(generics.RetrieveUpdateDestroyAPIView):
    """GET (fiche complète) / PATCH (brouillon, ou scan signé) / DELETE (brouillon) /api/partenariats/conventions/<id>/"""
    queryset, serializer_class, permission_classes = Convention.objects.all(), ConventionSerializer, [SAISIR]

    def retrieve(self, request, *args, **kwargs):
        return Response(fiche_convention(self.get_object(), request))

    def update(self, request, *args, **kwargs):
        super().update(request, *args, **kwargs)
        return Response(fiche_convention(self.get_object(), request))

    def destroy(self, request, *args, **kwargs):
        if self.get_object().statut != C.BROUILLON:
            return _erreur("Seule une convention en brouillon se supprime.")
        return super().destroy(request, *args, **kwargs)


class ConventionActionView(APIView):
    """POST /api/partenariats/conventions/<id>/<action>/ — circuit Responsable → RAF → DE (→ PCA au-delà du seuil) (M31-03)"""
    permission_classes = [LIRE]

    @transaction.atomic
    def post(self, request, pk, action):
        c = get_object_or_404(Convention.objects.select_for_update(of=('self',)).select_related('partenaire'), pk=pk)
        role, avant, jour = request.user.role, c.statut, date.today()
        commentaire = (request.data.get('commentaire') or '').strip()
        p = c.partenaire
        if action in ('soumettre', 'viser', 'signer') and p.etape == E.CLOTURE:
            return _erreur("Le partenariat est clôturé.")
        if action == 'soumettre':
            if role not in SAISIE:
                return _erreur("La convention est soumise par la Direction ou un responsable.", INTERDIT)
            if c.statut != C.BROUILLON:
                return _erreur("Seule une convention en brouillon se soumet.")
            if calculs.ETAPES.index(p.etape) < calculs.ETAPES.index(E.FORMALISATION):
                return _erreur("Terminez la diligence et l'évaluation des capacités du partenaire avant la formalisation.")
            if not (c.objet and c.date_debut and c.date_fin):
                return _erreur("Renseignez l'objet et les dates de début et de fin.")
            c.statut, decision = C.RAF, Visa.Decision.SOUMISE
        elif action == 'viser':
            if role not in FINANCES:
                return _erreur("Le visa revient au RAF.", INTERDIT)
            if c.statut != C.RAF:
                return _erreur("La convention n'attend pas le visa du RAF.")
            c.statut, decision = C.DE, Visa.Decision.VISEE
        elif action == 'signer':
            if role != 'direction':
                return _erreur("La signature revient à la Direction.", INTERDIT)
            if c.statut == C.DE:
                c.statut = C.PCA if c.montant > calculs.reglage().seuil_pca else C.SIGNEE
            elif c.statut == C.PCA:
                premier = c.visas.filter(etape=C.DE, decision=Visa.Decision.SIGNEE).last()
                if premier and premier.auteur_id == request.user.id:
                    return _erreur("La deuxième signature revient à une autre personne de la Direction (PCA).")
                c.statut = C.SIGNEE
            else:
                return _erreur("La convention n'attend pas de signature.")
            decision = Visa.Decision.SIGNEE
            if c.statut == C.SIGNEE:
                c.date_signature = jour
                if p.etape == E.FORMALISATION:
                    p.etape = E.MISE_EN_OEUVRE
                    p.save()
        elif action == 'renvoyer':
            autorises = {C.RAF: FINANCES, C.DE: ('direction',), C.PCA: ('direction',)}.get(c.statut)
            if not autorises:
                return _erreur("La convention n'est pas dans le circuit.")
            if role not in autorises:
                return _erreur("Vous n'intervenez pas à cette étape.", INTERDIT)
            if not commentaire:
                return _erreur("Dites pourquoi la convention est renvoyée.")
            c.statut, decision = C.BROUILLON, Visa.Decision.RENVOYEE
        elif action == 'resilier':
            if role != 'direction':
                return _erreur("La résiliation revient à la Direction.", INTERDIT)
            if c.statut != C.SIGNEE:
                return _erreur("Seule une convention signée se résilie.")
            if not commentaire:
                return _erreur("Le motif de la résiliation est obligatoire.")
            c.statut, c.motif_resiliation, decision = C.RESILIEE, commentaire, Visa.Decision.RESILIEE
        else:
            return _erreur("Action inconnue.", status.HTTP_404_NOT_FOUND)
        c.save()
        Visa.objects.create(convention=c, etape=avant, decision=decision, auteur=request.user, commentaire=commentaire)
        return Response(fiche_convention(c, request))


# ─── Obligations, avenants, tranches, échéances ───────────────────────────────

class ObligationCreateView(generics.CreateAPIView):
    queryset, serializer_class, permission_classes = Obligation.objects.all(), ObligationSerializer, [SAISIR]


class ObligationDetailView(generics.RetrieveUpdateDestroyAPIView):
    queryset, serializer_class, permission_classes = Obligation.objects.select_related('convention'), ObligationSerializer, [SAISIR]

    def destroy(self, request, *args, **kwargs):
        if self.get_object().convention.statut in calculs.SIGNEES:
            return _erreur("Une obligation d'une convention signée ne se supprime pas : passez par un avenant.")
        return super().destroy(request, *args, **kwargs)


class ObligationVerifierView(APIView):
    """POST /api/partenariats/obligations/<id>/verifier/ — pièces de dépenses vérifiées (Finances, Direction)"""
    permission_classes = [PAYER]

    def post(self, request, pk):
        o = get_object_or_404(Obligation, pk=pk)
        if not o.faite:
            return _erreur("Le rapport n'est pas encore remis.")
        o.pieces_verifiees, o.verifie_par = True, request.user
        o.save()
        return Response(ObligationSerializer(o, context={'request': request}).data)


class AvenantCreateView(generics.CreateAPIView):
    """POST /api/partenariats/avenants/ — la nouvelle date de fin et le nouveau montant s'appliquent à la convention"""
    queryset, serializer_class, permission_classes = Avenant.objects.all(), AvenantSerializer, [DIRIGER]

    @transaction.atomic
    def perform_create(self, serializer):
        c = serializer.validated_data['convention']
        avenant = serializer.save(numero=c.avenants.count() + 1)
        if avenant.date_fin:
            c.date_fin = avenant.date_fin
        if avenant.montant is not None:
            c.montant = avenant.montant
        c.save()


class TrancheCreateView(generics.CreateAPIView):
    queryset, serializer_class, permission_classes = Tranche.objects.all(), TrancheSerializer, [SAISIR]

    def perform_create(self, serializer):
        serializer.save(numero=serializer.validated_data['convention'].tranches.count() + 1)


class TrancheDetailView(generics.RetrieveUpdateDestroyAPIView):
    queryset, serializer_class, permission_classes = Tranche.objects.select_related('convention', 'condition'), TrancheSerializer, [SAISIR]

    def destroy(self, request, *args, **kwargs):
        if self.get_object().statut != Tranche.Statut.PREVUE:
            return _erreur("Une tranche versée ne se supprime pas.")
        return super().destroy(request, *args, **kwargs)


class TrancheVerserView(APIView):
    """POST /api/partenariats/tranches/<id>/verser/ — tranche conditionnée au rapport (M31-04)"""
    permission_classes = [PAYER]

    @transaction.atomic
    def post(self, request, pk):
        t = get_object_or_404(Tranche.objects.select_for_update(of=('self',)).select_related('convention', 'condition'), pk=pk)
        if t.statut != Tranche.Statut.PREVUE:
            return _erreur("Cette tranche est déjà versée.")
        if t.convention.statut != C.SIGNEE:
            return _erreur("La convention n'est pas en vigueur.")
        if not calculs.condition_remplie(t):
            return _erreur("Le rapport qui conditionne cette tranche n'est pas remis, ou ses pièces de dépenses ne sont pas vérifiées.")
        t.statut, t.date_versement, t.verse_par = Tranche.Statut.VERSEE, date.today(), request.user
        t.save()
        return Response(TrancheSerializer(t).data)


class EcheancesView(APIView):
    """GET /api/partenariats/echeances/ — obligations à rendre (dont le plan de visibilité) et tranches à verser"""
    permission_classes = [LIRE]

    def get(self, request):
        jour = date.today()
        obligations = Obligation.objects.filter(convention__statut=C.SIGNEE, faite=False).select_related('convention__partenaire')
        tranches = Tranche.objects.filter(convention__statut=C.SIGNEE, statut=Tranche.Statut.PREVUE).select_related(
            'convention__partenaire', 'condition')
        return Response({
            'obligations': [{**ObligationSerializer(o).data, 'convention_reference': o.convention.reference,
                             'partenaire': o.convention.partenaire.nom, 'partenaire_id': o.convention.partenaire_id,
                             'alerte': calculs.alerte_obligation(o, jour)} for o in obligations],
            'tranches': [{**TrancheSerializer(t).data, 'convention_reference': t.convention.reference,
                          'partenaire': t.convention.partenaire.nom, 'condition_remplie': calculs.condition_remplie(t),
                          'bloquee': calculs.tranche_bloquee(t, jour)} for t in tranches.order_by('date_prevue')],
        })
