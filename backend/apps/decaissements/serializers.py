from django.db import transaction
from rest_framework import serializers

from . import regles
from .models import Fournisseur, LigneBesoin, LigneBudgetaire, Requisition, RetourMonnaie


class LigneBudgetaireSerializer(serializers.ModelSerializer):
    situation = serializers.SerializerMethodField()

    class Meta:
        model = LigneBudgetaire
        fields = ['id', 'projet', 'convention', 'code', 'libelle', 'montant_prevu', 'situation']

    def get_situation(self, ligne):
        return regles.situation(ligne)

    def validate(self, donnees):
        convention, projet = donnees.get('convention'), donnees.get('projet') or getattr(self.instance, 'projet', None)
        if convention and convention.projet_id != projet.id:
            raise serializers.ValidationError({'convention': "Cette convention ne finance pas ce projet."})
        return donnees


class FournisseurSerializer(serializers.ModelSerializer):
    class Meta:
        model = Fournisseur
        fields = '__all__'


class LigneBesoinSerializer(serializers.ModelSerializer):
    montant = serializers.IntegerField(read_only=True)

    class Meta:
        model = LigneBesoin
        fields = ['id', 'designation', 'quantite', 'prix_unitaire', 'premier_mois', 'nb_mois', 'montant']


class RequisitionSerializer(serializers.ModelSerializer):
    """Création et modification d'une demande au brouillon, besoins compris (ils sont remplacés en bloc)."""
    besoins = LigneBesoinSerializer(many=True)

    class Meta:
        model = Requisition
        fields = ['id', 'reference', 'projet', 'activite', 'objet', 'justification', 'statut', 'besoins']
        read_only_fields = ['reference', 'statut']

    def validate(self, donnees):
        projet = donnees.get('projet') or getattr(self.instance, 'projet', None)
        activite = donnees.get('activite')
        if activite and activite.projet_id != projet.id:
            raise serializers.ValidationError({'activite': "Cette activité n'appartient pas au projet choisi."})
        return donnees

    @transaction.atomic
    def create(self, donnees):
        besoins = donnees.pop('besoins')
        requisition = Requisition.objects.create(**donnees)
        self._enregistrer_besoins(requisition, besoins)
        return requisition

    @transaction.atomic
    def update(self, requisition, donnees):
        besoins = donnees.pop('besoins', None)
        requisition = super().update(requisition, donnees)
        if besoins is not None:
            requisition.besoins.all().delete()
            self._enregistrer_besoins(requisition, besoins)
        return requisition

    @staticmethod
    def _enregistrer_besoins(requisition, besoins):
        LigneBesoin.objects.bulk_create(
            LigneBesoin(requisition=requisition, **{**besoin, 'premier_mois': besoin['premier_mois'].replace(day=1)})
            for besoin in besoins)


