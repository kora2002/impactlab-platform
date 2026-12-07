from decimal import Decimal

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

# Consultants et intervenants d'IMPACT'LAB 360 (bloc C du cahier des charges, module M16) : vivier, missions et livrables
# validés par le point focal ; le paiement passe par une réquisition liée (calculs.py).


class Reglage(models.Model):
    """Une seule ligne (pk 1). Taux à confirmer par le RAF."""
    taux_retenue = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal('7.50'),
                                       validators=[MinValueValidator(0), MaxValueValidator(100)])  # % retenu à la source


class Intervenant(models.Model):

    class Statut(models.TextChoices):
        CONSULTANT = 'consultant', 'Consultant'
        FORMATEUR  = 'formateur',  'Formateur'
        COACH      = 'coach',      'Coach'
        MENTOR     = 'mentor',     'Mentor bénévole'

    nom              = models.CharField(max_length=200)  # personne ou cabinet
    statut           = models.CharField(max_length=12, choices=Statut.choices, default=Statut.CONSULTANT)
    expertises       = models.TextField(blank=True)
    email            = models.EmailField(blank=True)
    telephone        = models.CharField(max_length=30, blank=True)
    adresse          = models.CharField(max_length=300, blank=True)
    references       = models.TextField(blank=True)
    cv               = models.FileField(upload_to='consultants/cv/', blank=True)
    tarif_presentiel = models.PositiveBigIntegerField(null=True, blank=True)  # FCFA par jour
    tarif_en_ligne   = models.PositiveBigIntegerField(null=True, blank=True)
    cnps_attestation = models.FileField(upload_to='consultants/cnps/', blank=True)
    cnps_validite    = models.DateField(null=True, blank=True)  # attestation valable jusqu'au
    fournisseur      = models.ForeignKey('decaissements.Fournisseur', on_delete=models.SET_NULL, null=True, blank=True,
                                         related_name='intervenants')
    actif            = models.BooleanField(default=True)
    notes            = models.TextField(blank=True)
    created_at       = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['nom']

    def __str__(self):
        return self.nom


class Mission(models.Model):

    class Statut(models.TextChoices):
        PREPARATION = 'preparation', 'En préparation'
        EN_COURS    = 'en_cours',    'En cours'
        TERMINEE    = 'terminee',    'Terminée'
        ANNULEE     = 'annulee',     'Annulée'

    intervenant  = models.ForeignKey(Intervenant, on_delete=models.PROTECT, related_name='missions')
    intitule     = models.CharField(max_length=250)
    projet       = models.ForeignKey('projets.Projet', on_delete=models.PROTECT, null=True, blank=True, related_name='missions_consultants')
    activite     = models.ForeignKey('projets.Activite', on_delete=models.SET_NULL, null=True, blank=True, related_name='missions_consultants')
    point_focal  = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True, related_name='missions_suivies')
    debut        = models.DateField()
    fin          = models.DateField(null=True, blank=True)
    honoraires   = models.PositiveBigIntegerField(default=0)  # FCFA ; zéro pour un mentor bénévole
    tdr          = models.FileField(upload_to='consultants/tdr/', blank=True)
    contrat      = models.FileField(upload_to='consultants/contrats/', blank=True)
    statut       = models.CharField(max_length=12, choices=Statut.choices, default=Statut.PREPARATION)
    note         = models.PositiveSmallIntegerField(null=True, blank=True, validators=[MinValueValidator(1), MaxValueValidator(5)])
    appreciation = models.TextField(blank=True)
    created_at   = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-debut', '-id']

    def __str__(self):
        return self.intitule


class Livrable(models.Model):

    class Statut(models.TextChoices):
        ATTENDU = 'attendu', 'Attendu'
        REMIS   = 'remis',   'Remis'
        VALIDE  = 'valide',  'Validé'
        REJETE  = 'rejete',  'Rejeté'

    mission         = models.ForeignKey(Mission, on_delete=models.CASCADE, related_name='livrables')
    libelle         = models.CharField(max_length=250)
    echeance        = models.DateField()
    montant         = models.PositiveBigIntegerField(default=0)  # part des honoraires
    fichier         = models.FileField(upload_to='consultants/livrables/', blank=True)
    statut          = models.CharField(max_length=10, choices=Statut.choices, default=Statut.ATTENDU)
    date_remise     = models.DateField(null=True, blank=True)
    motif           = models.TextField(blank=True)  # motif du dernier rejet
    valide_par      = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True, related_name='+')
    date_validation = models.DateField(null=True, blank=True)
    taux_retenue    = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)  # copié à la validation
    requisition     = models.ForeignKey('decaissements.Requisition', on_delete=models.SET_NULL, null=True, blank=True,
                                        related_name='livrables_consultants')

    class Meta:
        ordering = ['echeance', 'id']

    def __str__(self):
        return self.libelle
