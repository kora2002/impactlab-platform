from rest_framework import serializers

from .models import CibleCohorte


class CibleCohorteSerializer(serializers.ModelSerializer):
    class Meta:
        model = CibleCohorte
        fields = '__all__'
