from datetime import date

from django.db import transaction
from django.shortcuts import get_object_or_404
from rest_framework import generics, status
from rest_framework.permissions import SAFE_METHODS, BasePermission
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.financements.models import Bailleur
from apps.opportunites.calculs import suivre_proposition
from apps.programmes.models import Programme
from apps.users.models import Utilisateur

from . import calculs
from .models import Avis, Contenu, Critere, LigneBudget, Modele, Proposition, Section, SectionModele
from .serializers import (AvisSerializer, ContenuSerializer, CritereSerializer, LigneBudgetSerializer, ModeleSerializer,
                          PropositionSerializer, SectionModeleSerializer, SectionSerializer)

PILOTAGE = ('direction', 'responsable', 'merl', 'finances')
REDACTION_VALIDEE = ('direction', 'responsable')  # valident les sections, tiennent modèles et bibliothèque
S = Proposition.Statut
ROLES_ETAPE = {S.PROGRAMMES: ('responsable', 'direction'), S.RAF: ('finances', 'direction'), S.DE: ('direction',)}
SUIVANTE = {S.PROGRAMMES: S.RAF, S.RAF: S.DE}


def droits(ecriture):
    """Lecture : le pilotage ; écriture : les rôles donnés."""
    class Droits(BasePermission):
        def has_permission(self, request, view):
            return request.user.is_authenticated and request.user.role in (PILOTAGE if request.method in SAFE_METHODS else ecriture)
    return Droits


REDIGER, TENIR = droits(PILOTAGE), droits(REDACTION_VALIDEE)


def _erreur(message, code=status.HTTP_400_BAD_REQUEST):
    return Response({'detail': message}, status=code)


# ─── Modèles et bibliothèque ──────────────────────────────────────────────────

class ModeleListCreateView(generics.ListCreateAPIView):
    queryset = Modele.objects.select_related('bailleur').prefetch_related('sections')
    serializer_class, permission_classes = ModeleSerializer, [TENIR]


class ModeleDetailView(generics.RetrieveUpdateDestroyAPIView):
    queryset = Modele.objects.select_related('bailleur').prefetch_related('sections')
    serializer_class, permission_classes = ModeleSerializer, [TENIR]


class SectionModeleListCreateView(generics.ListCreateAPIView):
    queryset, serializer_class, permission_classes = SectionModele.objects.all(), SectionModeleSerializer, [TENIR]


class SectionModeleDetailView(generics.RetrieveUpdateDestroyAPIView):
    queryset, serializer_class, permission_classes = SectionModele.objects.all(), SectionModeleSerializer, [TENIR]


class ContenuListCreateView(generics.ListCreateAPIView):
    """GET /api/propositions/contenus/?categorie=  ·  POST"""
    serializer_class, permission_classes = ContenuSerializer, [TENIR]

    def get_queryset(self):
        contenus, categorie = Contenu.objects.select_related('auteur'), self.request.query_params.get('categorie')
        return contenus.filter(categorie=categorie) if categorie else contenus

    def perform_create(self, serializer):
        serializer.save(auteur=self.request.user)


class ContenuDetailView(generics.RetrieveUpdateDestroyAPIView):
    queryset, serializer_class, permission_classes = Contenu.objects.select_related('auteur'), ContenuSerializer, [TENIR]


class ChoixView(APIView):
    """GET /api/propositions/choix/ — bailleurs, programmes et contributeurs possibles"""
    permission_classes = [REDIGER]

    def get(self, request):
        comptes = Utilisateur.objects.filter(is_active=True, role__in=PILOTAGE).order_by('last_name', 'first_name')
        return Response({'bailleurs': [{'id': b.id, 'nom': b.nom} for b in Bailleur.objects.order_by('nom')],
                         'programmes': [{'id': p.id, 'nom': p.nom} for p in Programme.objects.order_by('nom')],
                         'contributeurs': [{'id': c.id, 'nom': c.get_full_name() or c.username} for c in comptes]})


# ─── Propositions ─────────────────────────────────────────────────────────────

def _propositions():
    return Proposition.objects.select_related('bailleur', 'programme', 'modele', 'projet', 'redacteur')


