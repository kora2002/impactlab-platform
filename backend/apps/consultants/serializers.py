from rest_framework import serializers

from . import calculs
from .models import Intervenant, Livrable, Mission, Reglage


def _nom(compte):
    return (compte.get_full_name() or compte.username) if compte else None


class ReglageSerializer(serializers.ModelSerializer):
    class Meta:
        model = Reglage
        fields = ['taux_retenue']


class IntervenantSerializer(serializers.ModelSerializer):
    statut_libelle = serializers.CharField(source='get_statut_display', read_only=True)
    fournisseur_nom = serializers.CharField(source='fournisseur.nom', read_only=True, default=None)
    cnps_valide = serializers.SerializerMethodField()

    class Meta:
        model = Intervenant
        fields = '__all__'
        read_only_fields = ['cnps_attestation', 'cnps_validite']  # réservés à la Direction et aux Finances (vue cnps)

    def get_cnps_valide(self, intervenant):
        return calculs.cnps_valide(intervenant)


class CnpsSerializer(serializers.ModelSerializer):
    class Meta:
        model = Intervenant
        fields = ['cnps_attestation', 'cnps_validite']


class MissionSerializer(serializers.ModelSerializer):
    intervenant_nom = serializers.CharField(source='intervenant.nom', read_only=True)
    projet_code = serializers.CharField(source='projet.code', read_only=True, default=None)
    activite_libelle = serializers.CharField(source='activite.libelle', read_only=True, default=None)
    point_focal_nom = serializers.SerializerMethodField()
    statut_libelle = serializers.CharField(source='get_statut_display', read_only=True)

    class Meta:
        model = Mission
        fields = '__all__'

    def get_point_focal_nom(self, mission):
        return _nom(mission.point_focal)

    def validate(self, attrs):
        valeur = lambda champ: attrs.get(champ, getattr(self.instance, champ, None))  # noqa: E731
        activite, projet = valeur('activite'), valeur('projet')
        if activite and (not projet or activite.projet_id != projet.id):
            raise serializers.ValidationError({'activite': "Cette activité n'appartient pas au projet de la mission."})
        if valeur('fin') and valeur('fin') < valeur('debut'):
            raise serializers.ValidationError({'fin': "La fin précède le début."})
        if self.instance and 'honoraires' in attrs and attrs['honoraires'] < calculs.total_livrables(self.instance):
            raise serializers.ValidationError({'honoraires': "Les livrables prévus dépassent ces honoraires : réduisez-les d'abord."})
        return attrs


class LivrableSerializer(serializers.ModelSerializer):
    mission_intitule = serializers.CharField(source='mission.intitule', read_only=True)
    intervenant_nom = serializers.CharField(source='mission.intervenant.nom', read_only=True)
    statut_libelle = serializers.CharField(source='get_statut_display', read_only=True)
    valide_par_nom = serializers.SerializerMethodField()
    requisition_reference = serializers.CharField(source='requisition.reference', read_only=True, default=None)
    requisition_statut = serializers.CharField(source='requisition.get_statut_display', read_only=True, default=None)
    retenue = serializers.SerializerMethodField()
    en_retard = serializers.SerializerMethodField()

    class Meta:
        model = Livrable
        fields = '__all__'
        read_only_fields = ['statut', 'date_remise', 'motif', 'valide_par', 'date_validation', 'taux_retenue', 'requisition']

    def get_valide_par_nom(self, livrable):
        return _nom(livrable.valide_par)

    def get_retenue(self, livrable):
        return calculs.retenue(livrable)

    def get_en_retard(self, livrable):
        return calculs.en_retard(livrable)

    def validate(self, attrs):
        if self.instance:
            if self.instance.statut == Livrable.Statut.VALIDE:
                raise serializers.ValidationError("Un livrable validé ne se modifie plus.")
            if 'mission' in attrs and attrs['mission'] != self.instance.mission:
                raise serializers.ValidationError({'mission': "Un livrable ne change pas de mission."})
        mission = attrs.get('mission', getattr(self.instance, 'mission', None))
        montant = attrs.get('montant', getattr(self.instance, 'montant', 0))
        if mission and calculs.total_livrables(mission, sauf=self.instance) + montant > mission.honoraires:
            raise serializers.ValidationError({'montant': "La somme des livrables dépasserait les honoraires de la mission."})
        return attrs
