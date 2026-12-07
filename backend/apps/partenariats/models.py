from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

from apps.decaissements.models import numero_suivant

# Partenariats et conventions d'IMPACT'LAB 360 (bloc G du cahier des charges, module M31) : registre des partenaires,
# cycle de vie, diligence, capacités, conventions et leur circuit, obligations, avenants, sous-subventions, évaluation (calculs.py).

UN_A_CINQ = [MinValueValidator(1), MaxValueValidator(5)]
COMPTE = dict(to=settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True)


class Reglage(models.Model):
    """Une seule ligne (pk 1). Seuil à confirmer par la DE et le PCA."""
    seuil_pca = models.PositiveBigIntegerField(default=25_000_000)  # FCFA ; au-delà, une deuxième personne de la Direction signe


class TypeConvention(models.TextChoices):
    PROTOCOLE       = 'protocole',       "Protocole d'accord"
    PARTENARIAT     = 'partenariat',     'Convention de partenariat'
    CONSORTIUM      = 'consortium',      'Accord de consortium'
    SOUS_SUBVENTION = 'sous_subvention', 'Convention de sous-subvention'


class ModeleConvention(models.Model):
    libelle = models.CharField(max_length=200)
    type    = models.CharField(max_length=15, choices=TypeConvention.choices, default=TypeConvention.PARTENARIAT)
    clauses = models.TextField(blank=True)

    class Meta:
        ordering = ['libelle']


class Partenaire(models.Model):

    class Categorie(models.TextChoices):
        FINANCIER      = 'financier',      'Financier'
        TECHNIQUE      = 'technique',      'Technique'
        INSTITUTIONNEL = 'institutionnel', 'Institutionnel'
        PUBLIC         = 'public',         'Public'
        ACADEMIQUE     = 'academique',     'Académique'
        PRIVE          = 'prive',          'Privé'
        ASSOCIATIF     = 'associatif',     'Associatif'
        MEDIA          = 'media',          'Média'

    class Etape(models.TextChoices):
        IDENTIFICATION = 'identification', 'Identification'
        DILIGENCE      = 'diligence',      'Diligence raisonnable'
        CAPACITES      = 'capacites',      'Évaluation des capacités'
        FORMALISATION  = 'formalisation',  'Formalisation'
        MISE_EN_OEUVRE = 'mise_en_oeuvre', 'Mise en œuvre'
        EVALUATION     = 'evaluation',     'Évaluation et renouvellement'
        CLOTURE        = 'cloture',        'Clôturé'

    nom                 = models.CharField(max_length=200)
    sigle               = models.CharField(max_length=50, blank=True)
    categorie           = models.CharField(max_length=15, choices=Categorie.choices)
    pays                = models.CharField(max_length=100, blank=True)
    adresse             = models.CharField(max_length=250, blank=True)
    site                = models.URLField(blank=True)
    email               = models.EmailField(blank=True)
    telephone           = models.CharField(max_length=50, blank=True)
    entites             = models.CharField(max_length=250, blank=True)  # entités d'Impact'Lab concernées, en texte en attendant M22
    interet_strategique = models.TextField(blank=True)
    influence           = models.PositiveSmallIntegerField(null=True, blank=True, validators=UN_A_CINQ)
    interet             = models.PositiveSmallIntegerField(null=True, blank=True, validators=UN_A_CINQ)
    bailleur            = models.OneToOneField('financements.Bailleur', on_delete=models.SET_NULL, null=True, blank=True,
                                               related_name='partenaire')
    responsable         = models.ForeignKey(**COMPTE, related_name='partenaires_suivis')
    etape               = models.CharField(max_length=15, choices=Etape.choices, default=Etape.IDENTIFICATION)
    motif_cloture       = models.TextField(blank=True)
    created_at          = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['nom']

    def __str__(self):
        return self.nom


class Contact(models.Model):
    partenaire = models.ForeignKey(Partenaire, on_delete=models.CASCADE, related_name='contacts')
    nom        = models.CharField(max_length=200)
    fonction   = models.CharField(max_length=200, blank=True)
    email      = models.EmailField(blank=True)
    telephone  = models.CharField(max_length=50, blank=True)
    principal  = models.BooleanField(default=False)

    class Meta:
        ordering = ['-principal', 'nom']


