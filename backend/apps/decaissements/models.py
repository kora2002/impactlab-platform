from datetime import date

from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models


class LigneBudgetaire(models.Model):
    """Ligne du budget d'un projet, au format du bailleur (M09-04) : toute dépense s'impute sur l'une d'elles (M17-02)."""
    projet        = models.ForeignKey('projets.Projet', on_delete=models.CASCADE, related_name='lignes_budgetaires')
    convention    = models.ForeignKey('financements.Financement', on_delete=models.SET_NULL, null=True, blank=True,
                                      related_name='lignes_budgetaires')
    code          = models.CharField(max_length=30)
    libelle       = models.CharField(max_length=200)
    montant_prevu = models.PositiveBigIntegerField()  # FCFA entiers

    class Meta:
        ordering = ['projet', 'code']
        constraints = [models.UniqueConstraint(fields=['projet', 'code'], name='ligne_budgetaire_code_unique')]

    def __str__(self):
        return f"{self.code} {self.libelle}"


class Requisition(models.Model):
    """Demande de décaissement (formulaire de réquisition)."""

    class Statut(models.TextChoices):
        BROUILLON = 'brouillon', 'Brouillon'
        SOUMISE   = 'soumise',   'À vérifier'
        VERIFIEE  = 'verifiee',  'À approuver'
        APPROUVEE = 'approuvee', 'Approuvée'
        REJETEE   = 'rejetee',   'Rejetée'

    reference     = models.CharField(max_length=20, unique=True, blank=True)  # REQ-AAAA-NNN, posée par save()
    projet        = models.ForeignKey('projets.Projet', on_delete=models.PROTECT, related_name='requisitions')
    activite      = models.ForeignKey('projets.Activite', on_delete=models.SET_NULL, null=True, blank=True,
                                      related_name='requisitions')
    demandeur     = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='requisitions')
    objet         = models.CharField(max_length=200)
    justification = models.TextField(blank=True)
    statut        = models.CharField(max_length=20, choices=Statut.choices, default=Statut.BROUILLON)
    created_at    = models.DateTimeField(auto_now_add=True)
    updated_at    = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at', '-id']

    def __str__(self):
        return f"{self.reference} {self.objet}"

    def save(self, *args, **kwargs):
        if not self.reference:
            # shortcut: deux créations simultanées peuvent viser le même numéro (l'unicité refuse la seconde), à verrouiller si l'usage le demande
            prefixe = f"REQ-{date.today().year}-"
            derniere = Requisition.objects.filter(reference__startswith=prefixe).order_by('-reference').first()
            numero = int(derniere.reference.rsplit('-', 1)[1]) + 1 if derniere else 1
            self.reference = f"{prefixe}{numero:03d}"
        super().save(*args, **kwargs)


class LigneBesoin(models.Model):
    """Un besoin chiffré : quantité × prix unitaire, répété chaque mois sur nb_mois à partir de premier_mois."""
    requisition   = models.ForeignKey(Requisition, on_delete=models.CASCADE, related_name='besoins')
    designation   = models.CharField(max_length=200)
    quantite      = models.PositiveIntegerField(default=1, validators=[MinValueValidator(1)])
    prix_unitaire = models.PositiveBigIntegerField()  # FCFA entiers
    premier_mois  = models.DateField()  # ramené au 1er du mois par les règles
    nb_mois       = models.PositiveSmallIntegerField(default=1, validators=[MinValueValidator(1)])

    class Meta:
        ordering = ['id']

    @property
    def montant(self):
        return self.quantite * self.prix_unitaire * self.nb_mois


class Imputation(models.Model):
    """Part d'une réquisition sur une ligne budgétaire, posée par l'équipe finance."""
    requisition = models.ForeignKey(Requisition, on_delete=models.CASCADE, related_name='imputations')
    ligne       = models.ForeignKey(LigneBudgetaire, on_delete=models.PROTECT, related_name='imputations')
    montant     = models.PositiveBigIntegerField()

    class Meta:
        constraints = [models.UniqueConstraint(fields=['requisition', 'ligne'], name='imputation_unique')]


class Decision(models.Model):
    """Piste d'audit du circuit (M20-05) : chaque passage d'étape, avec son auteur et son motif."""

    class Etape(models.TextChoices):
        SOUMISSION   = 'soumission',   'Soumission'
        VERIFICATION = 'verification', 'Vérification finance'
        APPROBATION  = 'approbation',  'Approbation'

    class Sens(models.TextChoices):
        VALIDEE  = 'validee',  'Validée'
        RENVOYEE = 'renvoyee', 'Renvoyée pour correction'
        REJETEE  = 'rejetee',  'Rejetée'

    requisition = models.ForeignKey(Requisition, on_delete=models.CASCADE, related_name='decisions')
    etape       = models.CharField(max_length=20, choices=Etape.choices)
    sens        = models.CharField(max_length=20, choices=Sens.choices)
    auteur      = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='decisions_decaissement')
    commentaire = models.TextField(blank=True)
    derogation  = models.BooleanField(default=False)  # imputation au-delà du disponible, motivée par le commentaire
    date        = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['date', 'id']
