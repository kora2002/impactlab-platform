from django.db import transaction
from rest_framework import serializers

from . import regles
from .models import LigneBesoin, LigneBudgetaire, Requisition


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
        'approbations': {'requises': regles.approbations_requises(total),
                         'obtenues': len(regles.approbateurs(requisition))},
        'actions': regles.actions_permises(requisition, utilisateur),
    }
