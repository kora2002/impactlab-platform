from decimal import Decimal

from django.conf import settings
from django.db import models

# Personnel d'IMPACT'LAB 360 (bloc D du cahier des charges, module M15), premier passage : dossier (manuel IV.3), feuilles de
# temps mensuelles par projet, congés et absences. La paie viendra ensuite. Soldes et imputation dans calculs.py.


class Reglage(models.Model):
    """Une seule ligne (pk 1)."""
    jours_par_mois = models.DecimalField(max_digits=4, decimal_places=2, default=Decimal('2.2'))  # Code du travail ivoirien : 2,2 jours ouvrables par mois de service
    taux_charges   = models.DecimalField(max_digits=5, decimal_places=2, default=0)              # charges patronales, % du brut, à fixer par le RAF


class Agent(models.Model):

    class Sexe(models.TextChoices):
        FEMME = 'F', 'Femme'
        HOMME = 'H', 'Homme'

    matricule      = models.CharField(max_length=10, unique=True, blank=True)  # P-NNNN, attribué seul
    nom            = models.CharField(max_length=150)
    prenom         = models.CharField(max_length=150, blank=True)
    sexe           = models.CharField(max_length=1, choices=Sexe.choices, blank=True)
    date_naissance = models.DateField(null=True, blank=True)
    email          = models.EmailField(blank=True)
    telephone      = models.CharField(max_length=30, blank=True)
    adresse        = models.CharField(max_length=300, blank=True)
    numero_cnps    = models.CharField(max_length=30, blank=True)
    entite         = models.CharField(max_length=100, default='Siège')
    superieur      = models.ForeignKey('self', on_delete=models.SET_NULL, null=True, blank=True, related_name='equipe')
    compte         = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='agent')
    date_entree    = models.DateField()
    date_sortie    = models.DateField(null=True, blank=True)
    motif_sortie   = models.CharField(max_length=200, blank=True)
    notes          = models.TextField(blank=True)

    class Meta:
        ordering = ['nom', 'prenom']

    def __str__(self):
        return f"{self.prenom} {self.nom}".strip()

    def save(self, *args, **kwargs):
        if not self.matricule:
            numeros = Agent.objects.filter(matricule__startswith='P-').values_list('matricule', flat=True)
            self.matricule = f"P-{max((int(n[2:]) for n in numeros), default=0) + 1:04d}"
        super().save(*args, **kwargs)


class Contrat(models.Model):

    class Type(models.TextChoices):
        CDI        = 'cdi',        'CDI'
        CDD        = 'cdd',        'CDD'
        STAGE      = 'stage',      'Stage'
        CONVENTION = 'convention', 'Convention'

    agent        = models.ForeignKey(Agent, on_delete=models.CASCADE, related_name='contrats')
    type         = models.CharField(max_length=10, choices=Type.choices)
    poste        = models.CharField(max_length=200)
    debut        = models.DateField()
    fin          = models.DateField(null=True, blank=True)
    salaire_brut = models.PositiveBigIntegerField()  # FCFA par mois
    note         = models.CharField(max_length=300, blank=True)

    class Meta:
        ordering = ['-debut', '-id']


class Piece(models.Model):
    agent   = models.ForeignKey(Agent, on_delete=models.CASCADE, related_name='pieces')
    libelle = models.CharField(max_length=200)
    fichier = models.FileField(upload_to='personnel/')
    date    = models.DateField(auto_now_add=True)

    class Meta:
        ordering = ['-date', '-id']


class FeuilleTemps(models.Model):

    class Statut(models.TextChoices):
        BROUILLON = 'brouillon', 'Brouillon'
        SOUMISE   = 'soumise',   'Soumise'
        VALIDEE   = 'validee',   'Validée'
        REJETEE   = 'rejetee',   'Rejetée'

    agent       = models.ForeignKey(Agent, on_delete=models.PROTECT, related_name='feuilles')
    mois        = models.DateField()  # toujours le 1er du mois
    statut      = models.CharField(max_length=10, choices=Statut.choices, default=Statut.BROUILLON)
    note        = models.CharField(max_length=300, blank=True)  # motif du rejet
    validee_par = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='+')
    validee_le  = models.DateField(null=True, blank=True)

    class Meta:
        ordering = ['-mois', 'agent__nom']
        constraints = [models.UniqueConstraint(fields=['agent', 'mois'], name='personnel_une_feuille_par_mois')]


class LigneTemps(models.Model):
    feuille  = models.ForeignKey(FeuilleTemps, on_delete=models.CASCADE, related_name='lignes')
    projet   = models.ForeignKey('projets.Projet', on_delete=models.PROTECT, null=True, blank=True, related_name='lignes_temps')  # vide : hors projet
    activite = models.ForeignKey('projets.Activite', on_delete=models.SET_NULL, null=True, blank=True, related_name='lignes_temps')
    heures   = models.DecimalField(max_digits=5, decimal_places=2)

    class Meta:
        ordering = ['id']


class Absence(models.Model):

    class Type(models.TextChoices):
        CONGE        = 'conge',        'Congé annuel'
        AUTORISATION = 'autorisation', "Autorisation d'absence"
        MALADIE      = 'maladie',      'Arrêt maladie'
        AUTRE        = 'autre',        'Autre absence'

    class Statut(models.TextChoices):
        DEMANDEE = 'demandee', 'Demandée'
        VALIDEE  = 'validee',  'Validée'
        REFUSEE  = 'refusee',  'Refusée'
        ANNULEE  = 'annulee',  'Annulée'

    agent        = models.ForeignKey(Agent, on_delete=models.PROTECT, related_name='absences')
    type         = models.CharField(max_length=12, choices=Type.choices)
    debut        = models.DateField()
    fin          = models.DateField()
    jours        = models.PositiveSmallIntegerField()  # jours ouvrables, du lundi au samedi
    motif        = models.CharField(max_length=300, blank=True)
    justificatif = models.FileField(upload_to='personnel/', blank=True)
    statut       = models.CharField(max_length=10, choices=Statut.choices, default=Statut.DEMANDEE)
    decide_par   = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='+')
    decide_le    = models.DateField(null=True, blank=True)
    note         = models.CharField(max_length=300, blank=True)  # motif du refus

    class Meta:
        ordering = ['-debut', '-id']


class AjustementConge(models.Model):
    agent = models.ForeignKey(Agent, on_delete=models.CASCADE, related_name='ajustements')
    date  = models.DateField()
    jours = models.DecimalField(max_digits=5, decimal_places=2)  # positif ou négatif
    motif = models.CharField(max_length=200)

    class Meta:
        ordering = ['-date', '-id']