class Interaction(models.Model):

    class Type(models.TextChoices):
        ECHANGE    = 'echange',    'Échange'
        REUNION    = 'reunion',    'Réunion'
        ENGAGEMENT = 'engagement', 'Engagement'
        AUTRE      = 'autre',      'Autre'

    partenaire   = models.ForeignKey(Partenaire, on_delete=models.CASCADE, related_name='interactions')
    type         = models.CharField(max_length=10, choices=Type.choices, default=Type.ECHANGE)
    date         = models.DateField()
    objet        = models.CharField(max_length=250)
    compte_rendu = models.TextField(blank=True)
    suite        = models.CharField(max_length=250, blank=True)  # suite à donner ou engagement pris
    echeance     = models.DateField(null=True, blank=True)
    faite        = models.BooleanField(default=False)
    auteur       = models.ForeignKey(**COMPTE, related_name='+')

    class Meta:
        ordering = ['-date', '-id']


class Verification(models.Model):
    """Diligence raisonnable (étape 2 du cycle de vie)."""

    class Resultat(models.TextChoices):
        CONFORME     = 'conforme',     'Conforme'
        RESERVE      = 'reserve',      'Réserve'
        NON_CONFORME = 'non_conforme', 'Non conforme'

    partenaire  = models.ForeignKey(Partenaire, on_delete=models.CASCADE, related_name='verifications')
    libelle     = models.CharField(max_length=200)
    resultat    = models.CharField(max_length=15, choices=Resultat.choices, blank=True)  # vide : en attente
    commentaire = models.TextField(blank=True)
    fichier     = models.FileField(upload_to='partenariats/diligence/', blank=True)
    date        = models.DateField(null=True, blank=True)
    auteur      = models.ForeignKey(**COMPTE, related_name='+')

    class Meta:
        ordering = ['id']


class Capacite(models.Model):
    """Grille d'évaluation organisationnelle (étape 3 du cycle de vie)."""
    partenaire  = models.ForeignKey(Partenaire, on_delete=models.CASCADE, related_name='capacites')
    domaine     = models.CharField(max_length=100)
    note        = models.PositiveSmallIntegerField(null=True, blank=True, validators=[MinValueValidator(1), MaxValueValidator(4)])
    commentaire = models.TextField(blank=True)

    class Meta:
        ordering = ['id']


class Convention(models.Model):

    class Statut(models.TextChoices):
        BROUILLON = 'brouillon', 'Brouillon'
        RAF       = 'raf',       'Chez le RAF'
        DE        = 'de',        'Chez la DE'
        PCA       = 'pca',       'Deuxième signature (PCA)'
        SIGNEE    = 'signee',    'Signée'
        RESILIEE  = 'resiliee',  'Résiliée'

    reference          = models.CharField(max_length=20, unique=True, blank=True)  # CONV-AAAA-NNN, posée par save()
    partenaire         = models.ForeignKey(Partenaire, on_delete=models.PROTECT, related_name='conventions')
    type               = models.CharField(max_length=15, choices=TypeConvention.choices, default=TypeConvention.PARTENARIAT)
    objet              = models.CharField(max_length=250)
    projet             = models.ForeignKey('projets.Projet', on_delete=models.SET_NULL, null=True, blank=True, related_name='conventions_partenaires')
    opportunite        = models.ForeignKey('opportunites.Opportunite', on_delete=models.SET_NULL, null=True, blank=True, related_name='accords')
    montant            = models.PositiveBigIntegerField(default=0)  # FCFA
    date_debut         = models.DateField(null=True, blank=True)
    date_fin           = models.DateField(null=True, blank=True)
    clauses            = models.TextField(blank=True)
    fichier            = models.FileField(upload_to='partenariats/conventions/', blank=True)  # scan signé
    statut             = models.CharField(max_length=10, choices=Statut.choices, default=Statut.BROUILLON)
    date_signature     = models.DateField(null=True, blank=True)
    motif_resiliation  = models.TextField(blank=True)
    created_at         = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-id']

    def save(self, *args, **kwargs):
        if not self.reference:
            self.reference = numero_suivant(Convention, 'reference', 'CONV')
        super().save(*args, **kwargs)


