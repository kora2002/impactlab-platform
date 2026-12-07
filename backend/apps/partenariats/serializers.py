from datetime import date

from django.db.models import Sum
from rest_framework import serializers

from .models import (Avenant, Capacite, Contact, Convention, Evaluation, Interaction, ModeleConvention, Obligation, Partenaire,
                     Reglage, Tranche, TypeConvention, Verification)

C = Convention.Statut


def _nom(compte):
    return (compte.get_full_name() or compte.username) if compte else None


class ReglageSerializer(serializers.ModelSerializer):
    class Meta:
        model = Reglage
        fields = ['seuil_pca']


class ModeleConventionSerializer(serializers.ModelSerializer):
    type_libelle = serializers.CharField(source='get_type_display', read_only=True)

    class Meta:
        model = ModeleConvention
        fields = '__all__'


class PartenaireSerializer(serializers.ModelSerializer):
    categorie_libelle = serializers.CharField(source='get_categorie_display', read_only=True)
    etape_libelle = serializers.CharField(source='get_etape_display', read_only=True)
    bailleur_nom = serializers.CharField(source='bailleur.nom', read_only=True, default=None)
    responsable_nom = serializers.SerializerMethodField()

    class Meta:
        model = Partenaire
        fields = '__all__'
        read_only_fields = ['etape', 'motif_cloture']

    def get_responsable_nom(self, p):
        return _nom(p.responsable)


class ContactSerializer(serializers.ModelSerializer):
    class Meta:
        model = Contact
        fields = '__all__'


class InteractionSerializer(serializers.ModelSerializer):
    type_libelle = serializers.CharField(source='get_type_display', read_only=True)
    auteur_nom = serializers.SerializerMethodField()

    class Meta:
        model = Interaction
        fields = '__all__'
        read_only_fields = ['auteur']

    def get_auteur_nom(self, i):
        return _nom(i.auteur)


class VerificationSerializer(serializers.ModelSerializer):
    resultat_libelle = serializers.CharField(source='get_resultat_display', read_only=True)
    auteur_nom = serializers.SerializerMethodField()

    class Meta:
        model = Verification
        fields = '__all__'
        read_only_fields = ['partenaire', 'libelle', 'date', 'auteur']

    def get_auteur_nom(self, v):
        return _nom(v.auteur)


class CapaciteSerializer(serializers.ModelSerializer):
    class Meta:
        model = Capacite
        fields = '__all__'
        read_only_fields = ['partenaire', 'domaine']


class EvaluationSerializer(serializers.ModelSerializer):
    decision_libelle = serializers.CharField(source='get_decision_display', read_only=True)
    auteur_nom = serializers.SerializerMethodField()

    class Meta:
        model = Evaluation
        fields = '__all__'
        read_only_fields = ['auteur']

    def get_auteur_nom(self, e):
        return _nom(e.auteur)

    def validate(self, attrs):
        if attrs['partenaire'].etape not in (Partenaire.Etape.MISE_EN_OEUVRE, Partenaire.Etape.EVALUATION):
            raise serializers.ValidationError("L'évaluation annuelle se fait pendant la mise en œuvre du partenariat.")
        if attrs.get('decision') == Evaluation.Decision.CLORE and not (attrs.get('commentaire') or '').strip():
            raise serializers.ValidationError({'commentaire': "Dites pourquoi le partenariat est clos."})
        return attrs


# ─── Conventions ──────────────────────────────────────────────────────────────

class ConventionSerializer(serializers.ModelSerializer):
    partenaire_nom = serializers.CharField(source='partenaire.nom', read_only=True)
    type_libelle = serializers.CharField(source='get_type_display', read_only=True)
    statut_libelle = serializers.CharField(source='get_statut_display', read_only=True)
    projet_intitule = serializers.CharField(source='projet.intitule', read_only=True, default=None)
    opportunite_reference = serializers.CharField(source='opportunite.reference', read_only=True, default=None)

    class Meta:
        model = Convention
        fields = '__all__'
        read_only_fields = ['reference', 'statut', 'date_signature', 'motif_resiliation']

    def validate(self, attrs):
        statut = self.instance.statut if self.instance else C.BROUILLON
        if statut == C.RESILIEE:
            raise serializers.ValidationError("Une convention résiliée ne se modifie plus.")
        if statut != C.BROUILLON and set(attrs) - {'fichier'}:
            raise serializers.ValidationError("Seul le scan signé se dépose une fois la convention soumise ; le reste passe par un avenant.")
        debut = attrs.get('date_debut', self.instance and self.instance.date_debut)
        fin = attrs.get('date_fin', self.instance and self.instance.date_fin)
        if debut and fin and fin < debut:
            raise serializers.ValidationError({'date_fin': "La fin précède le début."})
        return attrs


