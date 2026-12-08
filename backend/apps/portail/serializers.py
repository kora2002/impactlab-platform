import re
from urllib.parse import urlparse

from django.contrib.auth.password_validation import validate_password
from django.db import transaction
from rest_framework import serializers

from apps.beneficiaires.models import Beneficiaire
from apps.projets.models import Projet
from apps.users.models import Utilisateur

from .models import EVENEMENTS, PORTEES, Abonnement, Application, ComptePortail, Consentement, Envoi, Fusion, Identifiant, PaiementEnLigne
from .regles import FICHES, PLAFOND, adresse_interdite


def nom_fiche(compte):
    fiche = FICHES[compte.espace].objects.filter(pk=compte.fiche).first()
    return str(fiche) if fiche else "Fiche supprimée"


def _codes(valeurs, permis, quoi):
    codes = {code for code, _ in permis}
    if not isinstance(valeurs, list) or not valeurs or not set(valeurs) <= codes:
        raise serializers.ValidationError(f"Choisissez au moins un élément parmi : {', '.join(sorted(codes))} ({quoi}).")
    return sorted(set(valeurs))


class ApplicationSerializer(serializers.ModelSerializer):
    plateforme_libelle = serializers.CharField(source='get_plateforme_display', read_only=True)
    cree_par_nom = serializers.CharField(source='cree_par.get_full_name', read_only=True)

    class Meta:
        model = Application
        fields = ['id', 'nom', 'plateforme', 'plateforme_libelle', 'prefixe', 'portees', 'cree_par_nom', 'cree_le', 'utilise_le', 'revoquee_le']
        read_only_fields = ['prefixe', 'cree_le', 'utilise_le', 'revoquee_le']

    def validate_portees(self, valeurs):
        return _codes(valeurs, PORTEES, "portées en lecture")


class AbonnementSerializer(serializers.ModelSerializer):
    """Le secret n'est montré qu'à la création (vue AbonnementListView)."""

    class Meta:
        model = Abonnement
        fields = ['id', 'nom', 'url', 'evenements', 'actif', 'cree_le']
        read_only_fields = ['cree_le']

    def validate_url(self, url):
        if urlparse(url).scheme not in ('http', 'https'):
            raise serializers.ValidationError("L'adresse doit commencer par https:// (ou http:// en essai).")
        motif = adresse_interdite(url)
        if motif:
            raise serializers.ValidationError(motif)
        return url

    def validate_evenements(self, valeurs):
        return _codes(valeurs, EVENEMENTS, "événements")


class EnvoiSerializer(serializers.ModelSerializer):
    abonnement_nom = serializers.CharField(source='abonnement.nom', read_only=True)

    class Meta:
        model = Envoi
        fields = ['id', 'abonnement', 'abonnement_nom', 'evenement', 'corps', 'code_http', 'reussi', 'erreur', 'date']


class IdentifiantSerializer(serializers.ModelSerializer):
    class Meta:
        model = Identifiant
        fields = ['id', 'nature', 'valeur']


class ConsentementSerializer(serializers.ModelSerializer):
    source_libelle = serializers.CharField(source='get_source_display', read_only=True)
    saisi_par_nom = serializers.SerializerMethodField()

    class Meta:
        model = Consentement
        fields = ['id', 'accorde', 'source', 'source_libelle', 'saisi_par_nom', 'date']

    def get_saisi_par_nom(self, consentement):
        return consentement.saisi_par.get_full_name() or consentement.saisi_par.username if consentement.saisi_par else ""


class FusionSerializer(serializers.ModelSerializer):
    par_nom = serializers.CharField(source='par.get_full_name', read_only=True)
    principal_nom = serializers.CharField(source='principal.nom_complet', read_only=True)

    class Meta:
        model = Fusion
        fields = ['id', 'principal', 'principal_nom', 'doublon', 'par_nom', 'date']


# Corps des actions : un corps qui n'est pas un objet ou une valeur mal formée répond 400, jamais 500

class FusionDemandeSerializer(serializers.Serializer):
    principal = serializers.PrimaryKeyRelatedField(queryset=Beneficiaire.objects.all())
    doublon = serializers.PrimaryKeyRelatedField(queryset=Beneficiaire.objects.all())


class AccesSerializer(serializers.Serializer):
    actif = serializers.BooleanField()


class RetourSerializer(serializers.Serializer):
    reussi = serializers.BooleanField(default=True)


