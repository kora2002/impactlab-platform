from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

from apps.decaissements.models import numero_suivant

# Veille et suivi des appels d'offres et appels à projets d'IMPACT'LAB 360 (bloc G du cahier des charges, module M30) :
# opportunités, grille Go / No-Go, rétroplanning, consortium, suivi post-soumission, pièces administratives, pipeline (calculs.py).

POURCENT = [MinValueValidator(0), MaxValueValidator(100)]


class Reglage(models.Model):
    """Une seule ligne (pk 1). Seuil à confirmer par la DE."""
    seuil_go = models.PositiveSmallIntegerField(default=60, validators=POURCENT)  # score conseillé pour un Go, en %


class CritereGrille(models.Model):
    libelle = models.CharField(max_length=200)
    poids   = models.PositiveSmallIntegerField(default=1, validators=[MinValueValidator(1)])
    ordre   = models.PositiveSmallIntegerField(default=1)
    actif   = models.BooleanField(default=True)

    class Meta:
        ordering = ['ordre', 'id']


class Source(models.Model):

    class Type(models.TextChoices):
        BAILLEUR   = 'bailleur',   'Bailleur'
        PORTAIL    = 'portail',    'Portail'
        AMBASSADE  = 'ambassade',  'Ambassade'
        FONDATION  = 'fondation',  'Fondation'
        AUTRE      = 'autre',      'Autre'

    nom      = models.CharField(max_length=200)
    type     = models.CharField(max_length=10, choices=Type.choices, default=Type.PORTAIL)
    lien     = models.URLField(blank=True)
    bailleur = models.ForeignKey('financements.Bailleur', on_delete=models.SET_NULL, null=True, blank=True, related_name='sources_veille')

    class Meta:
        ordering = ['nom']


class Opportunite(models.Model):

    class Type(models.TextChoices):
        APPEL_PROJETS      = 'appel_projets',      'Appel à projets'
        APPEL_PROPOSITIONS = 'appel_propositions', 'Appel à propositions'
        APPEL_OFFRES       = 'appel_offres',       "Appel d'offres de services"
        MANIFESTATION      = 'manifestation',      "Manifestation d'intérêt"

    class Role(models.TextChoices):
        SEUL         = 'seul',         'Seul'
        CHEF_DE_FILE = 'chef_de_file', 'Chef de file'
        MEMBRE       = 'membre',       'Membre'

    class Statut(models.TextChoices):
        VEILLE     = 'veille',     'En veille'
        DE         = 'de',         'Chez la DE'
        GO         = 'go',         'Go'
        NO_GO      = 'no_go',      'No-Go'
        SOUMISE    = 'soumise',    'Soumise'
        RETENUE    = 'retenue',    'Retenue'
        REJETEE    = 'rejetee',    'Rejetée'
        ABANDONNEE = 'abandonnee', 'Abandonnée'

    reference            = models.CharField(max_length=20, unique=True, blank=True)  # OPP-AAAA-NNN, posée par save()
    intitule             = models.CharField(max_length=250)
    type                 = models.CharField(max_length=20, choices=Type.choices, default=Type.APPEL_PROJETS)
    bailleur             = models.ForeignKey('financements.Bailleur', on_delete=models.PROTECT, related_name='opportunites')
    source               = models.ForeignKey(Source, on_delete=models.SET_NULL, null=True, blank=True, related_name='opportunites')
    reference_appel      = models.CharField(max_length=200, blank=True)
    lots                 = models.TextField(blank=True)
    montant              = models.PositiveBigIntegerField(null=True, blank=True)  # montant ou plafond de l'appel, FCFA
    cofinancement_exige  = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True, validators=POURCENT)
    criteres_eligibilite = models.TextField(blank=True)
    criteres_evaluation  = models.TextField(blank=True)
    date_questions       = models.DateField(null=True, blank=True)
    date_visite          = models.DateField(null=True, blank=True)
    date_limite          = models.DateField()
    lien                 = models.URLField(blank=True)
    fichier              = models.FileField(upload_to='opportunites/', blank=True)
    theme                = models.CharField(max_length=100, blank=True)
    pays                 = models.CharField(max_length=100, blank=True)
    axe                  = models.ForeignKey('planification.AxeStrategique', on_delete=models.SET_NULL, null=True, blank=True, related_name='opportunites')
    programme            = models.ForeignKey('programmes.Programme', on_delete=models.SET_NULL, null=True, blank=True, related_name='opportunites')
    responsable          = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='opportunites_suivies')
    role                 = models.CharField(max_length=15, choices=Role.choices, default=Role.SEUL)
    probabilite          = models.PositiveSmallIntegerField(default=30, validators=POURCENT)  # chance de succès estimée, %
    montant_sollicite    = models.PositiveBigIntegerField(null=True, blank=True)
    montant_obtenu       = models.PositiveBigIntegerField(null=True, blank=True)
    statut               = models.CharField(max_length=12, choices=Statut.choices, default=Statut.VEILLE)
    date_decision        = models.DateField(null=True, blank=True)
    decide_par           = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True, related_name='+')
    motif_decision       = models.TextField(blank=True)
    date_soumission      = models.DateField(null=True, blank=True)
    debriefing           = models.TextField(blank=True)
    lecons               = models.TextField(blank=True)
    proposition          = models.OneToOneField('propositions.Proposition', on_delete=models.SET_NULL, null=True, blank=True, related_name='opportunite')
    created_at           = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['date_limite', 'id']

    def __str__(self):
        return f"{self.reference} — {self.intitule}"

    def save(self, *args, **kwargs):
        if not self.reference:
            self.reference = numero_suivant(Opportunite, 'reference', 'OPP')
        super().save(*args, **kwargs)


