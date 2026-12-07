from decimal import Decimal

from rest_framework import serializers

from . import calculs
from .models import Absence, Agent, AjustementConge, Contrat, FeuilleTemps, LigneTemps, Piece, Reglage


def _valeur(serializer, attrs, champ):
    return attrs.get(champ, getattr(serializer.instance, champ, None))


class ReglageSerializer(serializers.ModelSerializer):
    class Meta:
        model = Reglage
        fields = ['jours_par_mois', 'taux_charges']

    def validate_jours_par_mois(self, valeur):
        if valeur <= 0:
            raise serializers.ValidationError("Le nombre de jours doit être positif.")
        return valeur

    def validate_taux_charges(self, valeur):
        if not 0 <= valeur <= 100:
            raise serializers.ValidationError("Un pourcentage entre 0 et 100.")
        return valeur


class AgentSerializer(serializers.ModelSerializer):
    superieur_nom = serializers.StringRelatedField(source='superieur')  # None sans supérieur (« superieur.__str__ » donnerait celui de None)
    compte_nom = serializers.CharField(source='compte.username', read_only=True, default=None)

    class Meta:
        model = Agent
        fields = '__all__'
        read_only_fields = ['matricule']

    def validate(self, attrs):
        superieur = _valeur(self, attrs, 'superieur')
        if self.instance and superieur and superieur.pk == self.instance.pk:
            raise serializers.ValidationError({'superieur': "Un agent ne peut pas être son propre supérieur."})
        sortie = _valeur(self, attrs, 'date_sortie')
        if sortie and sortie < _valeur(self, attrs, 'date_entree'):
            raise serializers.ValidationError({'date_sortie': "La sortie précède l'entrée."})
        return attrs


class ContratSerializer(serializers.ModelSerializer):
    type_libelle = serializers.CharField(source='get_type_display', read_only=True)

    class Meta:
        model = Contrat
        fields = '__all__'

    def validate(self, attrs):
        agent, debut, fin = (_valeur(self, attrs, c) for c in ('agent', 'debut', 'fin'))
        if fin and fin < debut:
            raise serializers.ValidationError({'fin': "La fin précède le début."})
        autres = agent.contrats.exclude(pk=getattr(self.instance, 'pk', None)).exclude(fin__lt=debut)
        if (autres.filter(debut__lte=fin) if fin else autres).exists():
            raise serializers.ValidationError({'debut': "Ce contrat chevauche un autre contrat de l'agent : renseignez d'abord la fin du précédent."})
        return attrs


class PieceSerializer(serializers.ModelSerializer):
    class Meta:
        model = Piece
        fields = '__all__'


class AjustementSerializer(serializers.ModelSerializer):
    class Meta:
        model = AjustementConge
        fields = '__all__'

    def validate_jours(self, valeur):
        if valeur == 0:
            raise serializers.ValidationError("Un ajustement de zéro jour n'a pas de sens.")
        return valeur


class FeuilleSerializer(serializers.ModelSerializer):
    agent_nom = serializers.CharField(source='agent.__str__', read_only=True)
    heures = serializers.SerializerMethodField()

    class Meta:
        model = FeuilleTemps
        fields = '__all__'
        read_only_fields = ['statut', 'note', 'validee_par', 'validee_le']
        validators = []  # l'unicité agent et mois est contrôlée dans validate, avec un message clair

    def get_heures(self, feuille):
        return float(sum(l.heures for l in feuille.lignes.all()))

    def validate_mois(self, valeur):
        return valeur.replace(day=1)

    def validate(self, attrs):
        agent, mois = _valeur(self, attrs, 'agent'), _valeur(self, attrs, 'mois')
        if FeuilleTemps.objects.filter(agent=agent, mois=mois).exclude(pk=getattr(self.instance, 'pk', None)).exists():
            raise serializers.ValidationError({'mois': "Une feuille existe déjà pour cet agent et ce mois."})
        return attrs


class LigneTempsSerializer(serializers.ModelSerializer):
    projet_code = serializers.CharField(source='projet.code', read_only=True, default=None)
    activite_libelle = serializers.CharField(source='activite.libelle', read_only=True, default=None)

    class Meta:
        model = LigneTemps
        fields = '__all__'

    def validate(self, attrs):
        feuille, projet, activite, heures = (_valeur(self, attrs, c) for c in ('feuille', 'projet', 'activite', 'heures'))
        if feuille.statut not in (FeuilleTemps.Statut.BROUILLON, FeuilleTemps.Statut.REJETEE):
            raise serializers.ValidationError({'feuille': "Cette feuille est soumise ou validée : elle ne se modifie plus."})
        if activite and (not projet or activite.projet_id != projet.id):
            raise serializers.ValidationError({'activite': "Cette activité n'appartient pas au projet choisi."})
        if not Decimal('0.25') <= heures <= 744:
            raise serializers.ValidationError({'heures': "Entre un quart d'heure et 744 heures (un mois entier)."})
        return attrs


class AbsenceSerializer(serializers.ModelSerializer):
    agent_nom = serializers.CharField(source='agent.__str__', read_only=True)
    type_libelle = serializers.CharField(source='get_type_display', read_only=True)

    class Meta:
        model = Absence
        fields = '__all__'
        read_only_fields = ['jours', 'statut', 'decide_par', 'decide_le', 'note']

    def validate(self, attrs):
        agent, debut, fin = (_valeur(self, attrs, c) for c in ('agent', 'debut', 'fin'))
        if fin < debut:
            raise serializers.ValidationError({'fin': "La fin précède le début."})
        attrs['jours'] = calculs.jours_ouvrables(debut, fin)
        if not attrs['jours']:
            raise serializers.ValidationError({'fin': "Aucun jour ouvrable sur cette période."})
        en_cours = agent.absences.filter(statut__in=(Absence.Statut.DEMANDEE, Absence.Statut.VALIDEE), debut__lte=fin, fin__gte=debut)
        if en_cours.exclude(pk=getattr(self.instance, 'pk', None)).exists():
            raise serializers.ValidationError({'debut': "Cette période recoupe une autre absence demandée ou validée."})
        return attrs