def fiche(proposition):
    sections = list(proposition.sections.select_related('contributeur', 'validee_par'))
    lignes = list(proposition.lignes.all())
    return {**PropositionSerializer(proposition).data,
            'sections': SectionSerializer(sections, many=True).data,
            'lignes': LigneBudgetSerializer(lignes, many=True).data,
            'budget': calculs.budget(proposition, lignes),
            'controles': calculs.controles(proposition, sections, lignes),
            'criteres': CritereSerializer(proposition.criteres.select_related('coche_par'), many=True).data,
            'avis': AvisSerializer(proposition.avis.select_related('auteur'), many=True).data,
            'plafond_indirects': proposition.modele.plafond_indirects if proposition.modele else None}


class PropositionListCreateView(generics.ListCreateAPIView):
    """GET /api/propositions/propositions/?statut=  ·  POST (sections et liste de contrôle initialisées)"""
    serializer_class, permission_classes = PropositionSerializer, [REDIGER]

    def get_queryset(self):
        statut = self.request.query_params.get('statut')
        return _propositions().filter(statut=statut) if statut else _propositions()

    def list(self, request, *args, **kwargs):
        propositions = list(self.get_queryset().prefetch_related('lignes'))
        return Response([{**PropositionSerializer(p).data, 'demande': calculs.budget(p)['demande']} for p in propositions])

    @transaction.atomic
    def perform_create(self, serializer):
        calculs.initialiser(serializer.save(redacteur=self.request.user))


class PropositionDetailView(generics.RetrieveUpdateDestroyAPIView):
    """GET (fiche complète) / PATCH (en rédaction) / DELETE (en rédaction) /api/propositions/propositions/<id>/"""
    queryset, serializer_class, permission_classes = _propositions(), PropositionSerializer, [REDIGER]

    def retrieve(self, request, *args, **kwargs):
        return Response(fiche(self.get_object()))

    def update(self, request, *args, **kwargs):
        super().update(request, *args, **kwargs)
        return Response(fiche(self.get_object()))

    def destroy(self, request, *args, **kwargs):
        if self.get_object().statut != S.REDACTION or request.user.role not in REDACTION_VALIDEE:
            return _erreur("Seule une proposition en rédaction se supprime, par la Direction ou un responsable ; sinon, abandonnez-la.")
        return super().destroy(request, *args, **kwargs)


class PropositionActionView(APIView):
    """POST /api/propositions/propositions/<id>/<action>/ — circuit de validation et décision (M29-07, M29-09)"""
    permission_classes = [REDIGER]

    @transaction.atomic
    def post(self, request, pk, action):
        p = get_object_or_404(_propositions().select_for_update(of=('self',)), pk=pk)
        role, avant = request.user.role, p.statut
        commentaire = (request.data.get('commentaire') or '').strip()
        interdit = lambda message: _erreur(message, status.HTTP_403_FORBIDDEN)  # noqa: E731
        decision = None
        if action == 'transmettre':
            if p.statut != S.REDACTION:
                return _erreur("Seule une proposition en rédaction se transmet.")
            if not p.sections.exists() or p.sections.filter(date_validation__isnull=True).exists():
                return _erreur("Toutes les sections doivent être validées avant la transmission.")
            p.statut, decision = S.PROGRAMMES, Avis.Decision.TRANSMISE
        elif action in ('approuver', 'renvoyer', 'valider'):
            if p.statut not in ROLES_ETAPE:
                return _erreur("La proposition n'attend pas d'avis.")
            if role not in ROLES_ETAPE[p.statut]:
                return interdit(f"Cette étape revient au rôle prévu : {p.get_statut_display().lower()}.")
            if action == 'renvoyer':
                if not commentaire:
                    return _erreur("Dites pourquoi la proposition revient en rédaction.")
                p.statut, decision = S.REDACTION, Avis.Decision.RENVOYEE
            elif p.statut == S.DE:
                if action != 'valider':
                    return _erreur("Chez la DE, la proposition se valide ou se renvoie.")
                manques = calculs.manques_pour_validation(p)
                if manques:
                    return _erreur("Validation impossible : " + " ; ".join(manques) + ".")
                p.statut, decision = S.VALIDEE, Avis.Decision.VALIDEE
            else:
                if action != 'approuver':
                    return _erreur("Seule la DE valide la proposition.")
                p.statut, decision = SUIVANTE[p.statut], Avis.Decision.APPROUVEE
        elif action in ('soumettre', 'retenir', 'rejeter', 'abandonner'):
            if role != 'direction':
                return interdit("La soumission et la décision reviennent à la Direction.")
            if action == 'soumettre':
                if p.statut != S.VALIDEE:
                    return _erreur("Aucune soumission sans validation de la Direction.")
                p.statut, p.date_soumission, decision = S.SOUMISE, date.today(), Avis.Decision.SOUMISE
            elif action == 'retenir':
                if p.statut != S.SOUMISE:
                    return _erreur("Seule une proposition soumise peut être retenue.")
                calculs.convertir(p)
                p.statut, decision = S.RETENUE, Avis.Decision.RETENUE
            elif action == 'rejeter':
                if p.statut != S.SOUMISE:
                    return _erreur("Seule une proposition soumise peut être rejetée.")
                motifs, lecons = (request.data.get('motifs_rejet') or '').strip(), (request.data.get('lecons') or '').strip()
                if not motifs or not lecons:
                    return _erreur("Les motifs du rejet et les leçons apprises sont obligatoires.")
                p.statut, p.motifs_rejet, p.lecons, decision = S.REJETEE, motifs, lecons, Avis.Decision.REJETEE
            else:
                if p.statut in (S.SOUMISE, S.RETENUE, S.REJETEE, S.ABANDONNEE):
                    return _erreur("Une proposition soumise attend la décision du bailleur.")
                p.statut, decision = S.ABANDONNEE, Avis.Decision.ABANDONNEE
        else:
            return _erreur("Action inconnue.", status.HTTP_404_NOT_FOUND)
        p.save()
        Avis.objects.create(proposition=p, etape=avant, decision=decision, commentaire=commentaire, auteur=request.user)
        suivre_proposition(p)  # l'opportunité de veille liée (M30) suit soumission, décision et abandon
        return Response(fiche(p))


