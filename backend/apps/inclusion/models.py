from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

# Genre et inclusion d'IMPACT'LAB 360 (bloc F du cahier des charges, module M27), premier volet :
# profil d'inclusion des bénéficiaires, cibles par cohorte. Les compositions et alertes se calculent dans calculs.py.

REPONSE_WG = [MinValueValidator(1), MaxValueValidator(4)]  # 1 aucune difficulté … 4 ne peut pas du tout
POURCENT = [MinValueValidator(0), MaxValueValidator(100)]


class CritereVulnerabilite(models.Model):
    """Critère de vulnérabilité paramétrable (M27-03), prérempli par la migration 0002."""
    code    = models.SlugField(max_length=30, unique=True)
    libelle = models.CharField(max_length=150)
    ordre   = models.PositiveSmallIntegerField(default=0)
    actif   = models.BooleanField(default=True)

    class Meta:
        ordering = ['ordre', 'libelle']

    def __str__(self):
        return self.libelle


class ProfilInclusion(models.Model):
    """Données sensibles d'un bénéficiaire : situation de handicap (questions courtes du Washington Group) et vulnérabilité.

    Rien n'est conservé sans consentement : le retirer efface les réponses (serializers.ProfilSerializer).
    """
    beneficiaire = models.OneToOneField('beneficiaires.Beneficiaire', on_delete=models.CASCADE, related_name='profil_inclusion')
    consentement      = models.BooleanField(default=False)
    date_consentement = models.DateField(null=True, blank=True)
    vue           = models.PositiveSmallIntegerField(null=True, blank=True, validators=REPONSE_WG)
    ouie          = models.PositiveSmallIntegerField(null=True, blank=True, validators=REPONSE_WG)
    mobilite      = models.PositiveSmallIntegerField(null=True, blank=True, validators=REPONSE_WG)
    cognition     = models.PositiveSmallIntegerField(null=True, blank=True, validators=REPONSE_WG)  # mémoire et concentration
    soins         = models.PositiveSmallIntegerField(null=True, blank=True, validators=REPONSE_WG)  # soins personnels
    communication = models.PositiveSmallIntegerField(null=True, blank=True, validators=REPONSE_WG)
    criteres      = models.ManyToManyField(CritereVulnerabilite, blank=True, related_name='profils')
    updated_at    = models.DateTimeField(auto_now=True)


class CibleInclusion(models.Model):
    """Parts minimales visées dans une cohorte, en pour cent (M27-04)."""
    cohorte          = models.OneToOneField('programmes.Cohorte', on_delete=models.CASCADE, related_name='cible_inclusion')
    part_femmes      = models.PositiveSmallIntegerField(null=True, blank=True, validators=POURCENT)
    part_handicap    = models.PositiveSmallIntegerField(null=True, blank=True, validators=POURCENT)
    part_vulnerables = models.PositiveSmallIntegerField(null=True, blank=True, validators=POURCENT)
    part_jeunes      = models.PositiveSmallIntegerField(null=True, blank=True, validators=POURCENT)
