from django.db import transaction
from rest_framework import serializers

from . import regles
from .models import Compte, Ecriture, Exercice, Journal, LigneEcriture, Schema


class CompteSerializer(serializers.ModelSerializer):
    class Meta:
        model, fields = Compte, ['id', 'numero', 'intitule', 'classe', 'imputable', 'actif']


class ExerciceSerializer(serializers.ModelSerializer):
    class Meta:
        model, fields, read_only_fields = Exercice, ['id', 'code', 'debut', 'fin', 'cloture', 'cloture_le'], ['cloture', 'cloture_le']

    def validate(self, attrs):
        if attrs['debut'] >= attrs['fin']:
            raise serializers.ValidationError("La fin de l'exercice doit suivre son début.")
        if Exercice.objects.filter(debut__lte=attrs['fin'], fin__gte=attrs['debut']).exists():
            raise serializers.ValidationError("Cet exercice chevauche un exercice existant.")
        return attrs


class JournalSerializer(serializers.ModelSerializer):
    class Meta:
        model, fields = Journal, ['id', 'code', 'libelle']


class LigneEcritureSerializer(serializers.ModelSerializer):
    compte_numero   = serializers.CharField(source='compte.numero', read_only=True)
    compte_intitule = serializers.CharField(source='compte.intitule', read_only=True)
    ventilations    = serializers.SerializerMethodField()

    class Meta:
        model = LigneEcriture
        fields = ['id', 'compte', 'compte_numero', 'compte_intitule', 'libelle', 'tiers', 'debit', 'credit', 'ventilations']

    def get_ventilations(self, obj):
        return [{'projet': v.projet.code if v.projet else 'Hors projet', 'ligne': v.ligne_budgetaire.code if v.ligne_budgetaire else '',
                 'montant': v.montant} for v in obj.ventilations.select_related('projet', 'ligne_budgetaire')]


class EcritureSerializer(serializers.ModelSerializer):
    lignes       = LigneEcritureSerializer(many=True)
    journal_code = serializers.CharField(source='journal.code', read_only=True)
    exercice_code = serializers.CharField(source='exercice.code', read_only=True)
    auteur_nom   = serializers.SerializerMethodField()
    valideur_nom = serializers.SerializerMethodField()
    total        = serializers.SerializerMethodField()
    origine_numero = serializers.CharField(source='origine.numero', read_only=True, default=None)
    contrepassee_par = serializers.SerializerMethodField()
    source           = serializers.SerializerMethodField()

    class Meta:
        model = Ecriture
        fields = ['id', 'numero', 'journal', 'journal_code', 'exercice', 'exercice_code', 'date', 'piece', 'libelle', 'statut',
                  'auteur', 'auteur_nom', 'valideur_nom', 'valide_le', 'origine', 'origine_numero', 'motif', 'contrepassee_par', 'source',
                  'total', 'lignes', 'created_at']
        read_only_fields = ['numero', 'exercice', 'statut', 'auteur', 'valide_le', 'origine', 'motif']

    @staticmethod
    def _nom(utilisateur):
        return utilisateur and (utilisateur.get_full_name() or utilisateur.username)

    def get_auteur_nom(self, obj):
        return self._nom(obj.auteur)

    def get_valideur_nom(self, obj):
        return self._nom(obj.valideur)

    def get_total(self, obj):
        return sum(l.debit for l in obj.lignes.all())

    def get_source(self, obj):
        operation = obj.facture or obj.paiement
        return operation and {'type': 'facture' if obj.facture_id else 'paiement', 'requisition': operation.requisition_id,
                              'reference': operation.requisition.reference}

    def get_contrepassee_par(self, obj):
        inverse = obj.contrepassations.first()
        return inverse and {'id': inverse.id, 'numero': inverse.numero}

    def validate(self, attrs):
        if self.instance and self.instance.statut != Ecriture.Statut.BROUILLARD:
            raise serializers.ValidationError("Une écriture validée ne se modifie plus : contrepassez-la.")
        exercice = regles.exercice_de(attrs.get('date') or self.instance.date)
        if exercice is None:
            raise serializers.ValidationError({'date': "Aucun exercice ne couvre cette date : créez-le d'abord."})
        if exercice.cloture:
            raise serializers.ValidationError({'date': f"L'exercice {exercice} est clôturé."})
        attrs['exercice'] = exercice
        return attrs

    @transaction.atomic
    def create(self, validated_data):
        lignes = validated_data.pop('lignes')
        ecriture = Ecriture.objects.create(auteur=self.context['request'].user, **validated_data)
        LigneEcriture.objects.bulk_create(LigneEcriture(ecriture=ecriture, **l) for l in lignes)
        return ecriture

    @transaction.atomic
    def update(self, instance, validated_data):
        lignes = validated_data.pop('lignes', None)
        # Qui modifie un brouillard en répond : il ne pourra pas le valider lui-même (séparation des fonctions)
        validated_data['auteur'] = self.context['request'].user
        instance = super().update(instance, validated_data)
        if lignes is not None:
            instance.lignes.all().delete()
            LigneEcriture.objects.bulk_create(LigneEcriture(ecriture=instance, **l) for l in lignes)
        return instance


class SchemaSerializer(serializers.ModelSerializer):
    evenement_libelle = serializers.CharField(source='get_evenement_display', read_only=True)
    compte_debit_numero = serializers.CharField(source='compte_debit.numero', read_only=True, default=None)
    compte_credit_numero = serializers.CharField(source='compte_credit.numero', read_only=True, default=None)
    modifie_par_nom = serializers.SerializerMethodField()

    class Meta:
        model = Schema
        fields = ['id', 'evenement', 'evenement_libelle', 'journal', 'compte_debit', 'compte_debit_numero', 'compte_credit',
                  'compte_credit_numero', 'modifie_par_nom', 'modifie_le']

    def get_modifie_par_nom(self, obj):
        return obj.modifie_par.get_full_name() or obj.modifie_par.username

    def validate(self, attrs):
        for cle, regle in zip(['compte_debit', 'compte_credit'], regles.COMPTES_DU_SCHEMA[attrs['evenement']]):
            compte = attrs.get(cle)
            if regle is None and compte:
                raise serializers.ValidationError({cle: "Laissez ce compte vide : il vient de l'opération elle-même."})
            if regle == 'requis' and not compte:
                raise serializers.ValidationError({cle: "Ce compte est obligatoire pour ce schéma."})
            if compte and not (compte.imputable and compte.actif):
                raise serializers.ValidationError({cle: f"Le compte {compte.numero} n'est pas imputable : choisissez un sous-compte."})
        return attrs
