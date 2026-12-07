from django.conf import settings
from django.db import models

# Bénévoles d'IMPACT'LAB 360 (bloc C du cahier des charges, module M14), selon le manuel (IV.2) : engagement, affectations,
# heures valorisées, indemnités non salariales et alerte de requalification (calculs.py).


class Reglage(models.Model):
    """Une seule ligne (pk 1). Valeurs par défaut à remplacer par celles du manuel."""
    taux_horaire  = models.PositiveIntegerField(default=2_000)          # FCFA par heure de bénévolat
    seuil_mensuel = models.PositiveBigIntegerField(default=75_000)      # FCFA d'indemnités sur un mois
    seuil_mois    = models.PositiveSmallIntegerField(default=3)         # mois consécutifs avec indemnité


class Benevole(models.Model):

    class Statut(models.TextChoices):
        ACTIF   = 'actif',   'Actif'
        INACTIF = 'inactif', 'Inactif'

    nom             = models.CharField(max_length=150)
    prenom          = models.CharField(max_length=150, blank=True)
    email           = models.EmailField(blank=True)
    telephone       = models.CharField(max_length=30, blank=True)
    adresse         = models.CharField(max_length=300, blank=True)
    competences     = models.TextField(blank=True)
    disponibilites  = models.TextField(blank=True)
    statut          = models.CharField(max_length=10, choices=Statut.choices, default=Statut.ACTIF)
    date_engagement = models.DateField(null=True, blank=True)  # engagement bénévole signé le
    date_charte     = models.DateField(null=True, blank=True)  # charte éthique signée le
    notes           = models.TextField(blank=True)
    created_at      = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['nom', 'prenom']

    def __str__(self):
        return f"{self.prenom} {self.nom}".strip()


class Affectation(models.Model):
    benevole = models.ForeignKey(Benevole, on_delete=models.CASCADE, related_name='affectations')
    projet   = models.ForeignKey('projets.Projet', on_delete=models.PROTECT, related_name='affectations_benevoles')
    activite = models.ForeignKey('projets.Activite', on_delete=models.SET_NULL, null=True, blank=True, related_name='affectations_benevoles')
    role     = models.CharField(max_length=200, blank=True)
    debut    = models.DateField()
    fin      = models.DateField(null=True, blank=True)

    class Meta:
        ordering = ['-debut', '-id']


class Pointage(models.Model):
    benevole    = models.ForeignKey(Benevole, on_delete=models.PROTECT, related_name='pointages')
    affectation = models.ForeignKey(Affectation, on_delete=models.SET_NULL, null=True, blank=True, related_name='pointages')
    date        = models.DateField()
    heures      = models.DecimalField(max_digits=4, decimal_places=2)
    description = models.CharField(max_length=300, blank=True)
    taux        = models.PositiveIntegerField()  # taux horaire du réglage au jour de la saisie : la valorisation passée ne bouge pas

    class Meta:
        ordering = ['-date', '-id']


class Indemnite(models.Model):

    class Nature(models.TextChoices):
        TRANSPORT    = 'transport',    'Transport'
        RESTAURATION = 'restauration', 'Restauration'
        LOGEMENT     = 'logement',     'Logement'
        AUTRE        = 'autre',        'Autre'

    class Base(models.TextChoices):
        JUSTIFICATIF = 'justificatif', 'Sur justificatif'
        BAREME       = 'bareme',       'Barème interne'

    benevole     = models.ForeignKey(Benevole, on_delete=models.PROTECT, related_name='indemnites')
    date         = models.DateField()
    nature       = models.CharField(max_length=12, choices=Nature.choices)
    montant      = models.PositiveBigIntegerField()
    base         = models.CharField(max_length=12, choices=Base.choices, default=Base.JUSTIFICATIF)
    justificatif = models.FileField(upload_to='benevoles/', blank=True)
    reference    = models.CharField(max_length=100, blank=True)
    auteur       = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='+')

    class Meta:
        ordering = ['-date', '-id']