class VisaSerializer(serializers.Serializer):
    etape = serializers.CharField(source='get_etape_display')
    decision = serializers.CharField(source='get_decision_display')
    auteur = serializers.SerializerMethodField()
    date = serializers.DateTimeField()
    commentaire = serializers.CharField()

    def get_auteur(self, v):
        return _nom(v.auteur)


class ObligationSerializer(serializers.ModelSerializer):
    type_libelle = serializers.CharField(source='get_type_display', read_only=True)
    verifie_par_nom = serializers.SerializerMethodField()

    class Meta:
        model = Obligation
        fields = '__all__'
        read_only_fields = ['pieces_verifiees', 'verifie_par']

    def get_verifie_par_nom(self, o):
        return _nom(o.verifie_par)

    def validate(self, attrs):
        convention = attrs.get('convention') or self.instance.convention
        if convention.statut == C.RESILIEE:
            raise serializers.ValidationError("La convention est résiliée.")
        if attrs.get('faite') and not attrs.get('date_faite') and not (self.instance and self.instance.date_faite):
            attrs['date_faite'] = date.today()
        if attrs.get('faite') is False:
            attrs['date_faite'] = None
        return attrs


class AvenantSerializer(serializers.ModelSerializer):
    class Meta:
        model = Avenant
        fields = '__all__'
        read_only_fields = ['numero']

    def validate(self, attrs):
        c = attrs['convention']
        if c.statut != C.SIGNEE:
            raise serializers.ValidationError("Un avenant porte sur une convention signée.")
        tranches = c.tranches.aggregate(t=Sum('montant'))['t'] or 0
        if attrs.get('montant') is not None and attrs['montant'] < tranches:
            raise serializers.ValidationError({'montant': f"Le montant ne peut pas descendre sous le total des tranches ({tranches:,} FCFA).".replace(',', ' ')})
        if attrs.get('date_fin') and c.date_debut and attrs['date_fin'] < c.date_debut:
            raise serializers.ValidationError({'date_fin': "La nouvelle fin précède le début de la convention."})
        return attrs


class TrancheSerializer(serializers.ModelSerializer):
    statut_libelle = serializers.CharField(source='get_statut_display', read_only=True)
    condition_libelle = serializers.CharField(source='condition.libelle', read_only=True, default=None)
    verse_par_nom = serializers.SerializerMethodField()

    class Meta:
        model = Tranche
        fields = '__all__'
        read_only_fields = ['numero', 'statut', 'date_versement', 'verse_par']

    def get_verse_par_nom(self, t):
        return _nom(t.verse_par)

    def validate(self, attrs):
        c = attrs.get('convention') or self.instance.convention
        if self.instance and self.instance.statut != Tranche.Statut.PREVUE:
            raise serializers.ValidationError("Une tranche versée ne se modifie plus.")
        if c.type != TypeConvention.SOUS_SUBVENTION:
            raise serializers.ValidationError("Les tranches concernent les conventions de sous-subvention.")
        if c.statut == C.RESILIEE:
            raise serializers.ValidationError("La convention est résiliée.")
        condition = attrs.get('condition')
        if condition and condition.convention_id != c.id:
            raise serializers.ValidationError({'condition': "Choisissez une obligation de cette convention."})
        autres = c.tranches.exclude(pk=self.instance.pk if self.instance else None).aggregate(t=Sum('montant'))['t'] or 0
        montant = attrs.get('montant', self.instance and self.instance.montant)
        if autres + montant > c.montant:
            raise serializers.ValidationError({'montant': "Le total des tranches dépasse le montant de la convention."})
        return attrs
