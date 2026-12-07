from rest_framework import serializers

from apps.comptabilite.operations import situation_recette

from .calculs import FIGES
from .models import Don, Donateur, Reglage


class ReglageSerializer(serializers.ModelSerializer):
    class Meta:
        model = Reglage
        fields = ['seuil_alerte']


class DonateurSerializer(serializers.ModelSerializer):
    class Meta:
        model = Donateur
        fields = '__all__'


class DonSerializer(serializers.ModelSerializer):
    donateur_nom = serializers.CharField(source='donateur.__str__', read_only=True)
    projet_code  = serializers.CharField(source='projet.code', read_only=True, default=None)
    programme_nom = serializers.CharField(source='programme.nom', read_only=True, default=None)
    recette_reference = serializers.CharField(source='recette.reference', read_only=True, default=None)
    situation_recette = serializers.SerializerMethodField()

    class Meta:
        model = Don
        fields = '__all__'
        # le statut et ce qui en découle ne changent que par le contrôle éthique
        read_only_fields = ['numero', 'statut', 'note_controle', 'controle_par', 'controle_le', 'recette', 'auteur']

    def get_situation_recette(self, obj):
        return situation_recette(obj.recette) if obj.recette_id else None

    def validate(self, attrs):
        if self.instance and self.instance.statut != Don.Statut.A_VERIFIER:
            figes = [champ for champ in FIGES if champ in attrs and attrs[champ] != getattr(self.instance, champ)]
            if figes:
                raise serializers.ValidationError("Un don contrôlé ne change plus de donateur, de date, de forme, de montant ni d'affectation.")
        valeur = lambda champ: attrs.get(champ, getattr(self.instance, champ, None))  # noqa: E731
        if 'montant' in attrs and attrs['montant'] <= 0:
            raise serializers.ValidationError({'montant': "Le montant ou la valorisation doit être positif."})
        if valeur('forme') == Don.Forme.FINANCIER and not valeur('mode'):
            raise serializers.ValidationError({'mode': "Indiquez le mode de paiement du don financier."})
        if valeur('forme') == Don.Forme.NATURE and not valeur('type_nature'):
            raise serializers.ValidationError({'type_nature': "Indiquez s'il s'agit d'un bien, d'un service ou de compétences."})
        return attrs
