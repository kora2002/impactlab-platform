import os
from datetime import date

from django.contrib.auth import get_user_model
from django.contrib.auth.hashers import make_password
from django.db import transaction
from django.http import FileResponse
from django.shortcuts import get_object_or_404
from rest_framework import generics, status
from rest_framework.permissions import SAFE_METHODS, AllowAny, BasePermission, IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from apps.consultants.models import Intervenant
from apps.decaissements.models import Fournisseur, numero_suivant
from apps.gouvernance.models import Mandat, Resolution, Reunion
from apps.notifications.services import notifier

from . import regles
from .models import Alerte, Declaration, Formation, Habilitation, Message, Piece, Signature
from .serializers import (AlerteListSerializer, AlerteModifSerializer, AlerteSerializer, AuditionSerializer,
                          DeclarationSerializer, FormationSerializer, HabilitationSerializer, SignalementSerializer,
                          suivi, verifier_fichiers)

INTROUVABLE = "Numéro de suivi ou code secret incorrect."


class Direction(BasePermission):
    def has_permission(self, request, view):
        return request.user.is_authenticated and request.user.role == 'direction'


class Habilite(BasePermission):
    def has_permission(self, request, view):
        return regles.habilite(request.user)


class DirectionOuHabilite(BasePermission):
    def has_permission(self, request, view):
        return request.user.is_authenticated and (request.user.role == 'direction' or regles.habilite(request.user))


class LectureConnecteEcritureDirection(BasePermission):
    def has_permission(self, request, view):
        return request.user.is_authenticated and (request.method in SAFE_METHODS or request.user.role == 'direction')


def _erreur(message, code=status.HTTP_400_BAD_REQUEST):
    return Response({'detail': message}, status=code)


def _annee(request):
    try:
        return int(request.query_params.get('annee') or date.today().year)
    except ValueError:
        return date.today().year


# ─── Canal public, sans connexion (M21-01) ────────────────────────────────────

class Public(APIView):
    authentication_classes = []  # un jeton périmé ne doit pas fermer la porte au lanceur
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]


class SignalementView(Public):
    """POST /api/ethique/signalements/ — dépôt d'une alerte ; répond le numéro de suivi et le code, montré une fois"""
    throttle_scope = 'signalement'

    def post(self, request):
        serializer = SignalementSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        fichiers = verifier_fichiers(request.FILES.getlist('fichiers'))
        code = regles.nouveau_code()
        with transaction.atomic():
            alerte = serializer.save(numero=numero_suivant(Alerte, 'numero', 'AL'), code_hache=make_password(regles.normaliser(code)))
            for fichier in fichiers:
                Piece.objects.create(alerte=alerte, fichier=fichier, libelle=fichier.name[:200])
        notifier(regles.destinataires(alerte), "Nouvelle alerte éthique",
                 f"{alerte.numero} : accusé de réception attendu sous {regles.DELAI_ACCUSE} jours ouvrés.", f"/ethique/alertes/{alerte.pk}")
        return Response({'numero': alerte.numero, 'code': code}, status=status.HTTP_201_CREATED)


class SuiviSignalementView(Public):
    """POST /api/ethique/signalements/suivi/ {numero, code} — état de l'alerte et échanges avec le référent"""
    throttle_scope = 'suivi_alerte'

    def post(self, request):
        alerte = regles.retrouver(request.data.get('numero'), request.data.get('code'))
        return Response(suivi(alerte)) if alerte else _erreur(INTROUVABLE, status.HTTP_404_NOT_FOUND)


class MessageSignalementView(Public):
    """POST /api/ethique/signalements/message/ {numero, code, texte, fichiers} — complément du lanceur"""
    throttle_scope = 'suivi_alerte'

    def post(self, request):
        alerte = regles.retrouver(request.data.get('numero'), request.data.get('code'))
        if alerte is None:
            return _erreur(INTROUVABLE, status.HTTP_404_NOT_FOUND)
        if alerte.statut == Alerte.Statut.CLOSE:
            return _erreur("Cette alerte est close : déposez un nouveau signalement si besoin.")
        texte, fichiers = str(request.data.get('texte') or '').strip()[:10000], verifier_fichiers(request.FILES.getlist('fichiers'))
        if not texte and not fichiers:
            return _erreur("Écrivez un message ou joignez une pièce.")
        with transaction.atomic():
            if texte:
                Message.objects.create(alerte=alerte, texte=texte)
            for fichier in fichiers:
                Piece.objects.create(alerte=alerte, fichier=fichier, libelle=fichier.name[:200])
        notifier(regles.destinataires(alerte), "Alerte éthique : nouvel élément du lanceur", alerte.numero, f"/ethique/alertes/{alerte.pk}")
        return Response(suivi(alerte))