class Note(models.Model):
    """Ligne de la grille Go / No-Go d'une opportunité ; libellé et poids copiés de la grille à la création."""
    opportunite = models.ForeignKey(Opportunite, on_delete=models.CASCADE, related_name='notes')
    libelle     = models.CharField(max_length=200)
    poids       = models.PositiveSmallIntegerField(default=1)
    note        = models.PositiveSmallIntegerField(null=True, blank=True, validators=[MaxValueValidator(5)])

    class Meta:
        ordering = ['id']


class Avis(models.Model):

    class Valeur(models.TextChoices):
        GO      = 'go',      'Go'
        NO_GO   = 'no_go',   'No-Go'
        RESERVE = 'reserve', 'Réserve'

    opportunite = models.ForeignKey(Opportunite, on_delete=models.CASCADE, related_name='avis')
    auteur      = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='+')
    avis        = models.CharField(max_length=10, choices=Valeur.choices)
    commentaire = models.TextField(blank=True)
    date        = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['date', 'id']


class Tache(models.Model):
    opportunite = models.ForeignKey(Opportunite, on_delete=models.CASCADE, related_name='taches')
    libelle     = models.CharField(max_length=200)
    echeance    = models.DateField()
    assignee    = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='taches_opportunite')
    faite       = models.BooleanField(default=False)

    class Meta:
        ordering = ['echeance', 'id']


class Partenaire(models.Model):

    class Role(models.TextChoices):
        CHEF_DE_FILE = 'chef_de_file', 'Chef de file'
        MEMBRE       = 'membre',       'Membre'

    opportunite = models.ForeignKey(Opportunite, on_delete=models.CASCADE, related_name='partenaires')
    nom         = models.CharField(max_length=200)
    role        = models.CharField(max_length=15, choices=Role.choices, default=Role.MEMBRE)
    taches      = models.TextField(blank=True)
    part_budget = models.PositiveBigIntegerField(default=0)  # FCFA
    lettre_recue = models.BooleanField(default=False)

    class Meta:
        ordering = ['id']


class Evenement(models.Model):

    class Type(models.TextChoices):
        ACCUSE        = 'accuse',        'Accusé de réception'
        CLARIFICATION = 'clarification', 'Demande de clarification'
        NEGOCIATION   = 'negociation',   'Négociation'
        RESULTAT      = 'resultat',      'Résultat'
        DEBRIEFING    = 'debriefing',    'Débriefing du bailleur'
        AUTRE         = 'autre',         'Autre'

    opportunite = models.ForeignKey(Opportunite, on_delete=models.CASCADE, related_name='evenements')
    type        = models.CharField(max_length=15, choices=Type.choices, default=Type.AUTRE)
    date        = models.DateField()
    description = models.TextField(blank=True)
    auteur      = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='+')

    class Meta:
        ordering = ['date', 'id']


class Piece(models.Model):
    """Pièce administrative de soumission, commune à toutes les opportunités."""

    class Type(models.TextChoices):
        RECEPISSE           = 'recepisse',           'Récépissé de déclaration'
        ATTESTATION_FISCALE = 'attestation_fiscale', 'Attestation fiscale'
        ATTESTATION_SOCIALE = 'attestation_sociale', 'Attestation sociale (CNPS)'
        ETATS_FINANCIERS    = 'etats_financiers',    'États financiers'
        REFERENCE           = 'reference',           'Attestation de référence'
        AUTRE               = 'autre',               'Autre'

    type          = models.CharField(max_length=20, choices=Type.choices, default=Type.AUTRE)
    libelle       = models.CharField(max_length=200)
    fichier       = models.FileField(upload_to='pieces_administratives/', blank=True)
    date_emission = models.DateField(null=True, blank=True)
    date_validite = models.DateField(null=True, blank=True)
    notes         = models.TextField(blank=True)

    class Meta:
        ordering = ['date_validite', 'id']
