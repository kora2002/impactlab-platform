from rest_framework import serializers

from .models import Notification


class NotificationSerializer(serializers.ModelSerializer):

    class Meta:
        model = Notification
        fields = ['id', 'categorie', 'titre', 'message', 'lien', 'lu', 'created_at']
        read_only_fields = fields
