from rest_framework import serializers

from .models import Bareme, Membre, Paiement, Sanction


class BaremeSerializer(serializers.ModelSerializer):
    class Meta:
        model = Bareme
        fields = '__all__'


class MembreSerializer(serializers.ModelSerializer):
    class Meta:
        model = Membre
        fields = '__all__'
        # le statut et ce qui en découle ne changent que par les actions du circuit
        read_only_fields = ['numero', 'statut', 'date_demande', 'date_adhesion', 'avis_be', 'resolution_agrement',
                            'date_fin', 'motif_fin']


class PaiementSerializer(serializers.ModelSerializer):
    membre_nom = serializers.CharField(source='membre.__str__', read_only=True)

    class Meta:
        model = Paiement
        fields = '__all__'
        read_only_fields = ['numero_recu']


class SanctionSerializer(serializers.ModelSerializer):
    membre_nom = serializers.CharField(source='membre.__str__', read_only=True)

    class Meta:
        model = Sanction
        fields = '__all__'
        read_only_fields = ['statut', 'date_decision', 'resolution', 'fin_suspension']
