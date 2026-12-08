import os

from django.utils import timezone
from rest_framework import serializers

from . import regles
from .models import (Archive, Article, Bareme, Courrier, Immobilisation, Mouvement, Ressource, Reservation, Rubrique, Version,
                     Visite)

TAILLE_MAX = 20 * 1024 * 1024
MONTANT_MAX = 1_000_000_000  # FCFA par montant saisi : au-delà, la saisie est une erreur (et déborderait la base)
EXTENSIONS = {'.pdf', '.doc', '.docx', '.odt', '.xls', '.xlsx', '.ods', '.ppt', '.pptx', '.txt', '.csv', '.md',
              '.jpg', '.jpeg', '.png', '.eml', '.msg'}


def verifier_fichier(fichier):
    if fichier and os.path.splitext(fichier.name)[1].lower() not in EXTENSIONS:
        raise serializers.ValidationError(f"{fichier.name} : format non accepté (PDF, Office, texte, image ou courriel).")
    if fichier and fichier.size > TAILLE_MAX:
        raise serializers.ValidationError(f"{fichier.name} dépasse 20 Mo.")
    return fichier


class Noms(serializers.ModelSerializer):
    """Ajoute « <champ>_nom » pour chaque compte lié et « <champ>_libelle » pour chaque choix, en lecture seule."""
    comptes, choix = (), ()

    def to_representation(self, obj):
        data = super().to_representation(obj)
        for champ in self.comptes:
            data[f'{champ}_nom'] = regles.nom(getattr(obj, champ))
        for champ in self.choix:
            data[f'{champ}_libelle'] = getattr(obj, f'get_{champ}_display')()
        return data


# ─── Courrier et visites ──────────────────────────────────────────────────────

class CourrierSerializer(Noms):
    comptes, choix = ('impute_a', 'traite_par', 'enregistre_par'), ('sens', 'canal', 'statut')
    fichier = serializers.FileField(write_only=True, required=False, validators=[verifier_fichier])

    class Meta:
        model = Courrier
        fields = ['id', 'numero', 'sens', 'canal', 'date', 'correspondant', 'objet', 'reference', 'fichier', 'en_reponse_a',
                  'statut', 'impute_a', 'instructions', 'echeance', 'impute_le', 'suite', 'traite_le', 'cree_le']
        read_only_fields = ['numero', 'statut', 'impute_a', 'instructions', 'echeance', 'impute_le', 'suite', 'traite_le']

    def to_representation(self, obj):
        data = super().to_representation(obj)
        data.update(a_fichier=bool(obj.fichier), fichier_extension=os.path.splitext(obj.fichier.name)[1], en_retard=regles.en_retard(obj),
                    en_reponse_a_numero=obj.en_reponse_a.numero if obj.en_reponse_a else None)
        return data

    def validate(self, attrs):
        sens = attrs.get('sens', self.instance and self.instance.sens)
        if self.instance and sens != self.instance.sens:
            raise serializers.ValidationError({'sens': "Le sens d'un courrier enregistré ne change pas : son numéro en dépend."})
        arrivee = attrs.get('en_reponse_a')
        if arrivee and (sens != Courrier.Sens.DEPART or arrivee.sens != Courrier.Sens.ARRIVEE):
            raise serializers.ValidationError({'en_reponse_a': "Seul un départ répond, et à un courrier arrivé."})
        if attrs.get('date') and attrs['date'] > timezone.localdate():
            raise serializers.ValidationError({'date': "La date ne peut pas être dans le futur."})
        return attrs


class VisiteSerializer(Noms):
    comptes, choix = ('saisi_par',), ('type',)

    class Meta:
        model = Visite
        fields = ['id', 'type', 'date', 'personne', 'organisme', 'contact', 'objet', 'personne_vue', 'suite']


# ─── Archives ─────────────────────────────────────────────────────────────────

class RubriqueSerializer(Noms):
    choix = ('sort_final',)

    class Meta:
        model = Rubrique
        fields = ['id', 'code', 'intitule', 'duree', 'sort_final']
        extra_kwargs = {'duree': {'max_value': 200}}  # au-delà, la fin de conservation sortirait du calendrier


class VersionSerializer(Noms):
    comptes = ('deposee_par',)

    class Meta:
        model = Version
        fields = ['id', 'numero', 'commentaire', 'date']

    def to_representation(self, obj):
        return {**super().to_representation(obj), 'nom_fichier': os.path.basename(obj.fichier.name)}


