from datetime import date

from django.db.models import ProtectedError, Q
from django.shortcuts import get_object_or_404
from django.utils.dateparse import parse_date
from rest_framework import generics, status
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.projets.models import Projet
from apps.comptabilite.models import CompteTresorerie
from apps.users.permissions import EstFinancesOuDirection, LecturePilotageEcritureFinances

from . import fiches, regles
from .models import BonCommande, FicheDepense, Fournisseur, LigneBudgetaire, LigneDepense, MouvementCaisse, Offre, Paiement, Requisition, RetourMonnaie
from .serializers import FournisseurSerializer, LigneBudgetaireSerializer, RequisitionSerializer, fiche, fiche_depense, fiche_depense_liste, impression

VOIENT_TOUT = ['direction', 'finances']


def requisitions_visibles(utilisateur):
    """La direction et les finances voient toutes les demandes, les autres leurs propres demandes."""
    requisitions = Requisition.objects.select_related('projet', 'activite', 'demandeur')
    return requisitions if utilisateur.role in VOIENT_TOUT else requisitions.filter(demandeur=utilisateur)


class ProjetsView(APIView):
    """GET /api/decaissements/projets/ : projets et activités où imputer une demande (tout utilisateur connecté)."""
    permission_classes = [IsAuthenticated]

    def get(self, request):
        projets = Projet.objects.prefetch_related('activites', 'lignes_budgetaires').order_by('code')
        return Response([{'id': projet.id, 'libelle': f"{projet.code} {projet.intitule}",
                          'activites': [{'id': a.id, 'libelle': a.libelle} for a in projet.activites.all()],
                          # Code et libellé seulement : les montants restent réservés au pilotage
                          'lignes': [{'id': l.id, 'libelle': f"{l.code} {l.libelle}"} for l in projet.lignes_budgetaires.all()]}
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
        p = request.query_params
        requisitions = requisitions_visibles(request.user).prefetch_related('besoins')
        statuts = [s for s in (p.get('statut') or '').split(',') if s]
        if statuts:
            requisitions = requisitions.filter(statut__in=statuts)
        if p.get('projet'):
            requisitions = requisitions.filter(projet_id=p['projet'])
        if p.get('a_traiter'):
            # Même file que la cloche : ce sur quoi la personne connectée peut agir
            ids = [ligne['id'] for ligne in regles.a_traiter(requisitions, request.user)]
            requisitions = requisitions.filter(id__in=ids)
        q = (p.get('q') or '').strip()
        if q:
            requisitions = requisitions.filter(
                Q(reference__icontains=q) | Q(objet__icontains=q)
                | Q(demandeur__first_name__icontains=q) | Q(demandeur__last_name__icontains=q)
                | Q(demandeur__username__icontains=q)
            )
        # Ordre explicite : une liste non ordonnée rend la pagination instable
        requisitions = requisitions.order_by('updated_at' if p.get('a_traiter') else '-created_at')
        page = self.paginate_queryset(requisitions)
        lignes = page if page is not None else requisitions
        donnees = [{
            'id': r.id, 'reference': r.reference, 'objet': r.objet, 'statut': r.statut,
            'statut_libelle': r.get_statut_display(), 'projet_libelle': f"{r.projet.code} {r.projet.intitule}",
            'demandeur_nom': r.demandeur.get_full_name() or r.demandeur.username,
            'total': regles.montant_total(r.besoins.all()), 'created_at': r.created_at,
        } for r in lignes]
        if page is not None:
            return self.get_paginated_response(donnees)
        return Response(donnees)

    def perform_create(self, serializer):
        serializer.save(demandeur=self.request.user)

    def create(self, request, *args, **kwargs):
        reponse = super().create(request, *args, **kwargs)
        reponse.data = fiche(Requisition.objects.get(pk=reponse.data['id']), request.user)
        return reponse


class RequisitionCompteursView(APIView):
    """GET /api/decaissements/requisitions/compteurs/?projet= : effectifs par statut et file à traiter."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        requetes = requisitions_visibles(request.user)
        if request.query_params.get('projet'):
            requetes = requetes.filter(projet_id=request.query_params['projet'])
        statuts = {code: requetes.filter(statut=code).count() for code, _ in Requisition.Statut.choices}
        return Response({'statuts': statuts, 'a_traiter': len(regles.a_traiter(requetes, request.user))})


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
        arguments = {cle: request.data[cle] for cle in regles.PARAMETRES[action] if cle in request.data}
        regles.ACTIONS[action](requisition, request.user, **arguments)
        requisition.refresh_from_db()
        return Response(fiche(requisition, request.user))


# ─── Lot D2 : fournisseurs et offres ──────────────────────────────────────────

class FournisseurListCreateView(generics.ListCreateAPIView):
    """GET/POST /api/decaissements/fournisseurs/ (finances et direction)"""
    serializer_class, permission_classes = FournisseurSerializer, [EstFinancesOuDirection]
    queryset = Fournisseur.objects.all()


class FournisseurDetailView(generics.RetrieveUpdateAPIView):
    serializer_class, permission_classes = FournisseurSerializer, [EstFinancesOuDirection]
    queryset = Fournisseur.objects.all()


class OffreCreateView(APIView):
    """POST /api/decaissements/requisitions/<id>/offres/ : fournisseur, montant, délai."""
    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        requisition = get_object_or_404(requisitions_visibles(request.user), pk=pk)
        regles.ajouter_offre(requisition, request.user, request.data.get('fournisseur'),
                             request.data.get('montant'), request.data.get('delai', ''))
        return Response(fiche(requisition, request.user), status=status.HTTP_201_CREATED)


class OffreDeleteView(APIView):
    """DELETE /api/decaissements/offres/<id>/"""
    permission_classes = [IsAuthenticated]

    def delete(self, request, pk):
        offre = get_object_or_404(Offre.objects.filter(requisition__in=requisitions_visibles(request.user)), pk=pk)
        requisition = offre.requisition
        regles.retirer_offre(offre, request.user)
        return Response(fiche(requisition, request.user))


# ─── Lot D3 : caisse ──────────────────────────────────────────────────────────

class CaisseView(APIView):
    """GET /api/decaissements/caisse/ : solde, alertes, brouillard  ·  POST : approvisionnement (montant, libellé)."""
    permission_classes = [EstFinancesOuDirection]

    def get(self, request):
        solde = regles.solde_caisse()
        return Response({
            'solde': solde, 'alertes': regles.alertes_caisse(solde),
            'fonds': regles.FONDS_DE_CAISSE, 'plafond': regles.PLAFOND_CAISSE, 'seuil_especes': regles.SEUIL_ESPECES,
            'mouvements': [{
                'id': m.id, 'numero': m.numero, 'date': m.date, 'sens': m.sens, 'montant': m.montant, 'libelle': m.libelle,
                'requisition': m.requisition_id, 'auteur': m.auteur.get_full_name() or m.auteur.username,
            } for m in MouvementCaisse.objects.select_related('auteur')[:200]],
        })

    def post(self, request):
        if request.user.role != 'finances':
            return Response({'detail': "Seule l'équipe finance approvisionne la caisse."}, status=status.HTTP_403_FORBIDDEN)
        regles.approvisionner(request.user, request.data.get('montant'), request.data.get('libelle', ''))
        return self.get(request)


# ─── Cockpit ──────────────────────────────────────────────────────────────────

class ATraiterView(APIView):
    """GET /api/decaissements/a-traiter/ : les demandes qui attendent une action de la personne connectée."""
    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response(regles.a_traiter(requisitions_visibles(request.user).select_related('demandeur'), request.user))


class CockpitView(APIView):
    """GET /api/decaissements/cockpit/?projet= : exécution budgétaire, délais, caisse et file à traiter."""
    permission_classes = [EstFinancesOuDirection]

    def get(self, request):
        projet = request.query_params.get('projet')
        lignes = LigneBudgetaire.objects.all()
        payees = Paiement.objects.filter(date_execution__isnull=False).select_related('requisition').prefetch_related('requisition__decisions')
        if projet:
            lignes, payees = lignes.filter(projet_id=projet), payees.filter(requisition__projet_id=projet)

        par_ligne = [{'id': l.id, 'code': l.code, 'libelle': l.libelle, **regles.situation(l)} for l in lignes]
        cles = ['prevu', 'reserve', 'engage', 'liquide', 'paye', 'disponible']
        totaux = {cle: sum(l[cle] for l in par_ligne) for cle in cles}

        # Payé par mois sur les six derniers mois, du plus ancien au plus récent
        aujourd_hui = date.today()
        mois = [(aujourd_hui.year + (aujourd_hui.month - 1 - i) // 12, (aujourd_hui.month - 1 - i) % 12 + 1) for i in range(5, -1, -1)]
        paye_par_mois = [{'mois': f"{a}-{m:02d}",
                          'montant': sum(p.montant for p in payees if (p.date_execution.year, p.date_execution.month) == (a, m))}
                         for a, m in mois]
        delais = [regles.delai_traitement(p) for p in payees]
        # Un paiement antérieur à sa demande est impossible (import ou jeu de démonstration) :
        # il tirerait la moyenne vers le bas. On la calcule sur les délais cohérents et on signale l'écart.
        coherents = [delai for delai in delais if delai >= 0]

        requisitions = requisitions_visibles(request.user)
        if projet:
            requisitions = requisitions.filter(projet_id=projet)
        solde = regles.solde_caisse()
        return Response({
            'totaux': totaux, 'par_ligne': par_ligne, 'paye_par_mois': paye_par_mois,
            'delai_moyen': round(sum(coherents) / len(coherents), 1) if coherents else None,
            'nb_payees': len(delais),
            'delais_incoherents': len(delais) - len(coherents),
            'nb_bons': BonCommande.objects.filter(requisition__in=requisitions).count(),
            'a_traiter': regles.a_traiter(requisitions.select_related('demandeur'), request.user),
            'caisse': {'solde': solde, 'alertes': regles.alertes_caisse(solde),
                       'fonds': regles.FONDS_DE_CAISSE, 'plafond': regles.PLAFOND_CAISSE},
        })


# ─── Lot D4 : fiche de suivi et de justification des dépenses (CDC §8.5) ──────

def fiches_visibles(utilisateur):
    """La Direction et les Finances voient tout ; les autres leur fiche et celles de leurs demandes."""
    fiches = FicheDepense.objects.select_related('requisition__projet', 'requisition__activite', 'beneficiaire', 'paiement',
                                                 'cloturee_par')
    if utilisateur.role in VOIENT_TOUT:
        return fiches
    return fiches.filter(Q(beneficiaire=utilisateur) | Q(requisition__demandeur=utilisateur))


def _fiche_visible(utilisateur, pk):
    return get_object_or_404(fiches_visibles(utilisateur), pk=pk)


class RequisitionImpressionView(APIView):
    """GET /api/decaissements/requisitions/<id>/impression/ : données des documents de décaissement à imprimer."""
    permission_classes = [IsAuthenticated]

    def get(self, request, pk):
        return Response(impression(get_object_or_404(requisitions_visibles(request.user), pk=pk)))


class RequisitionFicheView(APIView):
    """POST /api/decaissements/requisitions/<id>/fiche/ : ouvre la fiche d'un décaissement payé."""
    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        requisition = get_object_or_404(requisitions_visibles(request.user), pk=pk)
        fiche = fiches.creer(requisition, request.user, request.data)
        return Response(fiche_depense(fiche, request.user), status=status.HTTP_201_CREATED)


class FicheListView(APIView):
    """GET /api/decaissements/fiches/?statut=&projet=&requisition= : les fiches visibles."""
    permission_classes = [IsAuthenticated]

    def get(self, request):
        p = request.query_params
        requetes = fiches_visibles(request.user).prefetch_related('lignes', 'retours', 'complements__requisition__besoins')
        if p.get('statut'):
            requetes = requetes.filter(statut__in=[s for s in p['statut'].split(',') if s])
        if p.get('projet'):
            requetes = requetes.filter(requisition__projet_id=p['projet'])
        if p.get('requisition'):
            requetes = requetes.filter(requisition_id=p['requisition'])
        return Response([fiche_depense_liste(fiche) for fiche in requetes])


class ComptesTresorerieView(APIView):
    """GET /api/decaissements/tresorerie/ : comptes actifs où déclarer un retour de monnaie (tout utilisateur)."""
    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response([{'id': compte.id, 'libelle': compte.libelle, 'type': compte.type}
                         for compte in CompteTresorerie.objects.filter(actif=True)])


class EtatJustificationsView(APIView):
    """GET /api/decaissements/etats/justifications/?projet=&beneficiaire=&du=&au= : état CDC §14."""
    permission_classes = [EstFinancesOuDirection]

    def get(self, request):
        p = request.query_params
        requetes = FicheDepense.objects.select_related('requisition__projet', 'beneficiaire', 'paiement').prefetch_related(
            'lignes', 'retours', 'complements__requisition__paiement')
        if p.get('projet'):
            requetes = requetes.filter(requisition__projet_id=p['projet'])
        if p.get('beneficiaire'):
            requetes = requetes.filter(beneficiaire_id=p['beneficiaire'])
        du, au = parse_date(p.get('du') or ''), parse_date(p.get('au') or '')
        if du:
            requetes = requetes.filter(requisition__paiement__date_execution__gte=du)
        if au:
            requetes = requetes.filter(requisition__paiement__date_execution__lte=au)
        return Response({
            **fiches.etat_justifications(requetes.order_by('reference')),
            'filtres': {'projet': p.get('projet') or '', 'beneficiaire': p.get('beneficiaire') or '',
                        'du': du and du.isoformat(), 'au': au and au.isoformat()},
        })


class FicheDetailView(APIView):
    """GET /api/decaissements/fiches/<id>/"""
    permission_classes = [IsAuthenticated]

    def get(self, request, pk):
        return Response(fiche_depense(_fiche_visible(request.user, pk), request.user))


class FicheLigneView(APIView):
    """POST /api/decaissements/fiches/<id>/lignes/ : ajoute une dépense justifiée."""
    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        fiche = _fiche_visible(request.user, pk)
        fiches.ajouter_ligne(fiche, request.user, request.data)
        return Response(fiche_depense(fiche, request.user), status=status.HTTP_201_CREATED)


class LigneDepenseDeleteView(APIView):
    """DELETE /api/decaissements/lignes-depense/<id>/"""
    permission_classes = [IsAuthenticated]

    def delete(self, request, pk):
        ligne = get_object_or_404(LigneDepense, pk=pk)
        fiche = ligne.fiche
        if not fiches.peut_voir(fiche, request.user):
            return Response({'detail': "Cette dépense ne vous est pas accessible."}, status=status.HTTP_404_NOT_FOUND)
        fiches.supprimer_ligne(ligne, request.user)
        return Response(fiche_depense(fiche, request.user))


class FicheActionView(APIView):
    """POST /api/decaissements/fiches/<id>/<action>/ : soumettre, verifier, cloturer."""
    permission_classes = [IsAuthenticated]
    ACTIONS = {'soumettre': fiches.soumettre, 'verifier': fiches.verifier}

    def post(self, request, pk, action):
        if action not in self.ACTIONS and action != 'cloturer':
            return Response({'detail': "Action inconnue."}, status=status.HTTP_404_NOT_FOUND)
        fiche = _fiche_visible(request.user, pk)
        if action == 'cloturer':
            fiches.cloturer(fiche, request.user, derogation=bool(request.data.get('derogation')),
                            motif=request.data.get('motif', ''))
        else:
            self.ACTIONS[action](fiche, request.user)
        fiche.refresh_from_db()
        return Response(fiche_depense(fiche, request.user))


class FicheComplementView(APIView):
    """POST /api/decaissements/fiches/<id>/complements/ : nouvelle demande de décaissement complémentaire."""
    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        fiche = _fiche_visible(request.user, pk)
        fiches.demander_complement(fiche, request.user, request.data)
        fiche.refresh_from_db()
        return Response(fiche_depense(fiche, request.user), status=status.HTTP_201_CREATED)


class FicheRetourView(APIView):
    """POST /api/decaissements/fiches/<id>/retours/ : déclare un retour de monnaie (fichier facultatif)."""
    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        fiche = _fiche_visible(request.user, pk)
        # Un formulaire multipart arrive en QueryDict : on reprend les valeurs une à une, fichier compris
        donnees = request.data.dict() if hasattr(request.data, 'dict') else dict(request.data)
        donnees['preuve'] = request.FILES.get('preuve') or ''
        fiches.declarer_retour(fiche, request.user, donnees)
        return Response(fiche_depense(fiche, request.user), status=status.HTTP_201_CREATED)


class RetourConfirmerView(APIView):
    """POST /api/decaissements/retours/<id>/confirmer/ : encaisse le retour et propose son écriture."""
    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        retour = get_object_or_404(RetourMonnaie.objects.select_related('fiche'), pk=pk)
        if not fiches.peut_voir(retour.fiche, request.user):
            return Response({'detail': "Ce retour ne vous est pas accessible."}, status=status.HTTP_404_NOT_FOUND)
        fiches.confirmer_retour(retour, request.user)
        fiche = retour.fiche
        fiche.refresh_from_db()
        return Response(fiche_depense(fiche, request.user))
