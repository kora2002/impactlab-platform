from decimal import Decimal

from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models

# Représentations régionales et pays d'IMPACT'LAB 360 (bloc E du cahier des charges, module M22) : arborescence des entités,
# installation d'une représentation (statuts, art. 23), équipe, devise locale ; cloisonnement et comparatif dans regles.py.


class Entite(models.Model):

    class Type(models.TextChoices):
        SIEGE     = 'siege',     'Siège'
        REGIONALE = 'regionale', 'Représentation régionale'
        PAYS      = 'pays',      'Représentation pays'
        ANTENNE   = 'antenne',   'Antenne'

    nom              = models.CharField(max_length=150, unique=True)
    type             = models.CharField(max_length=10, choices=Type.choices)
    parent           = models.ForeignKey('self', on_delete=models.PROTECT, null=True, blank=True, related_name='enfants')
    ville            = models.CharField(max_length=100, blank=True)
    pays             = models.CharField(max_length=100, default="Côte d'Ivoire")
    responsable      = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
                                         related_name='entites_dirigees')
    date_nomination  = models.DateField(null=True, blank=True)
    # Devise locale (code ISO à trois lettres) et sa valeur en FCFA : la consolidation au siège se fait en FCFA (M22-03)
    devise           = models.CharField(max_length=3, default='XOF')
    taux_fcfa        = models.DecimalField(max_digits=14, decimal_places=4, default=Decimal(1),
                                           validators=[MinValueValidator(Decimal('0.0001'))])
    # Seuils, caisse et comptes en champs simples ; montants en devise locale, 0 = non fixé
    seuil_caisse     = models.PositiveBigIntegerField(default=0)  # plafond de l'encaisse
    seuil_validation = models.PositiveBigIntegerField(default=0)  # au-delà, la dépense remonte au siège
    caisse           = models.CharField(max_length=150, blank=True)
    comptes          = models.TextField(blank=True)  # comptes bancaires et mobile money, un par ligne
    # Acte de création (statuts, art. 23), exigé pour une représentation
    acte_reference   = models.CharField(max_length=100, blank=True)
    acte_date        = models.DateField(null=True, blank=True)
    acte_fichier     = models.FileField(upload_to='entites/actes/', blank=True)
    created_at       = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['nom']

    def __str__(self):
        return self.nom


class Affectation(models.Model):
    """Équipe d'une entité : un compte n'appartient qu'à une entité. Sans affectation, le compte relève du siège."""
    compte = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='affectation')
    entite = models.ForeignKey(Entite, on_delete=models.PROTECT, related_name='affectations')  # sans équipe, ses membres verraient tout
    date   = models.DateField(auto_now_add=True)

    class Meta:
        ordering = ['compte__last_name', 'compte__first_name', 'compte__username']
