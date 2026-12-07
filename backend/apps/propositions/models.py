from decimal import Decimal

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

from apps.decaissements.models import numero_suivant

# Formulation des propositions d'IMPACT'LAB 360 (bloc G du cahier des charges, module M29) : modèles par bailleur, sections,
# bibliothèque, budget, conformité, circuit de validation et conversion en projet (calculs.py).

POURCENT = [MinValueValidator(0), MaxValueValidator(100)]


class Unite(models.TextChoices):
    MOTS       = 'mots',       'mots'
    CARACTERES = 'caracteres', 'caractères'


class Modele(models.Model):

    class Langue(models.TextChoices):
        FR = 'fr', 'Français'
        EN = 'en', 'Anglais'

    nom             = models.CharField(max_length=200)
    bailleur        = models.ForeignKey('financements.Bailleur', on_delete=models.SET_NULL, null=True, blank=True, related_name='modeles_proposition')
    langue          = models.CharField(max_length=2, choices=Langue.choices, default=Langue.FR)
    plafond_indirects = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True, validators=POURCENT)  # % maximum de frais indirects
    criteres        = models.TextField(blank=True)  # un critère de conformité par ligne
    notes_budget    = models.TextField(blank=True)

    class Meta:
        ordering = ['nom']

    def __str__(self):
        return self.nom


class SectionModele(models.Model):
    modele   = models.ForeignKey(Modele, on_delete=models.CASCADE, related_name='sections')
    ordre    = models.PositiveSmallIntegerField(default=1)
    titre    = models.CharField(max_length=200)
    consigne = models.TextField(blank=True)
    limite   = models.PositiveIntegerField(null=True, blank=True)
    unite    = models.CharField(max_length=10, choices=Unite.choices, default=Unite.MOTS)

    class Meta:
        ordering = ['modele', 'ordre', 'id']


class Contenu(models.Model):

    class Categorie(models.TextChoices):
        PRESENTATION = 'presentation', 'Présentation institutionnelle'
        CHIFFRES     = 'chiffres',     'Chiffres clés'
        REFERENCES   = 'references',   'Références de projets'
        CV           = 'cv',           'CV'
        METHODOLOGIE = 'methodologie', 'Méthodologies'
        POLITIQUES   = 'politiques',   'Politiques et pièces institutionnelles'
        AUTRE        = 'autre',        'Autre'

    titre      = models.CharField(max_length=200)
    categorie  = models.CharField(max_length=15, choices=Categorie.choices, default=Categorie.AUTRE)
    texte      = models.TextField()
    auteur     = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='+')
    mis_a_jour = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['categorie', 'titre']


class Proposition(models.Model):

    class Type(models.TextChoices):
        NOTE     = 'note',     'Note conceptuelle'
        COMPLETE = 'complete', 'Proposition complète'

    class Statut(models.TextChoices):
        REDACTION  = 'redaction',  'En rédaction'
        PROGRAMMES = 'programmes', 'Chez le Responsable Programmes'
        RAF        = 'raf',        'Chez le RAF'
        DE         = 'de',         'Chez la DE'
        VALIDEE    = 'validee',    'Validée, à soumettre'
        SOUMISE    = 'soumise',    'Soumise au bailleur'
        RETENUE    = 'retenue',    'Retenue'
        REJETEE    = 'rejetee',    'Rejetée'
        ABANDONNEE = 'abandonnee', 'Abandonnée'

    class Devise(models.TextChoices):
        XOF = 'XOF', 'FCFA'
        EUR = 'EUR', 'Euro'
        USD = 'USD', 'Dollar US'

    reference       = models.CharField(max_length=20, unique=True, blank=True)  # PROP-AAAA-NNN, posée par save()
    intitule        = models.CharField(max_length=250)
    type            = models.CharField(max_length=10, choices=Type.choices, default=Type.COMPLETE)
    bailleur        = models.ForeignKey('financements.Bailleur', on_delete=models.PROTECT, related_name='propositions')
    programme       = models.ForeignKey('programmes.Programme', on_delete=models.PROTECT, related_name='propositions')
    modele          = models.ForeignKey(Modele, on_delete=models.SET_NULL, null=True, blank=True, related_name='propositions')
    appel           = models.CharField(max_length=200, blank=True)  # référence de l'appel du bailleur
    date_limite     = models.DateField(null=True, blank=True)
    debut_prevu     = models.DateField(null=True, blank=True)
    fin_prevue      = models.DateField(null=True, blank=True)
    devise          = models.CharField(max_length=3, choices=Devise.choices, default=Devise.XOF)
    taux_change     = models.DecimalField(max_digits=12, decimal_places=4, default=Decimal('1'))  # FCFA pour une unité
    taux_indirects  = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal('0'), validators=POURCENT)
    plafond         = models.PositiveBigIntegerField(null=True, blank=True)  # montant maximum de l'appel, FCFA
    redacteur       = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='propositions_redigees')
    statut          = models.CharField(max_length=12, choices=Statut.choices, default=Statut.REDACTION)
    date_soumission = models.DateField(null=True, blank=True)
    motifs_rejet    = models.TextField(blank=True)
    lecons          = models.TextField(blank=True)
    projet          = models.OneToOneField('projets.Projet', on_delete=models.SET_NULL, null=True, blank=True, related_name='proposition')
    created_at      = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at', '-id']

    def __str__(self):
        return f"{self.reference} {self.intitule}"

    def save(self, *args, **kwargs):
        if not self.reference:
            self.reference = numero_suivant(Proposition, 'reference', 'PROP')
        super().save(*args, **kwargs)