# ─── Mon espace, documents, signatures ────────────────────────────────────────

def _documents(request):
    r = regles.reglage()
    return {cle: request.build_absolute_uri(fichier.url) if fichier else None
            for cle, fichier in (('code', r.code_ethique), ('peas', r.politique_peas))}


class ReglageView(APIView):
    """GET / PUT /api/ethique/reglage/ — code éthique et politique PEAS (fichiers déposés par la Direction)"""
    permission_classes = [LectureConnecteEcritureDirection]

    def get(self, request):
        return Response(_documents(request))

    def put(self, request):
        r = regles.reglage()
        for cle, champ in (('code', 'code_ethique'), ('peas', 'politique_peas')):
            if request.FILES.get(cle):
                fichier = verifier_fichiers([request.FILES[cle]])[0]
                setattr(r, champ, fichier)
        r.save()
        return Response(_documents(request))


class MoiView(APIView):
    """GET /api/ethique/moi/ — mes signatures, déclarations et formations de l'année"""
    permission_classes = [IsAuthenticated]

    def get(self, request):
        annee, moi = date.today().year, request.user
        habilitation = Habilitation.objects.filter(compte=moi).first()
        declarations = Declaration.objects.filter(compte=moi).select_related('resolution', 'fournisseur', 'intervenant')
        return Response({
            'annee': annee, 'documents': _documents(request),
            'signatures': {s.document: s.date for s in Signature.objects.filter(compte=moi, annee=annee)},
            'declaration_annuelle': declarations.filter(type=Declaration.Type.ANNUELLE, annee=annee).exists(),
            'declarations': DeclarationSerializer(declarations, many=True).data,
            'formations': FormationSerializer(Formation.objects.filter(compte=moi), many=True).data,
            'habilitation': habilitation.get_qualite_display() if habilitation else None,
        })


class SignatureView(APIView):
    """POST /api/ethique/signatures/ {document} — signature de l'année en cours (M21-06)"""
    permission_classes = [IsAuthenticated]

    def post(self, request):
        document, annee = request.data.get('document'), date.today().year
        if document not in Signature.Document.values:
            return _erreur("Document attendu : code ou peas.")
        if not _documents(request)[document]:
            return _erreur("Ce document n'est pas encore déposé par la Direction.")
        _, cree = Signature.objects.get_or_create(compte=request.user, annee=annee, document=document)
        if not cree:
            return _erreur(f"Vous avez déjà signé ce document pour {annee}.")
        return Response({'document': document, 'annee': annee}, status=status.HTTP_201_CREATED)


# ─── Habilitations et comptes ─────────────────────────────────────────────────

class HabilitationListCreateView(generics.ListCreateAPIView):
    """GET / POST /api/ethique/habilitations/ — référent et comité d'éthique, désignés par la Direction"""
    permission_classes = [Direction]
    serializer_class = HabilitationSerializer
    queryset = Habilitation.objects.select_related('compte', 'accorde_par')
    pagination_class = None

    def perform_create(self, serializer):
        serializer.save(accorde_par=self.request.user)


class HabilitationDetailView(generics.DestroyAPIView):
    permission_classes = [Direction]
    queryset = Habilitation.objects.all()


class ComptesView(APIView):
    """GET /api/ethique/comptes/ — comptes actifs, pour les mis en cause, les habilitations et les formations"""
    permission_classes = [DirectionOuHabilite]

    def get(self, request):
        comptes = get_user_model().objects.filter(is_active=True).order_by('last_name', 'first_name', 'username')
        return Response([{'id': c.id, 'nom': regles.nom(c), 'role': c.get_role_display()} for c in comptes])


