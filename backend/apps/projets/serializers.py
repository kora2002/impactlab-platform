from rest_framework import serializers

from .models import Activite, Intervenant, Projet, Tache, Tranche


class IntervenantSerializer(serializers.ModelSerializer):
    class Meta:
        model = Intervenant
        fields = '__all__'


class ProjetSerializer(serializers.ModelSerializer):
    programme_nom   = serializers.CharField(source='programme.nom', read_only=True)
    chef_projet_nom = serializers.CharField(source='chef_projet.nom', read_only=True, allow_null=True)

    class Meta:
        model = Projet
        fields = '__all__'


class ActiviteSerializer(serializers.ModelSerializer):
    class Meta:
        model = Activite
        fields = '__all__'
        read_only_fields = ['date_cloture']  # posée par la clôture, qui porte aussi les réalisations


class TacheSerializer(serializers.ModelSerializer):
    class Meta:
        model = Tache
        fields = '__all__'


class TrancheSerializer(serializers.ModelSerializer):
    class Meta:
        model = Tranche
        fields = '__all__'
