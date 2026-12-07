from rest_framework import serializers

from . import calculs
from .models import Avis, Contenu, Critere, LigneBudget, Modele, Proposition, Section, SectionModele


def _nom(compte):
    return (compte.get_full_name() or compte.username) if compte else None


class SectionModeleSerializer(serializers.ModelSerializer):
    class Meta:
        model = SectionModele
        fields = '__all__'


class ModeleSerializer(serializers.ModelSerializer):
    bailleur_nom = serializers.CharField(source='bailleur.nom', read_only=True, default=None)
    sections = SectionModeleSerializer(many=True, read_only=True)

    class Meta:
        model = Modele
        fields = '__all__'


class ContenuSerializer(serializers.ModelSerializer):
    categorie_libelle = serializers.CharField(source='get_categorie_display', read_only=True)
    auteur_nom = serializers.SerializerMethodField()

    class Meta:
        model = Contenu
        fields = '__all__'
        read_only_fields = ['auteur']

    def get_auteur_nom(self, contenu):
        return _nom(contenu.auteur)


class PropositionSerializer(serializers.ModelSerializer):
    bailleur_nom = serializers.CharField(source='bailleur.nom', read_only=True)
    programme_nom = serializers.CharField(source='programme.nom', read_only=True)
    modele_nom = serializers.CharField(source='modele.nom', read_only=True, default=None)
    projet_code = serializers.CharField(source='projet.code', read_only=True, default=None)
    statut_libelle = serializers.CharField(source='get_statut_display', read_only=True)
    type_libelle = serializers.CharField(source='get_type_display', read_only=True)
    redacteur_nom = serializers.SerializerMethodField()

    class Meta:
        model = Proposition
        fields = '__all__'
        read_only_fields = ['reference', 'redacteur', 'statut', 'date_soumission', 'motifs_rejet', 'lecons', 'projet']

    def get_redacteur_nom(self, proposition):
        return _nom(proposition.redacteur)

    def validate(self, attrs):
        if self.instance:
            if self.instance.statut != Proposition.Statut.REDACTION:
                raise serializers.ValidationError("La proposition ne se modifie qu'en rédaction.")
            for champ in ('modele', 'programme', 'bailleur'):
                if champ in attrs and attrs[champ] != getattr(self.instance, champ):
                    raise serializers.ValidationError({champ: "Ne change plus après la création."})
        debut, fin = attrs.get('debut_prevu', getattr(self.instance, 'debut_prevu', None)), attrs.get('fin_prevue', getattr(self.instance, 'fin_prevue', None))
        if debut and fin and fin < debut:
            raise serializers.ValidationError({'fin_prevue': "La fin précède le début."})
        if attrs.get('taux_change') is not None and attrs['taux_change'] <= 0:
            raise serializers.ValidationError({'taux_change': "Le taux de change doit être positif."})
        return attrs


class SectionSerializer(serializers.ModelSerializer):
    contributeur_nom = serializers.SerializerMethodField()
    validee_par_nom = serializers.SerializerMethodField()
    compte = serializers.SerializerMethodField()
    depasse = serializers.SerializerMethodField()

    class Meta:
        model = Section
        fields = '__all__'
        read_only_fields = ['proposition', 'ordre', 'titre', 'consigne', 'limite', 'unite', 'validee_par', 'date_validation']

    def get_contributeur_nom(self, section):
        return _nom(section.contributeur)

    def get_validee_par_nom(self, section):
        return _nom(section.validee_par)

    def get_compte(self, section):
        return calculs.compte(section)

    def get_depasse(self, section):
        return calculs.depasse(section)

    def validate(self, attrs):
        if self.instance.proposition.statut != Proposition.Statut.REDACTION:
            raise serializers.ValidationError("Les sections ne se modifient qu'en rédaction.")
        if self.instance.date_validation:
            raise serializers.ValidationError("Section validée : déverrouillez-la pour la modifier.")
        return attrs


class LigneBudgetSerializer(serializers.ModelSerializer):
    categorie_libelle = serializers.CharField(source='get_categorie_display', read_only=True)
    montant = serializers.SerializerMethodField()

    class Meta:
        model = LigneBudget
        fields = '__all__'

    def get_montant(self, ligne):
        return calculs.montant(ligne)

    def validate(self, attrs):
        proposition = attrs.get('proposition', getattr(self.instance, 'proposition', None))
        if self.instance and 'proposition' in attrs and attrs['proposition'] != self.instance.proposition:
            raise serializers.ValidationError({'proposition': "Une ligne ne change pas de proposition."})
        if proposition.statut != Proposition.Statut.REDACTION:
            raise serializers.ValidationError("Le budget ne se modifie qu'en rédaction.")
        quantite = attrs.get('quantite', getattr(self.instance, 'quantite', 1))
        if quantite <= 0:
            raise serializers.ValidationError({'quantite': "La quantité doit être positive."})
        ligne = LigneBudget(quantite=quantite, cout_unitaire=attrs.get('cout_unitaire', getattr(self.instance, 'cout_unitaire', 0)))
        if attrs.get('cofinance', getattr(self.instance, 'cofinance', 0)) > calculs.montant(ligne):
            raise serializers.ValidationError({'cofinance': "La part cofinancée dépasse le montant de la ligne."})
        return attrs


class CritereSerializer(serializers.ModelSerializer):
    coche_par_nom = serializers.SerializerMethodField()

    class Meta:
        model = Critere
        fields = '__all__'
        read_only_fields = ['coche_par', 'date_coche']

    def get_coche_par_nom(self, critere):
        return _nom(critere.coche_par)

    def validate(self, attrs):
        proposition = attrs.get('proposition', getattr(self.instance, 'proposition', None))
        if proposition.statut not in (Proposition.Statut.REDACTION, Proposition.Statut.DE):
            raise serializers.ValidationError("La liste de contrôle se modifie en rédaction ou chez la DE.")
        return attrs


class AvisSerializer(serializers.ModelSerializer):
    auteur_nom = serializers.SerializerMethodField()
    decision_libelle = serializers.CharField(source='get_decision_display', read_only=True)
    etape_libelle = serializers.CharField(source='get_etape_display', read_only=True)

    class Meta:
        model = Avis
        fields = '__all__'

    def get_auteur_nom(self, avis):
        return _nom(avis.auteur)