# ─── Alertes (référent et comité, M21-02 à 04) ────────────────────────────────

def _alerte(request, pk):
    return get_object_or_404(regles.alertes_visibles(request.user), pk=pk)


def _fiche(alerte):
    alerte = Alerte.objects.prefetch_related('messages__auteur', 'pieces__deposee_par', 'auditions__auteur', 'mis_en_cause').get(pk=alerte.pk)
    return Response(AlerteSerializer(alerte).data)


class AlerteListView(generics.ListAPIView):
    """GET /api/ethique/alertes/?statut= — registre, sans les alertes où le lecteur est mis en cause"""
    permission_classes = [Habilite]
    serializer_class = AlerteListSerializer

    def get_queryset(self):
        alertes = regles.alertes_visibles(self.request.user)
        statut = self.request.query_params.get('statut')
        return alertes.filter(statut=statut) if statut else alertes


class AlerteDetailView(APIView):
    """GET / PATCH /api/ethique/alertes/<id>/ — fiche d'enquête ; PATCH : mesures conservatoires, mis en cause"""
    permission_classes = [Habilite]

    def get(self, request, pk):
        alerte = _alerte(request, pk)
        regles.journal(alerte, request.user, regles.CONSULTATION)
        return _fiche(alerte)

    def patch(self, request, pk):
        alerte = _alerte(request, pk)
        serializer = AlerteModifSerializer(alerte, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        champs = {'mesures_conservatoires': 'mesures conservatoires', 'mis_en_cause': 'personnes mises en cause'}
        regles.journal(alerte, request.user, "Modification : " + ", ".join(v for k, v in champs.items() if k in request.data))
        return _fiche(alerte)


class AlerteActionView(APIView):
    """POST /api/ethique/alertes/<id>/accuser|statuer|conclure|decider|recours|clore/"""
    permission_classes = [Habilite]

    def post(self, request, pk, action):
        if action not in regles.ACTIONS:
            return _erreur("Action inconnue.", status.HTTP_404_NOT_FOUND)
        alerte = _alerte(request, pk)
        with transaction.atomic():
            libelle = regles.ACTIONS[action](alerte, request.user, request.data)
            regles.journal(alerte, request.user, libelle)
        return _fiche(alerte)


class AlerteMessageView(APIView):
    """POST /api/ethique/alertes/<id>/messages/ {texte} — message au lanceur, lu sur sa page de suivi"""
    permission_classes = [Habilite]

    def post(self, request, pk):
        alerte, texte = _alerte(request, pk), str(request.data.get('texte') or '').strip()
        if alerte.statut == Alerte.Statut.CLOSE:
            return _erreur("Cette alerte est close.")
        if not texte:
            return _erreur("Écrivez le message.")
        Message.objects.create(alerte=alerte, auteur=request.user, texte=texte)
        regles.journal(alerte, request.user, "Message au lanceur")
        return _fiche(alerte)


class AlertePieceView(APIView):
    """POST /api/ethique/alertes/<id>/pieces/ {fichier, libelle} — preuve versée au dossier"""
    permission_classes = [Habilite]

    def post(self, request, pk):
        alerte, fichier = _alerte(request, pk), request.FILES.get('fichier')
        if fichier is None:
            return _erreur("Joignez le fichier.")
        verifier_fichiers([fichier])
        libelle = str(request.data.get('libelle') or '').strip()[:200] or fichier.name[:200]
        Piece.objects.create(alerte=alerte, fichier=fichier, libelle=libelle, deposee_par=request.user)
        regles.journal(alerte, request.user, f"Pièce versée : {libelle}")
        return _fiche(alerte)


class PieceView(APIView):
    """GET /api/ethique/pieces/<id>/ — téléchargement d'une pièce, inscrit au journal"""
    permission_classes = [Habilite]

    def get(self, request, pk):
        piece = get_object_or_404(Piece.objects.filter(alerte__in=regles.alertes_visibles(request.user)), pk=pk)
        regles.journal(piece.alerte, request.user, f"Ouverture de la pièce : {piece.libelle}")
        return FileResponse(piece.fichier.open('rb'), as_attachment=True, filename=os.path.basename(piece.fichier.name))


class AlerteAuditionView(APIView):
    """POST /api/ethique/alertes/<id>/auditions/ — compte rendu d'audition"""
    permission_classes = [Habilite]

    def post(self, request, pk):
        alerte = _alerte(request, pk)
        if alerte.statut not in (Alerte.Statut.ENQUETE, Alerte.Statut.CONCLUE):
            return _erreur("Les auditions se notent pendant l'enquête.")
        serializer = AuditionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save(alerte=alerte, auteur=request.user)
        regles.journal(alerte, request.user, f"Audition notée : {serializer.instance.personne}")
        return _fiche(alerte)


class StatistiquesView(APIView):
    """GET /api/ethique/statistiques/?annee= — chiffres anonymisés (M21-04)"""
    permission_classes = [DirectionOuHabilite]

    def get(self, request):
        return Response(regles.statistiques(_annee(request)))


# ─── Conflits d'intérêts (M21-05) ─────────────────────────────────────────────

class DeclarationListCreateView(generics.ListCreateAPIView):
    """GET / POST /api/ethique/declarations/?type=&annee= — toutes pour la Direction et les habilités, les siennes sinon"""
    permission_classes = [IsAuthenticated]
    serializer_class = DeclarationSerializer

    def get_queryset(self):
        declarations = Declaration.objects.select_related('compte', 'mandat__organe', 'resolution', 'fournisseur', 'intervenant')
        utilisateur, params = self.request.user, self.request.query_params
        if utilisateur.role != 'direction' and not regles.habilite(utilisateur):
            declarations = declarations.filter(compte=utilisateur)
        if params.get('type'):
            declarations = declarations.filter(type=params['type'])
        if params.get('annee'):
            declarations = declarations.filter(annee=_annee(self.request))
        return declarations

    def perform_create(self, serializer):
        mandat = serializer.validated_data.get('mandat')
        serializer.save(compte=None if mandat else self.request.user, saisie_par=self.request.user)


class DeclarationDetailView(generics.DestroyAPIView):
    """DELETE : erreur de saisie, par la Direction seule — le déclarant ne lève pas lui-même son exclusion"""
    permission_classes = [Direction]
    queryset = Declaration.objects.all()


class DeclarationOptionsView(APIView):
    """GET /api/ethique/declarations/options/ — objets possibles d'une déclaration ponctuelle"""
    permission_classes = [IsAuthenticated]

    def get(self, request):
        options = {'fournisseurs': list(Fournisseur.objects.values('id', 'nom')),
                   'intervenants': list(Intervenant.objects.values('id', 'nom').order_by('nom'))}
        if request.user.role == 'direction' or regles.habilite(request.user):
            options['mandats'] = [{'id': m.id, 'nom': str(m)} for m in
                                  Mandat.objects.filter(statut__in=Mandat.VOTANTS).select_related('organe')]
            options['resolutions'] = [{'id': r.id, 'nom': f"{r.numero} — {r.libelle}"} for r in
                                      Resolution.objects.exclude(reunion__statut=Reunion.Statut.TENUE)]
        return Response(options)


# ─── Campagne et formations (M21-06, 07) ──────────────────────────────────────

class CampagneView(APIView):
    """GET /api/ethique/campagne/?annee= — signatures, déclarations annuelles et formations PEAS, compte par compte"""
    permission_classes = [DirectionOuHabilite]

    def get(self, request):
        return Response({**regles.campagne(_annee(request)), 'documents': _documents(request)})


class FormationListCreateView(generics.ListCreateAPIView):
    """GET / POST /api/ethique/formations/?annee= — formations notées par la Direction ou le référent"""
    permission_classes = [DirectionOuHabilite]
    serializer_class = FormationSerializer

    def get_queryset(self):
        return Formation.objects.filter(date__year=_annee(self.request)).select_related('compte')

    def perform_create(self, serializer):
        serializer.save(saisie_par=self.request.user)


class FormationDetailView(generics.DestroyAPIView):
    permission_classes = [DirectionOuHabilite]
    queryset = Formation.objects.all()
