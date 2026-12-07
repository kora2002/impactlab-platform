from decimal import Decimal

from rest_framework import serializers

from .models import Affectation, Benevole, Indemnite, Pointage, Reglage


class ReglageSerializer(serializers.ModelSerializer):
    class Meta:
        model = Reglage
        fields = ['taux_horaire', 'seuil_mensuel', 'seuil_mois']

    def validate_seuil_mois(self, valeur):
        if valeur < 1:
            raise serializers.ValidationError("Au moins un mois.")
        return valeur


class BenevoleSerializer(serializers.ModelSerializer):
    class Meta:
        model = Benevole
        fields = '__all__'


class AffectationSerializer(serializers.ModelSerializer):
    benevole_nom = serializers.CharField(source='benevole.__str__', read_only=True)
    projet_code = serializers.CharField(source='projet.code', read_only=True)
    activite_libelle = serializers.CharField(source='activite.libelle', read_only=True, default=None)

    class Meta:
        model = Affectation
        fields = '__all__'

    def validate(self, attrs):
        valeur = lambda champ: attrs.get(champ, getattr(self.instance, champ, None))  # noqa: E731
        activite, projet = valeur('activite'), valeur('projet')
        if activite and activite.projet_id != projet.id:
            raise serializers.ValidationError({'activite': "Cette activité appartient à un autre projet."})
        if valeur('fin') and valeur('fin') < valeur('debut'):
            raise serializers.ValidationError({'fin': "La fin précède le début."})
        return attrs


class PointageSerializer(serializers.ModelSerializer):
    benevole_nom = serializers.CharField(source='benevole.__str__', read_only=True)
    projet_code = serializers.CharField(source='affectation.projet.code', read_only=True, default=None)

    class Meta:
        model = Pointage
        fields = '__all__'
        read_only_fields = ['taux']

    def validate(self, attrs):
        heures = attrs.get('heures')
        if heures is not None and not Decimal('0.25') <= heures <= 24:
            raise serializers.ValidationError({'heures': "Entre un quart d'heure et 24 heures par pointage."})
        affectation = attrs.get('affectation', getattr(self.instance, 'affectation', None))
        benevole = attrs.get('benevole', getattr(self.instance, 'benevole', None))
        if affectation and affectation.benevole_id != benevole.id:
            raise serializers.ValidationError({'affectation': "Cette affectation est celle d'un autre bénévole."})
        return attrs


class IndemniteSerializer(serializers.ModelSerializer):
    benevole_nom = serializers.CharField(source='benevole.__str__', read_only=True)

    class Meta:
        model = Indemnite
        fields = '__all__'
        read_only_fields = ['auteur']

    def validate_montant(self, valeur):
        if valeur <= 0:
            raise serializers.ValidationError("Le montant doit être positif.")
        return valeur
