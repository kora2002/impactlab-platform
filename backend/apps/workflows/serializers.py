from datetime import date

from rest_framework import serializers

from apps.ethique.regles import nom

from . import regles
from .models import Circuit, Delegation, Demande, Etape, Journal, Modele, Note, Procedure, Validation


class NoteSerializer(serializers.ModelSerializer):
    auteur_libelle = serializers.CharField(source='get_auteur_display', read_only=True)

    class Meta:
        model = Note
        fields = '__all__'
        read_only_fields = ['saisie_par']


class ModeleSerializer(serializers.ModelSerializer):
    champs = serializers.SerializerMethodField()

    class Meta:
        model = Modele
        fields = '__all__'

    def get_champs(self, m):
        return regles.champs(m.corps)


class ProcedureSerializer(serializers.ModelSerializer):
    note_numero = serializers.CharField(source='note.numero', read_only=True, default=None)
    statut = serializers.SerializerMethodField()

    class Meta:
        model = Procedure
        fields = '__all__'
        read_only_fields = ['version', 'publiee_par', 'publiee_le']
        validators = []  # la version est calculée dans validate() ; la contrainte de la base garde l'unicité

    def get_statut(self, p):
        """en_vigueur, remplacee ou a_venir ; la vue de liste passe les versions en vigueur pour éviter une requête par ligne."""
        jour = date.today()
        if p.date_effet > jour:
            return 'a_venir'
        actuelles = self.context.get('actuelles') or regles.en_vigueur(Procedure.objects.filter(code=p.code), jour)
        return 'en_vigueur' if actuelles.get(p.code) == p.pk else 'remplacee'

    def validate(self, attrs):
        derniere = Procedure.objects.filter(code=attrs['code']).order_by('-version').first()
        if derniere:
            if not attrs.get('note'):
                raise serializers.ValidationError({'note': "Une nouvelle version s'appuie sur une note numérotée du PCA ou de la DE."})
            if attrs['date_effet'] < derniere.date_effet:
                raise serializers.ValidationError({'date_effet': f"La version {derniere.version} s'applique depuis le "
                                                                 f"{derniere.date_effet:%d/%m/%Y} : la nouvelle ne peut pas la précéder."})
        attrs['version'] = derniere.version + 1 if derniere else 1
        return attrs


class EtapeSerializer(serializers.ModelSerializer):
    role_libelle = serializers.CharField(source='get_role_display', read_only=True)

    class Meta:
        model = Etape
        fields = '__all__'


class CircuitSerializer(serializers.ModelSerializer):
    etapes = EtapeSerializer(many=True, read_only=True)

    class Meta:
        model = Circuit
        fields = '__all__'

    def validate_code(self, code):
        if self.instance and code != self.instance.code:
            raise serializers.ValidationError("Le code d'un circuit ne change plus après sa création : les signatures de ses "
                                              "demandes en dépendent.")
        return code


class DelegationSerializer(serializers.ModelSerializer):
    nature_libelle = serializers.CharField(source='get_nature_display', read_only=True)
    titulaire_nom = serializers.SerializerMethodField()
    remplacant_nom = serializers.SerializerMethodField()

    class Meta:
        model = Delegation
        fields = '__all__'
        read_only_fields = ['creee_par']

    def get_titulaire_nom(self, d):
        return nom(d.titulaire)

    def get_remplacant_nom(self, d):
        return nom(d.remplacant)

    def validate(self, attrs):
        if attrs['titulaire'] == attrs['remplacant']:
            raise serializers.ValidationError({'remplacant': "Le remplaçant est une autre personne que le titulaire."})
        if attrs['fin'] < attrs['debut']:
            raise serializers.ValidationError({'fin': "La fin précède le début."})
        return attrs


class ValidationSerializer(serializers.ModelSerializer):
    role_libelle = serializers.CharField(source='get_role_display', read_only=True)
    decision_libelle = serializers.CharField(source='get_decision_display', read_only=True)
    auteur_nom = serializers.SerializerMethodField()
    pour_compte_de_nom = serializers.SerializerMethodField()
    echeance = serializers.SerializerMethodField()
    en_retard = serializers.SerializerMethodField()
    signature_intacte = serializers.SerializerMethodField()

    class Meta:
        model = Validation
        exclude = ['demande']

    def get_auteur_nom(self, v):
        return nom(v.auteur)

    def get_pour_compte_de_nom(self, v):
        return nom(v.pour_compte_de)

    def get_echeance(self, v):
        return regles.echeance(v)

    def get_en_retard(self, v):
        return regles.en_retard(v)

    def get_signature_intacte(self, v):
        return regles.signature_intacte(v)


class DemandeSerializer(serializers.ModelSerializer):
    circuit_libelle = serializers.CharField(source='circuit.libelle', read_only=True)
    statut_libelle = serializers.CharField(source='get_statut_display', read_only=True)
    demandeur_nom = serializers.SerializerMethodField()
    procedure_libelle = serializers.SerializerMethodField()
    procedure_code = serializers.CharField(source='procedure.code', read_only=True, default=None)
    etape = serializers.SerializerMethodField()

    class Meta:
        model = Demande
        fields = '__all__'
        read_only_fields = ['reference', 'procedure', 'demandeur', 'statut', 'created_at', 'cloturee_le']

    def get_demandeur_nom(self, d):
        return nom(d.demandeur)

    def get_procedure_libelle(self, d):
        return f"{d.procedure.titre} (version {d.procedure.version})" if d.procedure else None

    def get_etape(self, d):
        v = regles.en_cours(d)
        return v and {'libelle': v.libelle, 'role': v.get_role_display(), 'en_retard': regles.en_retard(v)}


class JournalSerializer(serializers.ModelSerializer):
    class Meta:
        model = Journal
        fields = '__all__'