class ComptePortailSerializer(serializers.ModelSerializer):
    """Création par la Direction : le compte de connexion naît avec le lien vers la fiche, au rôle interne le plus restreint."""
    identifiant = serializers.CharField(write_only=True, max_length=150)
    mot_de_passe = serializers.CharField(write_only=True, validators=[validate_password])
    email = serializers.EmailField(write_only=True, required=False, allow_blank=True)
    espace_libelle = serializers.CharField(source='get_espace_display', read_only=True)
    nom = serializers.SerializerMethodField()
    connexion = serializers.SerializerMethodField()

    class Meta:
        model = ComptePortail
        fields = ['id', 'espace', 'espace_libelle', 'fiche', 'nom', 'identifiant', 'mot_de_passe', 'email', 'connexion', 'cree_le']
        validators = []  # l'unicité (espace, fiche) est contrôlée dans validate, avec un message clair

    def get_nom(self, compte):
        return nom_fiche(compte)

    def get_connexion(self, compte):
        u = compte.utilisateur
        return {"identifiant": u.username, "actif": u.is_active, "derniere": u.last_login}

    def validate(self, donnees):
        if not FICHES[donnees['espace']].objects.filter(pk=donnees['fiche']).exists():
            raise serializers.ValidationError({'fiche': "Cette fiche n'existe pas dans le registre de cet espace."})
        if ComptePortail.objects.filter(espace=donnees['espace'], fiche=donnees['fiche']).exists():
            raise serializers.ValidationError({'fiche': "Cette fiche a déjà un compte du portail."})
        if Utilisateur.objects.filter(username__iexact=donnees['identifiant']).exists():
            raise serializers.ValidationError({'identifiant': "Cet identifiant est déjà pris."})
        return donnees

    @transaction.atomic
    def create(self, donnees):
        fiche = FICHES[donnees['espace']].objects.get(pk=donnees['fiche'])
        utilisateur = Utilisateur.objects.create_user(donnees['identifiant'], donnees.get('email', ''), donnees['mot_de_passe'],
                                                      first_name=str(fiche)[:150], role=Utilisateur.Role.TERRAIN)
        return ComptePortail.objects.create(utilisateur=utilisateur, espace=donnees['espace'], fiche=donnees['fiche'],
                                            cree_par=self.context['request'].user)


class PaiementEnLigneSerializer(serializers.ModelSerializer):
    objet_libelle = serializers.CharField(source='get_objet_display', read_only=True)
    operateur_libelle = serializers.CharField(source='get_operateur_display', read_only=True)
    statut_libelle = serializers.CharField(source='get_statut_display', read_only=True)
    projet = serializers.PrimaryKeyRelatedField(queryset=Projet.objects.filter(phase__in=('demarrage', 'execution')),
                                                required=False, allow_null=True)
    projet_intitule = serializers.CharField(source='projet.intitule', read_only=True, default="")
    montant = serializers.IntegerField(min_value=100, max_value=PLAFOND)
    payeur = serializers.SerializerMethodField()
    suite = serializers.SerializerMethodField()

    class Meta:
        model = PaiementEnLigne
        fields = ['id', 'reference', 'objet', 'objet_libelle', 'operateur', 'operateur_libelle', 'telephone', 'montant', 'annee',
                  'projet', 'projet_intitule', 'statut', 'statut_libelle', 'reference_operateur', 'cree_le', 'confirme_le', 'payeur', 'suite']
        read_only_fields = ['reference', 'objet', 'annee', 'statut', 'reference_operateur', 'cree_le', 'confirme_le']

    def validate_telephone(self, telephone):
        if len(re.sub(r"\D", "", telephone)) < 8:
            raise serializers.ValidationError("Numéro Mobile Money incomplet.")
        return telephone

    def get_payeur(self, paiement):
        return nom_fiche(paiement.compte)

    def get_suite(self, paiement):
        """Ce que le paiement a produit : reçu de cotisation ou don, et la ligne de relevé à rapprocher."""
        if paiement.cotisation_id:
            enregistrement = f"Cotisation {paiement.annee}, reçu {paiement.cotisation.numero_recu}"
        elif paiement.don_id:
            enregistrement = f"Don {paiement.don.numero} ({paiement.don.get_statut_display().lower()})"
        else:
            enregistrement = ""
        releve = paiement.ligne_releve
        return {"enregistrement": enregistrement, "releve": releve.compte_tresorerie.libelle if releve else "",
                "rapproche": bool(releve and releve.ligne_ecriture_id)}