def fiche(requisition, utilisateur):
    """La demande telle que l'écran l'affiche : chiffrage, imputations, piste d'audit et actions permises."""
    besoins = list(requisition.besoins.all())
    total = regles.montant_total(besoins)
    return {
        **RequisitionSerializer(requisition).data,
        'projet_libelle': f"{requisition.projet.code} {requisition.projet.intitule}",
        'activite_libelle': requisition.activite.libelle if requisition.activite else None,
        'demandeur_nom': requisition.demandeur.get_full_name() or requisition.demandeur.username,
        'statut_libelle': requisition.get_statut_display(),
        'created_at': requisition.created_at,
        'total': total,
        'echeancier': regles.echeancier(besoins),
        'imputations': [{
            'ligne': imputation.ligne_id, 'code': imputation.ligne.code, 'libelle': imputation.ligne.libelle,
            'montant': imputation.montant, 'situation': regles.situation(imputation.ligne),
        } for imputation in requisition.imputations.select_related('ligne')],
        'decisions': [{
            'etape': decision.get_etape_display(), 'sens': decision.sens, 'sens_libelle': decision.get_sens_display(),
            'auteur': decision.auteur.get_full_name() or decision.auteur.username,
            'commentaire': decision.commentaire, 'derogation': decision.derogation, 'date': decision.date,
        } for decision in requisition.decisions.select_related('auteur')],
        'approbations': {'requises': regles.approbations_requises(regles.montant_a_approuver(requisition)),
                         'obtenues': len(regles.approbateurs(requisition))},
        'actions': regles.actions_permises(requisition, utilisateur),
        # Lot D2
        'offres': [{
            'id': offre.id, 'fournisseur': offre.fournisseur_id, 'fournisseur_nom': offre.fournisseur.nom,
            'liste_noire': offre.fournisseur.liste_noire, 'montant': offre.montant, 'delai': offre.delai,
            'retenue': offre.retenue,
        } for offre in requisition.offres.select_related('fournisseur')],
        'offres_requises': regles.offres_requises(total),
        'appel_offres': total > regles.SEUIL_APPEL_OFFRES,
        'commission_requise': total > regles.SEUIL_COMMISSION,
        'bon_commande': _bon(requisition),
        'reception': _reception(requisition),
        'facture': _facture(requisition),
        'paiement': _paiement(requisition),
        'fiche': _fiche_depense(requisition),
    }


def _fiche_depense(requisition):
    """Rattachement de la demande à sa fiche de suivi des dépenses, s'il existe."""
    fiche = getattr(requisition, 'fiche_depense', None)
    return fiche and {'id': fiche.id, 'reference': fiche.reference, 'statut': fiche.statut,
                      'statut_libelle': fiche.get_statut_display()}


def _bon(requisition):
    bon = getattr(requisition, 'bon_commande', None)
    return bon and {'numero': bon.numero, 'fournisseur': bon.fournisseur.nom, 'montant': bon.montant, 'date': bon.date,
                    'signataire': bon.signataire.get_full_name() or bon.signataire.username}


def _reception(requisition):
    reception = getattr(requisition, 'reception', None)
    return reception and {'date': reception.date, 'observations': reception.observations, 'commission': reception.commission,
                          'auteur': reception.auteur.get_full_name() or reception.auteur.username}


def _facture(requisition):
    facture = getattr(requisition, 'facture', None)
    return facture and {'numero': facture.numero, 'date': facture.date, 'montant': facture.montant,
                        'auteur': facture.auteur.get_full_name() or facture.auteur.username}


def _paiement(requisition):
    paiement = getattr(requisition, 'paiement', None)
    return paiement and {
        'mode': paiement.mode, 'mode_libelle': paiement.get_mode_display(), 'reference': paiement.reference,
        'montant': paiement.montant, 'date_execution': paiement.date_execution,
        'prepare_par': paiement.prepare_par.get_full_name() or paiement.prepare_par.username,
        'requises': regles.signatures_requises(paiement), 'manquantes': regles.signatures_manquantes(paiement),
        'signatures': [{'nom': s.signataire.get_full_name() or s.signataire.username, 'qualite': s.qualite, 'date': s.date}
                       for s in paiement.signatures.select_related('signataire')],
    }


# ─── Fiche de suivi et de justification des dépenses (CDC §8.5) ───────────────

def _nom(utilisateur):
    return utilisateur.get_full_name() or utilisateur.username


