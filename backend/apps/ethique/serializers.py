import os
from datetime import date

from django.contrib.auth import get_user_model
from rest_framework import serializers

from . import regles
from .models import Acces, Alerte, Audition, Declaration, Formation, Habilitation, Message, Piece

PIECES_MAX, TAILLE_MAX = 5, 10 * 1024 * 1024
EXTENSIONS = {'.pdf', '.jpg', '.jpeg', '.png', '.doc', '.docx', '.txt', '.mp3', '.m4a', '.ogg', '.wav', '.mp4'}


def verifier_fichiers(fichiers):
    """Au plus 5 pièces de 10 Mo, aux formats courants : c'est la porte d'entrée publique."""
    if len(fichiers) > PIECES_MAX:
        raise serializers.ValidationError({'fichiers': f"{PIECES_MAX} pièces au plus."})
    for fichier in fichiers:
        if os.path.splitext(fichier.name)[1].lower() not in EXTENSIONS:
            raise serializers.ValidationError({'fichiers': f"{fichier.name} : format non accepté (PDF, image, Word, texte, audio ou vidéo)."})
        if fichier.size > TAILLE_MAX:
            raise serializers.ValidationError({'fichiers': f"{fichier.name} dépasse 10 Mo."})
    return fichiers


# ─── Canal public ─────────────────────────────────────────────────────────────

class SignalementSerializer(serializers.ModelSerializer):
    faits = serializers.CharField(max_length=10000)

    class Meta:
        model = Alerte
        fields = ['categorie', 'faits', 'lieu', 'date_faits', 'personnes_visees', 'anonyme', 'nom', 'contact']
        extra_kwargs = {'personnes_visees': {'max_length': 2000}}

    def validate(self, donnees):
        if donnees.get('anonyme', True):
            donnees['nom'] = donnees['contact'] = ''
        elif not donnees.get('nom', '').strip():
            raise serializers.ValidationError({'nom': "Indiquez votre nom, ou choisissez l'anonymat."})
        return donnees


def suivi(alerte):
    """Ce que le lanceur voit de son alerte : l'état et les échanges, sans aucun nom de l'équipe."""
    return {
        'numero': alerte.numero, 'categorie': alerte.get_categorie_display(), 'statut': alerte.get_statut_display(),
        'date_reception': alerte.date_reception, 'close': alerte.statut == Alerte.Statut.CLOSE,
        'messages': [{'de_lanceur': m.auteur_id is None, 'texte': m.texte, 'date': m.date} for m in alerte.messages.all()],
        'pieces': alerte.pieces.filter(deposee_par__isnull=True).count(),
    }


# ─── Traitement ───────────────────────────────────────────────────────────────

class MessageSerializer(serializers.ModelSerializer):
    auteur_nom = serializers.SerializerMethodField()

    class Meta:
        model = Message
        fields = ['id', 'auteur_nom', 'texte', 'date']

    def get_auteur_nom(self, message):
        return regles.nom(message.auteur) if message.auteur_id else None


class PieceSerializer(serializers.ModelSerializer):
    nom = serializers.SerializerMethodField()
    deposee_par_nom = serializers.SerializerMethodField()

    class Meta:
        model = Piece
        fields = ['id', 'nom', 'libelle', 'deposee_par_nom', 'date']

    def get_nom(self, piece):
        return os.path.basename(piece.fichier.name)

    def get_deposee_par_nom(self, piece):
        return regles.nom(piece.deposee_par) if piece.deposee_par_id else None


class AuditionSerializer(serializers.ModelSerializer):
    auteur_nom = serializers.SerializerMethodField()

    class Meta:
        model = Audition
        fields = ['id', 'date', 'personne', 'qualite', 'compte_rendu', 'auteur_nom']

    def get_auteur_nom(self, audition):
        return regles.nom(audition.auteur)


class AccesSerializer(serializers.ModelSerializer):
    compte_nom = serializers.SerializerMethodField()

    class Meta:
        model = Acces
        fields = ['compte_nom', 'action', 'date']

    def get_compte_nom(self, acces):
        return regles.nom(acces.compte)


class AlerteListSerializer(serializers.ModelSerializer):
    echeance = serializers.SerializerMethodField()
    retard = serializers.SerializerMethodField()

    class Meta:
        model = Alerte
        fields = ['id', 'numero', 'categorie', 'statut', 'date_reception', 'niveau', 'echeance', 'retard']

    def get_echeance(self, alerte):
        e = regles.echeance(alerte)
        return {'libelle': e[0], 'date': e[1], 'referent': e[2]} if e else None

    def get_retard(self, alerte):
        return regles.en_retard(alerte)