# ─── Sections, budget, liste de contrôle ──────────────────────────────────────

class SectionDetailView(generics.RetrieveUpdateAPIView):
    """PATCH texte, contributeur, échéance (en rédaction, section non validée)"""
    queryset = Section.objects.select_related('proposition', 'contributeur', 'validee_par')
    serializer_class, permission_classes = SectionSerializer, [REDIGER]


class SectionActionView(APIView):
    """POST /api/propositions/sections/<id>/valider|deverrouiller/"""
    permission_classes = [TENIR]

    def post(self, request, pk, action):
        section = get_object_or_404(Section.objects.select_related('proposition'), pk=pk)
        if section.proposition.statut != S.REDACTION:
            return _erreur("Les sections se valident en rédaction.")
        if action == 'valider':
            if not section.texte.strip():
                return _erreur("Une section vide ne se valide pas.")
            if calculs.depasse(section):
                return _erreur(f"La section dépasse sa limite de {section.limite} {section.get_unite_display()}.")
            section.validee_par, section.date_validation = request.user, date.today()
        elif action == 'deverrouiller':
            section.validee_par, section.date_validation = None, None
        else:
            return _erreur("Action inconnue.", status.HTTP_404_NOT_FOUND)
        section.save()
        return Response(SectionSerializer(section).data)


class LigneListCreateView(generics.ListCreateAPIView):
    queryset, serializer_class, permission_classes = LigneBudget.objects.all(), LigneBudgetSerializer, [REDIGER]


class LigneDetailView(generics.RetrieveUpdateDestroyAPIView):
    queryset, serializer_class, permission_classes = LigneBudget.objects.select_related('proposition'), LigneBudgetSerializer, [REDIGER]

    def destroy(self, request, *args, **kwargs):
        if self.get_object().proposition.statut != S.REDACTION:
            return _erreur("Le budget ne se modifie qu'en rédaction.")
        return super().destroy(request, *args, **kwargs)


class CritereListCreateView(generics.ListCreateAPIView):
    queryset, serializer_class, permission_classes = Critere.objects.all(), CritereSerializer, [REDIGER]


class CritereDetailView(generics.RetrieveUpdateDestroyAPIView):
    queryset, serializer_class, permission_classes = Critere.objects.select_related('proposition'), CritereSerializer, [REDIGER]

    def perform_update(self, serializer):
        coche = serializer.validated_data.get('coche', serializer.instance.coche)
        serializer.save(coche_par=self.request.user if coche else None, date_coche=date.today() if coche else None)

    def destroy(self, request, *args, **kwargs):
        if self.get_object().proposition.statut != S.REDACTION:
            return _erreur("La liste de contrôle se modifie en rédaction.")
        return super().destroy(request, *args, **kwargs)