def fiche_depense(fiche, utilisateur):
    """La fiche telle que l'écran l'affiche : identification, dépenses, compléments, retours et récapitulatif."""
    from . import fiches
    donnees = fiches.resume(fiche)
    paiement = fiche.paiement
    return {
        'id': fiche.id, 'reference': fiche.reference, 'statut': fiche.statut,
        'statut_libelle': fiche.get_statut_display(), 'created_at': fiche.created_at,
        'requisition': {'id': fiche.requisition_id, 'reference': fiche.requisition.reference,
                        'objet': fiche.requisition.objet, 'total': regles.montant_total(fiche.requisition.besoins.all())},
        'paiement': paiement and {'mode': paiement.mode, 'mode_libelle': paiement.get_mode_display(),
                                   'reference': paiement.reference, 'montant': paiement.montant,
                                   'date_execution': paiement.date_execution},
        'beneficiaire': _nom(fiche.beneficiaire), 'service': fiche.service, 'periode': fiche.periode, 'lieu': fiche.lieu,
        'projet_libelle': f"{fiche.requisition.projet.code} {fiche.requisition.projet.intitule}",
        'activite_libelle': fiche.requisition.activite.libelle if fiche.requisition.activite else None,
        'lignes': [{'id': ligne.id, 'designation': ligne.designation, 'quantite': ligne.quantite,
                    'cout_unitaire': ligne.cout_unitaire, 'montant': ligne.montant, 'fournisseur': ligne.fournisseur,
                    'date': ligne.date, 'justificatif': ligne.justificatif} for ligne in fiche.lignes.all()],
        'complements': [{'id': complement.id, 'requisition': complement.requisition_id,
                         'reference': complement.requisition.reference,
                         'objet': complement.requisition.objet,
                         'statut': complement.requisition.statut,
                         'statut_libelle': complement.requisition.get_statut_display(),
                         'montant': regles.montant_total(complement.requisition.besoins.all()),
                         'justification': complement.justification, 'auteur': _nom(complement.auteur),
                         'created_at': complement.created_at}
                        for complement in fiche.complements.select_related('requisition', 'auteur').prefetch_related('requisition__besoins')],
        'retours': [{'id': retour.id, 'date': retour.date, 'montant': retour.montant, 'mode': retour.mode,
                     'mode_libelle': retour.get_mode_display(), 'reference': retour.reference,
                     'compte_tresorerie': retour.compte_tresorerie_id,
                     'compte_libelle': retour.compte_tresorerie.libelle,
                     'preuve': retour.preuve.url if retour.preuve else None,
                     'declare_par': _nom(retour.declare_par), 'statut': retour.statut,
                     'statut_libelle': retour.get_statut_display(),
                     'confirme_par': _nom(retour.confirme_par) if retour.confirme_par else None,
                     'confirme_le': retour.confirme_le, 'ecriture': retour.ecriture_id}
                    for retour in fiche.retours.select_related('declare_par', 'confirme_par', 'compte_tresorerie')],
        'resume': donnees,
        'actions': fiches.actions(fiche, utilisateur),
        'derogation': fiche.derogation, 'motif_derogation': fiche.motif_derogation,
        'cloturee_par': _nom(fiche.cloturee_par) if fiche.cloturee_par else None,
        'cloturee_le': fiche.cloturee_le,
    }


def fiche_depense_liste(fiche):
    """Ligne de la liste des justifications."""
    from . import fiches
    donnees = fiches.resume(fiche)
    return {'id': fiche.id, 'reference': fiche.reference, 'statut': fiche.statut,
            'statut_libelle': fiche.get_statut_display(), 'created_at': fiche.created_at,
            'requisition': fiche.requisition_id, 'requisition_reference': fiche.requisition.reference,
            'objet': fiche.requisition.objet,
            'projet_libelle': f"{fiche.requisition.projet.code} {fiche.requisition.projet.intitule}",
            'beneficiaire': _nom(fiche.beneficiaire),
            'decaisse': donnees['decaisse'], 'depenses_justifiees': donnees['depenses_justifiees'],
            'reliquat': donnees['reliquat']}


# ─── Documents de décaissement imprimés (modèles de l'organisation) ───────────

# Repris du modèle « Autorisation de décaissement » fourni (Ref : AD-BE/00010/11-2026) ; à changer ici si besoin
PREFIXE_AUTORISATION = 'AD-BE'
FONCTIONS = {'direction': 'Direction', 'finances': 'Finances', 'responsable': 'Responsable de programme',
             'merl': 'Suivi-évaluation', 'terrain': 'Équipe terrain'}