class AlerteSerializer(AlerteListSerializer):
    messages = MessageSerializer(many=True, read_only=True)
    pieces = PieceSerializer(many=True, read_only=True)
    auditions = AuditionSerializer(many=True, read_only=True)
    journal = serializers.SerializerMethodField()
    mis_en_cause_noms = serializers.SerializerMethodField()

    class Meta:
        model = Alerte
        exclude = ['code_hache']

    def get_journal(self, alerte):
        return AccesSerializer(alerte.acces.select_related('compte')[:100], many=True).data

    def get_mis_en_cause_noms(self, alerte):
        return [{'id': c.id, 'nom': regles.nom(c)} for c in alerte.mis_en_cause.all()]


class AlerteModifSerializer(serializers.ModelSerializer):
    mis_en_cause = serializers.PrimaryKeyRelatedField(many=True, queryset=get_user_model().objects.filter(is_active=True))

    class Meta:
        model = Alerte
        fields = ['mesures_conservatoires', 'mis_en_cause']


class HabilitationSerializer(serializers.ModelSerializer):
    compte_nom = serializers.SerializerMethodField()
    accorde_par_nom = serializers.SerializerMethodField()

    class Meta:
        model = Habilitation
        fields = ['id', 'compte', 'compte_nom', 'qualite', 'date', 'accorde_par_nom']
        extra_kwargs = {'compte': {'queryset': get_user_model().objects.filter(is_active=True), 'validators': []}}

    def get_compte_nom(self, habilitation):
        return regles.nom(habilitation.compte)

    def get_accorde_par_nom(self, habilitation):
        return regles.nom(habilitation.accorde_par)

    def validate_compte(self, compte):
        if Habilitation.objects.filter(compte=compte).exists():
            raise serializers.ValidationError("Ce compte est déjà habilité.")
        return compte


# ─── Conflits d'intérêts, campagne ────────────────────────────────────────────

class DeclarationSerializer(serializers.ModelSerializer):
    declarant = serializers.SerializerMethodField()
    objet = serializers.SerializerMethodField()

    class Meta:
        model = Declaration
        fields = ['id', 'type', 'compte', 'mandat', 'declarant', 'annee', 'aucun', 'interets',
                  'resolution', 'fournisseur', 'intervenant', 'objet', 'date']
        read_only_fields = ['compte', 'date']
        extra_kwargs = {'annee': {'required': False}}

    def get_declarant(self, d):
        return f"{d.mandat.personne} ({d.mandat.organe.code})" if d.mandat_id else regles.nom(d.compte)

    def get_objet(self, d):
        if d.resolution_id:
            return f"Résolution {d.resolution.numero} — {d.resolution.libelle}"
        if d.fournisseur_id:
            return f"Fournisseur {d.fournisseur.nom}"
        if d.intervenant_id:
            return f"Intervenant {d.intervenant.nom}"
        return None

    def validate(self, donnees):
        requete = self.context['request']
        objets = [cle for cle in ('resolution', 'fournisseur', 'intervenant') if donnees.get(cle)]
        mandat = donnees.get('mandat')
        if mandat and requete.user.role != 'direction' and not regles.habilite(requete.user):
            raise serializers.ValidationError({'mandat': "Seuls la Direction et le référent déclarent pour un mandataire."})
        donnees['interets'] = donnees.get('interets', '').strip()
        if donnees['type'] == Declaration.Type.ANNUELLE:
            if objets:
                raise serializers.ValidationError("Une déclaration annuelle ne porte pas sur un objet précis.")
            if donnees.get('aucun'):
                donnees['interets'] = ''
            elif not donnees['interets']:
                raise serializers.ValidationError({'interets': "Cochez « aucun conflit » ou décrivez vos intérêts."})
            donnees['annee'] = donnees.get('annee') or date.today().year
            declarant = {'mandat': mandat} if mandat else {'compte': requete.user}
            if Declaration.objects.filter(type=Declaration.Type.ANNUELLE, annee=donnees['annee'], **declarant).exists():
                raise serializers.ValidationError(f"La déclaration annuelle {donnees['annee']} est déjà faite.")
        else:
            attendus = ['resolution'] if mandat else ['fournisseur', 'intervenant']
            if len(objets) != 1 or objets[0] not in attendus:
                raise serializers.ValidationError(
                    "Un mandataire déclare un conflit sur une résolution." if mandat
                    else "Choisissez un seul fournisseur ou un seul intervenant.")
            if not donnees['interets']:
                raise serializers.ValidationError({'interets': "Décrivez la nature du lien."})
            donnees['aucun'], donnees['annee'] = False, date.today().year
        return donnees


class FormationSerializer(serializers.ModelSerializer):
    compte_nom = serializers.SerializerMethodField()

    class Meta:
        model = Formation
        fields = ['id', 'compte', 'compte_nom', 'theme', 'intitule', 'date', 'organisme']
        extra_kwargs = {'compte': {'queryset': get_user_model().objects.filter(is_active=True)}}

    def get_compte_nom(self, formation):
        return regles.nom(formation.compte)
