from django.db import models
from apps.programmes.models import Programme


class Bailleur(models.Model):

    class Type(models.TextChoices):
        INSTITUTION   = 'institution',  'Institution publique'
        FONDATION     = 'fondation',    'Fondation'
        AGENCE        = 'agence',       'Agence de coopération'
        ENTREPRISE    = 'entreprise',   'Entreprise privée'
        AUTRE         = 'autre',        'Autre'

    nom     = models.CharField(max_length=200)
    type    = models.CharField(max_length=20, choices=Type.choices)
    contact = models.CharField(max_length=200, blank=True)
    email   = models.EmailField(blank=True)
    pays    = models.CharField(max_length=100, blank=True)

    def __str__(self):
        return f"{self.nom} ({self.get_type_display()})"


class Financement(models.Model):

    class Statut(models.TextChoices):
        EN_COURS  = 'en_cours',  'En cours'
        TERMINE   = 'termine',   'Terminé'
        SUSPENDU  = 'suspendu',  'Suspendu'

    class Devise(models.TextChoices):
        XOF = 'XOF', 'FCFA'
        EUR = 'EUR', 'Euro'
        USD = 'USD', 'Dollar US'

    programme        = models.ForeignKey(Programme, on_delete=models.CASCADE, related_name='financements')
    # Convention d'un projet (IMPACT'LAB 360, M09) : lien facultatif, les financements d'avant restent valides.
    projet           = models.ForeignKey(
        'projets.Projet', on_delete=models.SET_NULL, null=True, blank=True, related_name='financements')
    # Les montants restent en FCFA ; devise et taux (FCFA pour 1 unité) donnent l'équivalent dans la devise signée.
    devise           = models.CharField(max_length=3, choices=Devise.choices, default=Devise.XOF)
    taux_change      = models.DecimalField(max_digits=12, decimal_places=4, default=1)
    bailleur         = models.ForeignKey(Bailleur, on_delete=models.CASCADE, related_name='financements')
    montant_prevu    = models.DecimalField(max_digits=15, decimal_places=2)
    montant_realise  = models.DecimalField(max_digits=15, decimal_places=2, default=0)
    date_debut       = models.DateField()
    echeance         = models.DateField(null=True, blank=True)
    convention_ref   = models.CharField(max_length=200, blank=True)
    statut           = models.CharField(max_length=20, choices=Statut.choices, default=Statut.EN_COURS)
    notes            = models.TextField(blank=True)

    created_at       = models.DateTimeField(auto_now_add=True)
    updated_at       = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.programme} — {self.bailleur} ({self.montant_prevu} FCFA)"

    @property
    def taux_execution(self):
        if self.montant_prevu == 0:
            return 0
        return round((self.montant_realise / self.montant_prevu) * 100, 2)