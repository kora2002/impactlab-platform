from rest_framework import serializers

from .models import PTBA, Action, AxeStrategique, Indicateur, LignePTBA, ObjectifStrategique, PlanStrategique


class PlanSerializer(serializers.ModelSerializer):
    annees = serializers.ReadOnlyField()

    class Meta:
        model = PlanStrategique
        fields = '__all__'

    def validate(self, data):
        # Un seul plan « en exécution » à la fois (M05-02)
        statut = data.get('statut', getattr(self.instance, 'statut', None))
        if statut == PlanStrategique.Statut.EN_EXECUTION:
            autres = PlanStrategique.objects.filter(statut=statut).exclude(pk=getattr(self.instance, 'pk', None))
            if autres.exists():
                raise serializers.ValidationError({'statut': 'Un autre plan est déjà en exécution.'})
        return data


class ObjectifSerializer(serializers.ModelSerializer):
    class Meta:
        model = ObjectifStrategique
        fields = '__all__'


class AxeSerializer(serializers.ModelSerializer):
    class Meta:
        model = AxeStrategique
        fields = '__all__'


class ActionSerializer(serializers.ModelSerializer):
    class Meta:
        model = Action
        fields = '__all__'


class IndicateurSerializer(serializers.ModelSerializer):
    class Meta:
        model = Indicateur
        fields = '__all__'


class PTBASerializer(serializers.ModelSerializer):
    class Meta:
        model = PTBA
        fields = ['id', 'plan', 'annee', 'statut', 'plafond_fonctionnement']
        read_only_fields = ['plan', 'annee']


class LignePTBASerializer(serializers.ModelSerializer):
    class Meta:
        model = LignePTBA
        fields = ['id', 'personnel', 'fonctionnement', 'activites', 'investissements', 'imprevus',
                  'financement_exterieur', 'mois']

    def validate_mois(self, mois):
        if not isinstance(mois, list) or any(not isinstance(m, int) or not 1 <= m <= 12 for m in mois):
            raise serializers.ValidationError('Liste de mois entre 1 et 12 attendue.')
        return sorted(set(mois))
