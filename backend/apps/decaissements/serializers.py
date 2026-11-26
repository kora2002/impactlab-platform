from django.db import transaction
from rest_framework import serializers

from . import regles
from .models import Fournisseur, LigneBesoin, LigneBudgetaire, Requisition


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
    }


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