def _fonction(utilisateur):
    """Poste du dernier contrat quand le compte est relié à un agent du personnel (M15), sinon le profil."""
    agent = getattr(utilisateur, 'agent', None)  # absent si le module personnel n'est pas installé ou pas relié
    contrat = agent.contrats.order_by('-debut').first() if agent else None
    return contrat.poste if contrat and contrat.poste else FONCTIONS.get(utilisateur.role, utilisateur.get_role_display())


def _signataire(utilisateur, quand):
    return {'nom': _nom(utilisateur), 'fonction': _fonction(utilisateur), 'date': quand}


def impression(requisition):
    """Ce qu'il faut pour imprimer le formulaire de réquisition, la demande et autorisation de décaissement de fonds
    et l'autorisation de décaissement : les signataires viennent du circuit, jamais de noms écrits en dur."""
    besoins = list(requisition.besoins.all())
    imputations = list(requisition.imputations.select_related('ligne__convention__bailleur'))
    bailleurs = {i.ligne.convention.bailleur.nom for i in imputations if i.ligne.convention}
    if not bailleurs:  # pas encore imputée : les bailleurs des conventions du projet
        bailleurs = set(requisition.projet.financements.values_list('bailleur__nom', flat=True))

    validees = list(requisition.decisions.filter(sens='validee').select_related('auteur'))
    dernieres = {d.etape: d for d in validees}  # la plus récente de chaque étape l'emporte
    soumission, verification = dernieres.get('soumission'), dernieres.get('verification')
    # Un renvoi après vérification remet les approbations à zéro, comme regles.approbateurs
    approbations = [d for d in validees if d.etape == 'approbation' and verification and d.id > verification.id]
    paiement = getattr(requisition, 'paiement', None)

    numero = int(requisition.reference.rsplit('-', 1)[1])
    quand = approbations[-1].date if approbations else requisition.created_at
    return {
        'id': requisition.id,
        'reference': requisition.reference,
        'autorisation': f"{PREFIXE_AUTORISATION}/{numero:05d}/{quand:%m-%Y}",
        'statut': requisition.statut, 'statut_libelle': requisition.get_statut_display(),
        'approuvee': requisition.statut in ('approuvee', 'commandee', 'receptionnee', 'facturee', 'payee'),
        'date_demande': requisition.created_at,
        'projet': requisition.projet.intitule, 'projet_code': requisition.projet.code,
        'activite': requisition.activite.libelle if requisition.activite else None,
        'objet': requisition.objet, 'justification': requisition.justification,
        'bailleurs': sorted(bailleurs),
        'lignes_budgetaires': [f"{i.ligne.code} {i.ligne.libelle}" for i in imputations],
        'lignes': [{'designation': b.designation, 'quantite': b.quantite, 'prix_unitaire': b.prix_unitaire,
                    'nb_mois': b.nb_mois, 'premier_mois': b.premier_mois, 'montant': b.montant} for b in besoins],
        'total': regles.montant_total(besoins),
        'total_lettres': regles.montant_en_lettres(regles.montant_total(besoins)),
        'mode_paiement': paiement.mode if paiement else None,
        'signataires': {
            'demande': _signataire(requisition.demandeur, soumission.date if soumission else requisition.created_at),
            'verification': verification and _signataire(verification.auteur, verification.date),
            'approbation': {
                'nom': ' et '.join(_nom(d.auteur) for d in approbations),
                'fonction': ' / '.join(dict.fromkeys(_fonction(d.auteur) for d in approbations)),
                'date': approbations[-1].date} if approbations else None,
            # Décaissée par : la personne des finances qui a préparé le paiement, une fois exécuté
            'decaissement': (paiement and paiement.date_execution and _signataire(paiement.prepare_par, paiement.date_execution)) or None,
        },
    }