class Visa(models.Model):

    class Decision(models.TextChoices):
        SOUMISE  = 'soumise',  'Soumise'
        VISEE    = 'visee',    'Visée'
        SIGNEE   = 'signee',   'Signée'
        RENVOYEE = 'renvoyee', 'Renvoyée'
        RESILIEE = 'resiliee', 'Résiliée'

    convention  = models.ForeignKey(Convention, on_delete=models.CASCADE, related_name='visas')
    etape       = models.CharField(max_length=10, choices=Convention.Statut.choices)  # statut au moment du visa
    decision    = models.CharField(max_length=10, choices=Decision.choices)
    auteur      = models.ForeignKey(**COMPTE, related_name='+')
    date        = models.DateTimeField(auto_now_add=True)
    commentaire = models.TextField(blank=True)

    class Meta:
        ordering = ['date', 'id']


class Obligation(models.Model):

    class Type(models.TextChoices):
        RAPPORT_NARRATIF  = 'rapport_narratif',  'Rapport narratif'
        RAPPORT_FINANCIER = 'rapport_financier', 'Rapport financier'
        AUDIT             = 'audit',             'Audit'
        VISIBILITE        = 'visibilite',        'Visibilité'
        AUTRE             = 'autre',             'Autre'

    convention      = models.ForeignKey(Convention, on_delete=models.CASCADE, related_name='obligations')
    type            = models.CharField(max_length=20, choices=Type.choices, default=Type.RAPPORT_NARRATIF)
    libelle         = models.CharField(max_length=250)
    echeance        = models.DateField()
    faite           = models.BooleanField(default=False)
    date_faite      = models.DateField(null=True, blank=True)
    fichier         = models.FileField(upload_to='partenariats/obligations/', blank=True)  # rapport remis ou preuve de visibilité
    pieces_verifiees = models.BooleanField(default=False)  # pièces de dépenses vérifiées (rapport financier)
    verifie_par     = models.ForeignKey(**COMPTE, related_name='+')
    notes           = models.TextField(blank=True)

    class Meta:
        ordering = ['echeance', 'id']


class Avenant(models.Model):
    convention = models.ForeignKey(Convention, on_delete=models.CASCADE, related_name='avenants')
    numero     = models.PositiveSmallIntegerField(default=1)
    objet      = models.CharField(max_length=250)
    date       = models.DateField()
    date_fin   = models.DateField(null=True, blank=True)
    montant    = models.PositiveBigIntegerField(null=True, blank=True)
    fichier    = models.FileField(upload_to='partenariats/avenants/', blank=True)

    class Meta:
        ordering = ['numero']


class Tranche(models.Model):

    class Statut(models.TextChoices):
        PREVUE = 'prevue', 'Prévue'
        VERSEE = 'versee', 'Versée'

    convention     = models.ForeignKey(Convention, on_delete=models.CASCADE, related_name='tranches')
    numero         = models.PositiveSmallIntegerField(default=1)
    montant        = models.PositiveBigIntegerField()
    date_prevue    = models.DateField()
    condition      = models.ForeignKey(Obligation, on_delete=models.SET_NULL, null=True, blank=True, related_name='tranches')
    statut         = models.CharField(max_length=10, choices=Statut.choices, default=Statut.PREVUE)
    date_versement = models.DateField(null=True, blank=True)
    verse_par      = models.ForeignKey(**COMPTE, related_name='+')

    class Meta:
        ordering = ['numero']


class Evaluation(models.Model):

    class Decision(models.TextChoices):
        RENOUVELER = 'renouveler', 'Renouveler'
        CLORE      = 'clore',      'Clore'

    partenaire      = models.ForeignKey(Partenaire, on_delete=models.CASCADE, related_name='evaluations')
    annee           = models.PositiveSmallIntegerField()
    date            = models.DateField()
    valeur_ajoutee  = models.PositiveSmallIntegerField(validators=UN_A_CINQ)
    relation        = models.PositiveSmallIntegerField(validators=UN_A_CINQ)
    avis_partenaire = models.PositiveSmallIntegerField(validators=UN_A_CINQ)  # avis du partenaire sur Impact'Lab (enquête croisée)
    commentaire     = models.TextField(blank=True)
    decision        = models.CharField(max_length=10, choices=Decision.choices, default=Decision.RENOUVELER)
    auteur          = models.ForeignKey(**COMPTE, related_name='+')

    class Meta:
        ordering = ['date', 'id']