class ArchiveSerializer(Noms):
    comptes, choix = ('depose_par',), ('acces',)
    fichier = serializers.FileField(write_only=True, validators=[verifier_fichier])
    commentaire = serializers.CharField(write_only=True, required=False, allow_blank=True, max_length=300)

    class Meta:
        model = Archive
        fields = ['id', 'rubrique', 'titre', 'reference', 'date_document', 'auteur', 'mots_cles', 'description', 'acces',
                  'fichier', 'commentaire', 'depose_par', 'cree_le']
        read_only_fields = ['depose_par']

    def get_fields(self):
        champs = super().get_fields()
        if self.instance is not None:  # en modification, le fichier passe par une nouvelle version
            champs['fichier'].required = False
        return champs

    def to_representation(self, obj):
        data = super().to_representation(obj)
        data.update(rubrique_libelle=str(obj.rubrique), fin_conservation=regles.fin_conservation(obj),
                    eliminable=regles.eliminable(obj), sort_final_libelle=obj.rubrique.get_sort_final_display(),
                    versions=VersionSerializer(obj.versions.all(), many=True).data)
        return data


# ─── Missions ─────────────────────────────────────────────────────────────────

class BaremeSerializer(serializers.ModelSerializer):
    class Meta:
        model = Bareme
        fields = ['id', 'zone', 'indemnite_jour', 'hebergement_nuit']


class DemandeMissionSerializer(serializers.Serializer):
    """Partie « frais » de la demande ; le reste (dates, projet, ligne) est validé par la comptabilité."""
    bareme            = serializers.PrimaryKeyRelatedField(queryset=Bareme.objects.all(), error_messages={
        'required': "Choisissez la zone du barème.", 'null': "Choisissez la zone du barème."})
    transport         = serializers.IntegerField(min_value=0, max_value=MONTANT_MAX, default=0)
    autres_frais      = serializers.IntegerField(min_value=0, max_value=MONTANT_MAX, default=0)
    avance            = serializers.IntegerField(min_value=0, required=False, allow_null=True)
    structure_accueil = serializers.CharField(max_length=200, required=False, allow_blank=True, default='')


# ─── Stocks, immobilisations, ressources ──────────────────────────────────────

class ArticleSerializer(serializers.ModelSerializer):
    class Meta:
        model = Article
        fields = ['id', 'designation', 'unite', 'seuil']

    def to_representation(self, obj):
        data = super().to_representation(obj)
        if hasattr(obj, 'solde'):
            data.update(entrees=obj.entrees, sorties=obj.sorties, solde=obj.solde, alerte=obj.solde <= obj.seuil)
        return data


class MouvementSerializer(Noms):
    comptes, choix = ('auteur',), ('sens',)

    class Meta:
        model = Mouvement
        fields = ['id', 'article', 'sens', 'quantite', 'date', 'numero', 'tiers', 'motif']
        read_only_fields = ['numero']
        extra_kwargs = {'quantite': {'min_value': 1}}


class ImmobilisationSerializer(Noms):
    comptes, choix = ('affecte_a',), ('categorie', 'sortie')

    class Meta:
        model = Immobilisation
        fields = ['id', 'code', 'designation', 'categorie', 'numero_serie', 'date_acquisition', 'valeur', 'site', 'affecte_a',
                  'sortie', 'date_sortie', 'note']
        read_only_fields = ['code']

    def validate(self, attrs):
        def valeur(champ):
            return attrs.get(champ, getattr(self.instance, champ, None))

        if not valeur('sortie'):
            attrs['date_sortie'] = None  # en service, ou remis en service : la date de sortie tombe avec le motif
        elif not valeur('date_sortie'):
            raise serializers.ValidationError({'date_sortie': "Une sortie du registre porte son motif et sa date."})
        else:
            attrs['affecte_a'] = None  # un bien sorti n'est plus affecté à personne
        return attrs


class RessourceSerializer(Noms):
    choix = ('type',)

    class Meta:
        model = Ressource
        fields = ['id', 'nom', 'type', 'description', 'active']


class ReservationSerializer(Noms):
    comptes = ('demandeur',)

    class Meta:
        model = Reservation
        fields = ['id', 'ressource', 'debut', 'fin', 'objet', 'demandeur']
        read_only_fields = ['demandeur']

    def to_representation(self, obj):
        return {**super().to_representation(obj), 'ressource_nom': obj.ressource.nom}

    def validate(self, attrs):
        ressource, debut, fin = attrs['ressource'], attrs['debut'], attrs['fin']
        if fin <= debut:
            raise serializers.ValidationError({'fin': "La fin doit suivre le début."})
        if not ressource.active:
            raise serializers.ValidationError({'ressource': f"{ressource.nom} n'est plus proposé à la réservation."})
        conflit = ressource.reservations.filter(debut__lt=fin, fin__gt=debut).first()
        if conflit:
            debut_c, fin_c = timezone.localtime(conflit.debut), timezone.localtime(conflit.fin)
            raise serializers.ValidationError(
                f"{ressource.nom} est déjà réservé du {debut_c:%d/%m/%Y %H:%M} au {fin_c:%d/%m/%Y %H:%M} ({conflit.objet}).")
        return attrs
