from datetime import date

from rest_framework import serializers

from . import calculs
from .models import Enquete, Parametres, Reglage, Resultat, Suivi, ValeurReference


class ReglageSerializer(serializers.ModelSerializer):
    class Meta:
        model, exclude = Reglage, ['id']


class ValeurReferenceSerializer(serializers.ModelSerializer):
    validee_par_nom = serializers.SerializerMethodField()
    utilisee = serializers.SerializerMethodField()

    class Meta:
        model, fields = ValeurReference, '__all__'
        read_only_fields = ['validee', 'validee_par', 'date_validation']

    def get_validee_par_nom(self, obj):
        return obj.validee_par and (obj.validee_par.get_full_name() or obj.validee_par.username)

    def get_utilisee(self, obj):
        return obj.resultats.exists()

    def update(self, instance, validated_data):
        # Une valeur validée qui change de montant, d'unité ou de source repasse en « proposée »
        if any(champ in validated_data and validated_data[champ] != getattr(instance, champ)
               for champ in ('valeur', 'unite', 'source', 'date_source')):
            validated_data.update(validee=False, validee_par=None, date_validation=None)
        return super().update(instance, validated_data)


class ParametresSerializer(serializers.ModelSerializer):
    class Meta:
        model = Parametres
        exclude = ['id', 'projet']
        read_only_fields = ['modifie_par', 'modifie_le']


class ResultatSerializer(serializers.ModelSerializer):
    class Meta:
        model, fields = Resultat, '__all__'

    def validate(self, data):
        valeur = data.get('valeur', getattr(self.instance, 'valeur', None))
        if valeur and not valeur.validee:
            raise serializers.ValidationError({'valeur': "Cette valeur de référence n'est pas encore validée par la Direction."})
        source = data.get('source', getattr(self.instance, 'source', Resultat.Source.SAISIE))
        quantite = data.get('quantite', getattr(self.instance, 'quantite', None))
        if source == Resultat.Source.SAISIE and quantite is None:
            raise serializers.ValidationError({'quantite': 'Indiquez la quantité, ou reprenez-la des enquêtes.'})
        if source != Resultat.Source.SAISIE:
            data['quantite'] = None
        return data


class EnqueteSerializer(serializers.ModelSerializer):
    vague_libelle = serializers.CharField(source='get_vague_display', read_only=True)
    statut_libelle = serializers.CharField(source='get_statut_display', read_only=True)
    emploi_libelle = serializers.CharField(source='get_emploi_display', read_only=True)
    etat = serializers.SerializerMethodField()

    class Meta:
        model = Enquete
        fields = '__all__'
        read_only_fields = ['suivi', 'vague', 'date_prevue', 'relances', 'derniere_relance', 'auteur']

    def get_etat(self, obj):
        return calculs.etat(obj, date.today())

    def validate(self, data):
        statut = data.get('statut', self.instance.statut)
        if statut == Enquete.Statut.REPONDUE:
            if not data.get('emploi', self.instance.emploi):
                raise serializers.ValidationError({'emploi': "Indiquez la situation d'emploi."})
            if not data.get('date_reponse', self.instance.date_reponse):
                data['date_reponse'] = date.today()
        else:
            data.update(emploi='', revenu_mensuel=None, entreprise_active=None, emplois_crees=None, financements_leves=None,
                        date_reponse=None if statut == Enquete.Statut.A_FAIRE else data.get('date_reponse') or date.today())
        return data


class SuiviSerializer(serializers.ModelSerializer):
    nom = serializers.SerializerMethodField()
    enquetes = EnqueteSerializer(many=True, read_only=True)

    class Meta:
        model = Suivi
        fields = ['id', 'projet', 'beneficiaire', 'nom', 'cohorte', 'groupe', 'date_sortie', 'enquetes']
        read_only_fields = ['projet', 'beneficiaire', 'cohorte', 'groupe']

    def get_nom(self, obj):
        return f"{obj.beneficiaire.prenom} {obj.beneficiaire.nom}"
