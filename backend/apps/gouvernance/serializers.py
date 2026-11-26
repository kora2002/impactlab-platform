from datetime import date

from rest_framework import serializers

from .models import ActionSuivi, Mandat, Organe, Resolution, Reunion
from .regles import action_en_retard, alerte_echeance


class OrganeSerializer(serializers.ModelSerializer):
    class Meta:
        model = Organe
        fields = '__all__'


class MandatSerializer(serializers.ModelSerializer):
    organe_code = serializers.CharField(source='organe.code', read_only=True)
    alerte      = serializers.SerializerMethodField()

    class Meta:
        model = Mandat
        fields = '__all__'

    def get_alerte(self, mandat):
        en_cours = mandat.statut in Mandat.VOTANTS
        return alerte_echeance(mandat.date_fin, date.today()) if en_cours else ""


class ReunionSerializer(serializers.ModelSerializer):
    organe_code = serializers.CharField(source='organe.code', read_only=True)
    organe_nom  = serializers.CharField(source='organe.nom', read_only=True)

    class Meta:
        model = Reunion
        fields = '__all__'


class ResolutionSerializer(serializers.ModelSerializer):
    class Meta:
        model = Resolution
        fields = '__all__'
        read_only_fields = ['numero']


class ActionSuiviSerializer(serializers.ModelSerializer):
    numero    = serializers.CharField(source='resolution.numero', read_only=True)
    decision  = serializers.CharField(source='resolution.libelle', read_only=True)
    reunion   = serializers.IntegerField(source='resolution.reunion_id', read_only=True)
    en_retard = serializers.SerializerMethodField()

    class Meta:
        model = ActionSuivi
        fields = '__all__'

    def get_en_retard(self, action):
        return action_en_retard(action, date.today())
