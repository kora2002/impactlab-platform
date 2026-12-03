from rest_framework import serializers
from django.contrib.auth.password_validation import validate_password
from .models import Utilisateur

# pour AFFICHER un utilisateur
class UtilisateurSerializer(serializers.ModelSerializer):
    class Meta:
        model  = Utilisateur
        fields = [
            'id', 'username', 'email',
            'first_name', 'last_name',
            'role', 'telephone', 'is_active'
        ]
        # Ces champs sont visibles mais non modifiables
        read_only_fields = ['id']


# pour son PROPRE profil : ni son rôle, ni l'activation de son compte, ni son identifiant
class ProfilSerializer(UtilisateurSerializer):
    class Meta(UtilisateurSerializer.Meta):
        read_only_fields = ['id', 'username', 'role', 'is_active']


# pour la page Équipe (Direction) : modifier un membre, le désactiver, ou lui donner un mot de passe provisoire
class ModifierUtilisateurSerializer(UtilisateurSerializer):
    password = serializers.CharField(write_only=True, required=False, validators=[validate_password])

    class Meta(UtilisateurSerializer.Meta):
        fields = UtilisateurSerializer.Meta.fields + ['password']
        read_only_fields = ['id', 'username']

    def validate(self, attrs):
        # La Direction ne peut pas s'enfermer dehors : ni se désactiver, ni se retirer son propre rôle
        demandeur = self.context['request'].user
        if self.instance != demandeur and (self.instance.role == 'direction' or self.instance.is_superuser) and not demandeur.is_superuser:
            raise serializers.ValidationError("Le compte d'un autre membre de la Direction ne se modifie que par l'administrateur de la plateforme.")
        if self.instance == demandeur and (
                attrs.get('is_active') is False or attrs.get('role', 'direction') != 'direction'):
            raise serializers.ValidationError("Vous ne pouvez pas désactiver votre propre compte ni changer votre propre rôle.")
        return attrs

    def update(self, instance, validated_data):
        password = validated_data.pop('password', None)
        if password:
            instance.set_password(password)
        return super().update(instance, validated_data)


# pour CRÉER un utilisateur
class CreerUtilisateurSerializer(serializers.ModelSerializer):
    password = serializers.CharField(
        write_only=True,       # le mot de passe n'est jamais renvoyé en JSON
        validators=[validate_password]
    )

    class Meta:
        model  = Utilisateur
        fields = [
            'username', 'email', 'password',
            'first_name', 'last_name',
            'role', 'telephone'
        ]

    def create(self, validated_data):
        # On utilise create_user pour hasher le mot de passe automatiquement
        utilisateur = Utilisateur.objects.create_user(**validated_data)
        return utilisateur


class ChangerMotDePasseSerializer(serializers.Serializer):

    ancien_mdp  = serializers.CharField(write_only=True)
    nouveau_mdp = serializers.CharField(
        write_only=True,
        validators=[validate_password]
    )

    def validate_ancien_mdp(self, value):
        # Vérifie que l'ancien mot de passe est correct
        user = self.context['request'].user
        if not user.check_password(value):
            raise serializers.ValidationError("Ancien mot de passe incorrect.")
        return value