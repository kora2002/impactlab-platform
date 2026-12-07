from rest_framework import serializers

from .models import ActionTraitement, Categorie, Evaluation, Incident, Politique, Recommandation, Risque, SeuilAppetence

# Objet obligatoire selon le niveau du registre (M28-02)
OBJET_DU_NIVEAU = {'programme': 'programme', 'projet': 'projet', 'partenaire': 'bailleur'}


class CategorieSerializer(serializers.ModelSerializer):
    class Meta:
        model = Categorie
        fields = '__all__'


class SeuilSerializer(serializers.ModelSerializer):
    class Meta:
        model = SeuilAppetence
        fields = ['categorie', 'score_max']


class PolitiqueSerializer(serializers.ModelSerializer):
    seuils = SeuilSerializer(many=True, read_only=True)
    resolution_numero = serializers.CharField(source='resolution.numero', read_only=True, allow_null=True)

    class Meta:
        model = Politique
        fields = '__all__'


class RisqueSerializer(serializers.ModelSerializer):
    reference         = serializers.ReadOnlyField()
    categorie_libelle = serializers.CharField(source='categorie.libelle', read_only=True)
    proprietaire_nom  = serializers.CharField(source='proprietaire.nom', read_only=True, allow_null=True)
    projet_code       = serializers.CharField(source='projet.code', read_only=True, allow_null=True)
    programme_nom     = serializers.CharField(source='programme.nom', read_only=True, allow_null=True)
    bailleur_nom      = serializers.CharField(source='bailleur.nom', read_only=True, allow_null=True)

    class Meta:
        model = Risque
        fields = '__all__'

    def validate(self, data):
        def actuel(champ, defaut=None):  # valeur envoyée, sinon celle de la fiche modifiée
            return data.get(champ, getattr(self.instance, champ, defaut))

        objet = OBJET_DU_NIVEAU.get(actuel('niveau', 'organisation'))
        if objet and not actuel(objet):
            raise serializers.ValidationError({objet: 'Obligatoire pour un risque de ce niveau.'})
        if actuel('projet'):
            data['programme'] = actuel('projet').programme  # un risque de projet suit le programme du projet
        return data


class EvaluationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Evaluation
        fields = '__all__'


class ActionSerializer(serializers.ModelSerializer):
    responsable_nom = serializers.CharField(source='responsable.nom', read_only=True, allow_null=True)

    class Meta:
        model = ActionTraitement
        fields = '__all__'


class IncidentSerializer(serializers.ModelSerializer):
    projet_code      = serializers.CharField(source='projet.code', read_only=True, allow_null=True)
    risque_reference = serializers.CharField(source='risque.reference', read_only=True, allow_null=True)

    class Meta:
        model = Incident
        fields = '__all__'


class RecommandationSerializer(serializers.ModelSerializer):
    responsable_nom  = serializers.CharField(source='responsable.nom', read_only=True, allow_null=True)
    risque_reference = serializers.CharField(source='risque.reference', read_only=True, allow_null=True)

    class Meta:
        model = Recommandation
        fields = '__all__'
