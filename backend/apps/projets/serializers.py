from rest_framework import serializers

from apps.entites.regles import perimetre
from apps.financements.models import Financement

from .models import Activite, Intervenant, Projet, Tache, Tranche


class DuPerimetre(serializers.PrimaryKeyRelatedField):
    """Projet, activité ou convention visés par une écriture : hors du périmètre d'entité du compte (M22-04), l'objet est
    refusé comme s'il n'existait pas. `chemin` mène de l'objet visé à l'entité de son projet."""

    def __init__(self, chemin, **kwargs):
        self.chemin = chemin
        super().__init__(**kwargs)

    def get_queryset(self):
        ids = perimetre(self.context['request'].user)
        objets = super().get_queryset()
        return objets if ids is None else objets.filter(**{f'{self.chemin}__in': ids})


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

    def validate(self, attrs):
        # M22-04 : seule la Direction change l'entité d'un projet ; un compte cloisonné crée les siens dans son entité
        compte = self.context['request'].user
        if compte.role != 'direction':
            entite = self.instance.entite if self.instance else (
                None if perimetre(compte) is None else compte.affectation.entite)
            if attrs.get('entite', entite) != entite:
                raise serializers.ValidationError({'entite': "Seule la Direction change l'entité d'un projet."})
            attrs['entite'] = entite
        return attrs


class ActiviteSerializer(serializers.ModelSerializer):
    projet = DuPerimetre('entite', queryset=Projet.objects.all())

    class Meta:
        model = Activite
        fields = '__all__'
        read_only_fields = ['date_cloture']  # posée par la clôture, qui porte aussi les réalisations


class TacheSerializer(serializers.ModelSerializer):
    activite = DuPerimetre('projet__entite', queryset=Activite.objects.all())

    class Meta:
        model = Tache
        fields = '__all__'


class TrancheSerializer(serializers.ModelSerializer):
    financement = DuPerimetre('projet__entite', queryset=Financement.objects.all())

    class Meta:
        model = Tranche
        fields = '__all__'
