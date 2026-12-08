from datetime import date
from decimal import Decimal

from rest_framework import serializers

from apps.projets.models import Projet

from . import regles
from .models import Entite

T = Entite.Type


class EntiteSerializer(serializers.ModelSerializer):
    """Une entité ; à la création, c'est l'installation (M22-02) : `modele` désigne l'entité dont on reprend devise, taux
    et seuils (ce qui est saisi l'emporte)."""
    type_libelle    = serializers.CharField(source='get_type_display', read_only=True)
    parent_nom      = serializers.CharField(source='parent.nom', read_only=True, default=None)
    responsable_nom = serializers.SerializerMethodField()
    modele          = serializers.PrimaryKeyRelatedField(queryset=Entite.objects.all(), write_only=True, required=False,
                                                         allow_null=True)

    class Meta:
        model = Entite
        fields = '__all__'

    def get_responsable_nom(self, entite):
        return regles.nom(entite.responsable) or None

    def validate_devise(self, devise):
        devise = devise.strip().upper()
        if len(devise) != 3 or not devise.isalpha():
            raise serializers.ValidationError("La devise est un code à trois lettres (XOF, GHS, EUR…).")
        return devise

    def validate(self, attrs):
        entite, pk = self.instance, getattr(self.instance, 'pk', None)
        modele = attrs.pop('modele', None)
        if modele:
            for champ in regles.COPIES:
                if champ not in self.initial_data:
                    attrs[champ] = getattr(modele, champ)

        def valeur(champ):
            return attrs[champ] if champ in attrs else getattr(entite, champ, None)

        type_, parent = valeur('type'), valeur('parent')
        if type_ == T.SIEGE:
            if parent:
                raise serializers.ValidationError({'parent': "Le siège n'est rattaché à aucune entité."})
            if Entite.objects.filter(type=T.SIEGE).exclude(pk=pk).exists():
                raise serializers.ValidationError({'type': "Il y a déjà un siège."})
        elif not parent:
            raise serializers.ValidationError({'parent': "Une représentation ou une antenne est rattachée à une entité."})
        elif parent.type == T.ANTENNE:
            raise serializers.ValidationError({'parent': "Une antenne n'a pas d'entité rattachée."})
        elif entite and parent.pk in regles.sous_entites(entite):
            raise serializers.ValidationError({'parent': "Une entité ne se rattache ni à elle-même ni à l'une de ses sous-entités."})
        if entite and type_ == T.ANTENNE and entite.enfants.exists():
            raise serializers.ValidationError({'type': "Une antenne n'a pas d'entité rattachée : déplacez d'abord ses sous-entités."})
        if type_ in (T.REGIONALE, T.PAYS) and not (valeur('acte_reference') and valeur('acte_date')):
            raise serializers.ValidationError({'acte_reference': "L'installation d'une représentation exige l'acte de création : "
                                                                 "référence et date (statuts, art. 23)."})
        devise = valeur('devise') or 'XOF'
        if devise == 'XOF':
            attrs['taux_fcfa'] = Decimal(1)
        elif devise != getattr(entite or modele, 'devise', 'XOF') and 'taux_fcfa' not in self.initial_data:
            # l'ancien taux, ou celui du modèle, vaut pour une autre devise : le garder fausserait les montants en FCFA
            raise serializers.ValidationError({'taux_fcfa': f"La devise passe à {devise} : indiquez la valeur d'un {devise} en FCFA."})

        responsable = attrs.get('responsable')
        if responsable and responsable != getattr(entite, 'responsable', None):
            ailleurs = regles.responsable_ailleurs(responsable, pk)
            if ailleurs:
                raise serializers.ValidationError({'responsable': f"{regles.nom(responsable)} est déjà responsable de {ailleurs.nom}."})
            attrs.setdefault('date_nomination', date.today())
        return attrs


class ProjetEntiteSerializer(serializers.ModelSerializer):
    phase_libelle = serializers.CharField(source='get_phase_display', read_only=True)
    entite_nom    = serializers.CharField(source='entite.nom', read_only=True, default=None)

    class Meta:
        model = Projet
        fields = ['id', 'code', 'intitule', 'phase', 'phase_libelle', 'budget', 'entite', 'entite_nom']