class Section(models.Model):
    proposition     = models.ForeignKey(Proposition, on_delete=models.CASCADE, related_name='sections')
    ordre           = models.PositiveSmallIntegerField(default=1)
    titre           = models.CharField(max_length=200)
    consigne        = models.TextField(blank=True)
    limite          = models.PositiveIntegerField(null=True, blank=True)
    unite           = models.CharField(max_length=10, choices=Unite.choices, default=Unite.MOTS)
    texte           = models.TextField(blank=True)
    contributeur    = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='sections_proposition')
    echeance        = models.DateField(null=True, blank=True)
    validee_par     = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True, related_name='+')
    date_validation = models.DateField(null=True, blank=True)

    class Meta:
        ordering = ['proposition', 'ordre', 'id']


class LigneBudget(models.Model):

    class Categorie(models.TextChoices):
        PERSONNEL      = 'personnel',      'Personnel'
        HONORAIRES     = 'honoraires',     'Honoraires et consultants'
        ACTIVITES      = 'activites',      'Activités'
        EQUIPEMENTS    = 'equipements',    'Équipements'
        DEPLACEMENTS   = 'deplacements',   'Déplacements'
        FONCTIONNEMENT = 'fonctionnement', 'Fonctionnement'
        AUTRE          = 'autre',          'Autre'

    proposition   = models.ForeignKey(Proposition, on_delete=models.CASCADE, related_name='lignes')
    categorie     = models.CharField(max_length=15, choices=Categorie.choices, default=Categorie.ACTIVITES)
    libelle       = models.CharField(max_length=200)
    activite      = models.CharField(max_length=200, blank=True)
    unite         = models.CharField(max_length=50, blank=True)
    quantite      = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal('1'))
    cout_unitaire = models.PositiveBigIntegerField(default=0)  # FCFA
    cofinance     = models.PositiveBigIntegerField(default=0)  # part apportée hors bailleur, FCFA

    class Meta:
        ordering = ['proposition', 'categorie', 'id']


class Critere(models.Model):
    proposition = models.ForeignKey(Proposition, on_delete=models.CASCADE, related_name='criteres')
    libelle     = models.CharField(max_length=300)
    coche       = models.BooleanField(default=False)
    coche_par   = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True, related_name='+')
    date_coche  = models.DateField(null=True, blank=True)

    class Meta:
        ordering = ['proposition', 'id']


class Avis(models.Model):

    class Decision(models.TextChoices):
        TRANSMISE  = 'transmise',  'Transmise'
        APPROUVEE  = 'approuvee',  'Approuvée'
        RENVOYEE   = 'renvoyee',   'Renvoyée en rédaction'
        VALIDEE    = 'validee',    'Validée par la DE'
        SOUMISE    = 'soumise',    'Soumise au bailleur'
        RETENUE    = 'retenue',    'Retenue'
        REJETEE    = 'rejetee',    'Rejetée'
        ABANDONNEE = 'abandonnee', 'Abandonnée'

    proposition = models.ForeignKey(Proposition, on_delete=models.CASCADE, related_name='avis')
    etape       = models.CharField(max_length=12, choices=Proposition.Statut.choices)  # statut au moment de l'avis
    decision    = models.CharField(max_length=12, choices=Decision.choices)
    commentaire = models.TextField(blank=True)
    auteur      = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='+')
    date        = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['date', 'id']
