from datetime import date

from rest_framework import serializers

from . import calculs
from .models import Echeance, Evaluation, LignePlan, PlanSE, RecommandationEvaluation, Retour


class PlanSESerializer(serializers.ModelSerializer):
    class Meta:
        model = PlanSE
        fields = '__all__'
        read_only_fields = ['statut', 'date_validation_se', 'date_validation_de']
        extra_kwargs = {'budget': {'required': False}}

    def create(self, validated_data):
        validated_data.setdefault('budget', calculs.budget_par_defaut(validated_data['projet'].budget))
        return super().create(validated_data)


class LignePlanSerializer(serializers.ModelSerializer):
    responsable_nom = serializers.CharField(source='responsable.nom', read_only=True, allow_null=True)

    class Meta:
        model = LignePlan
        fields = '__all__'

    def validate(self, data):
        plan = data.get('plan', getattr(self.instance, 'plan', None))
        if plan and plan.statut != PlanSE.Statut.BROUILLON:
            raise serializers.ValidationError("Plan soumis ou validé : renvoyez-le en brouillon pour le modifier.")
        return data


class EcheanceSerializer(serializers.ModelSerializer):
    projet_code = serializers.CharField(source='projet.code', read_only=True)
    libelle     = serializers.CharField(source='get_type_display', read_only=True)

    class Meta:
        model = Echeance
        fields = '__all__'


class EvaluationSerializer(serializers.ModelSerializer):
    projet_code = serializers.CharField(source='projet.code', read_only=True)
    note        = serializers.SerializerMethodField()

    class Meta:
        model = Evaluation
        fields = '__all__'

    def get_note(self, evaluation):
        return calculs.note_moyenne(evaluation.criteres)

    def validate_criteres(self, criteres):
        if not isinstance(criteres, dict):
            raise serializers.ValidationError("Objet {critère: {note, commentaire}} attendu.")
        for code, valeur in criteres.items():
            if code not in calculs.CRITERES:
                raise serializers.ValidationError(f"Critère inconnu : {code}.")
            note = valeur.get('note') if isinstance(valeur, dict) else 'invalide'
            if note is not None and (isinstance(note, bool) or not isinstance(note, int) or not 1 <= note <= 4):
                raise serializers.ValidationError(f"Note de 1 à 4 attendue pour le critère {calculs.CRITERES[code]}.")
        return criteres


class RecommandationSerializer(serializers.ModelSerializer):
    responsable_nom = serializers.CharField(source='responsable.nom', read_only=True, allow_null=True)

    class Meta:
        model = RecommandationEvaluation
        fields = '__all__'

    def validate(self, data):
        reponse = data.get('reponse', getattr(self.instance, 'reponse', None))
        motif = data.get('motif', getattr(self.instance, 'motif', ''))
        if reponse in ('partielle', 'rejetee') and not (motif or '').strip():
            raise serializers.ValidationError({'motif': "Motif obligatoire quand la recommandation n'est pas acceptée."})
        return data


class RetourSerializer(serializers.ModelSerializer):
    projet_code      = serializers.CharField(source='projet.code', read_only=True, allow_null=True)
    beneficiaire_nom = serializers.SerializerMethodField()

    class Meta:
        model = Retour
        fields = '__all__'

    def get_beneficiaire_nom(self, retour):
        b = retour.beneficiaire
        return f"{b.prenom} {b.nom}" if b else None

    def validate(self, data):
        statut = data.get('statut', getattr(self.instance, 'statut', None))
        if statut in ('repondu', 'clos') and not data.get('date_reponse', getattr(self.instance, 'date_reponse', None)):
            data['date_reponse'] = date.today()  # la réponse est datée au moment où on la consigne
        return data
