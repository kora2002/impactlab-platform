from rest_framework import serializers

from .models import Avis, CritereGrille, Evenement, Note, Opportunite, Partenaire, Piece, Reglage, Source, Tache


def _nom(compte):
    return (compte.get_full_name() or compte.username) if compte else None


class ReglageSerializer(serializers.ModelSerializer):
    class Meta:
        model = Reglage
        fields = ['seuil_go']


class CritereGrilleSerializer(serializers.ModelSerializer):
    class Meta:
        model = CritereGrille
        fields = '__all__'


class SourceSerializer(serializers.ModelSerializer):
    type_libelle = serializers.CharField(source='get_type_display', read_only=True)
    bailleur_nom = serializers.CharField(source='bailleur.nom', read_only=True, default=None)

    class Meta:
        model = Source
        fields = '__all__'


class OpportuniteSerializer(serializers.ModelSerializer):
    bailleur_nom = serializers.CharField(source='bailleur.nom', read_only=True)
    source_nom = serializers.CharField(source='source.nom', read_only=True, default=None)
    axe_libelle = serializers.SerializerMethodField()
    programme_nom = serializers.CharField(source='programme.nom', read_only=True, default=None)
    proposition_reference = serializers.CharField(source='proposition.reference', read_only=True, default=None)
    proposition_statut = serializers.CharField(source='proposition.get_statut_display', read_only=True, default=None)
    statut_libelle = serializers.CharField(source='get_statut_display', read_only=True)
    type_libelle = serializers.CharField(source='get_type_display', read_only=True)
    role_libelle = serializers.CharField(source='get_role_display', read_only=True)
    responsable_nom = serializers.SerializerMethodField()
    decide_par_nom = serializers.SerializerMethodField()

    class Meta:
        model = Opportunite
        fields = '__all__'
        read_only_fields = ['reference', 'statut', 'date_decision', 'decide_par', 'motif_decision', 'date_soumission',
                            'montant_obtenu', 'proposition']

    def get_axe_libelle(self, o):
        return f"Axe {o.axe.numero} — {o.axe.libelle}" if o.axe else None

    def get_responsable_nom(self, o):
        return _nom(o.responsable)

    def get_decide_par_nom(self, o):
        return _nom(o.decide_par)

    def validate(self, attrs):
        statut = self.instance.statut if self.instance else Opportunite.Statut.VEILLE
        if statut in (Opportunite.Statut.NO_GO, Opportunite.Statut.ABANDONNEE):
            raise serializers.ValidationError("Une opportunité écartée ou abandonnée ne se modifie plus.")
        if self.instance and self.instance.proposition_id and 'bailleur' in attrs and attrs['bailleur'] != self.instance.bailleur:
            raise serializers.ValidationError({'bailleur': "Le bailleur se change dans la proposition liée, pas ici."})
        return attrs


class NoteSerializer(serializers.ModelSerializer):
    class Meta:
        model = Note
        fields = '__all__'
        read_only_fields = ['opportunite', 'libelle', 'poids']

    def validate(self, attrs):
        if self.instance.opportunite.statut != Opportunite.Statut.VEILLE:
            raise serializers.ValidationError("La grille ne se note plus une fois l'opportunité transmise à la DE.")
        return attrs


class AvisSerializer(serializers.ModelSerializer):
    avis_libelle = serializers.CharField(source='get_avis_display', read_only=True)
    auteur_nom = serializers.SerializerMethodField()

    class Meta:
        model = Avis
        fields = '__all__'
        read_only_fields = ['auteur']

    def get_auteur_nom(self, avis):
        return _nom(avis.auteur)

    def validate(self, attrs):
        if attrs['opportunite'].statut not in (Opportunite.Statut.VEILLE, Opportunite.Statut.DE):
            raise serializers.ValidationError("Les avis se donnent avant la décision de la DE.")
        return attrs


class TacheSerializer(serializers.ModelSerializer):
    assignee_nom = serializers.SerializerMethodField()

    class Meta:
        model = Tache
        fields = '__all__'

    def get_assignee_nom(self, tache):
        return _nom(tache.assignee)


class PartenaireSerializer(serializers.ModelSerializer):
    role_libelle = serializers.CharField(source='get_role_display', read_only=True)

    class Meta:
        model = Partenaire
        fields = '__all__'


class EvenementSerializer(serializers.ModelSerializer):
    type_libelle = serializers.CharField(source='get_type_display', read_only=True)
    auteur_nom = serializers.SerializerMethodField()

    class Meta:
        model = Evenement
        fields = '__all__'
        read_only_fields = ['auteur']

    def get_auteur_nom(self, evenement):
        return _nom(evenement.auteur)


class PieceSerializer(serializers.ModelSerializer):
    type_libelle = serializers.CharField(source='get_type_display', read_only=True)

    class Meta:
        model = Piece
        fields = '__all__'
