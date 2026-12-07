from rest_framework import serializers

from . import calculs
from .models import CibleInclusion, CritereVulnerabilite, ProfilInclusion


class CritereSerializer(serializers.ModelSerializer):
    class Meta:
        model = CritereVulnerabilite
        fields = '__all__'


class ProfilSerializer(serializers.ModelSerializer):
    handicap   = serializers.SerializerMethodField()
    vulnerable = serializers.SerializerMethodField()

    class Meta:
        model = ProfilInclusion
        exclude = ['updated_at', 'beneficiaire']  # la vue fixe la personne et la décrit elle-même

    def get_handicap(self, profil):
        return calculs.handicap(profil)

    def get_vulnerable(self, profil):
        return calculs.vulnerable(profil, list(profil.criteres.all()))

    def validate(self, data):
        consentement = data.get('consentement', getattr(self.instance, 'consentement', False))
        donnees = [data.get(d) for d in calculs.DOMAINES] + list(data.get('criteres') or [])
        if not consentement and any(v not in (None, '') for v in donnees):
            raise serializers.ValidationError({'consentement': "Aucune réponse n'est enregistrée sans le consentement de la personne."})
        if not consentement:
            # retrait (ou absence) du consentement : on n'en garde rien
            data.update(dict.fromkeys(calculs.DOMAINES), criteres=[], date_consentement=None)
        return data


class CibleSerializer(serializers.ModelSerializer):
    class Meta:
        model = CibleInclusion
        fields = '__all__'
        read_only_fields = ['cohorte']
