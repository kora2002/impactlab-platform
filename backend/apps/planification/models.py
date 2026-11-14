from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

# Chaîne de planification d'IMPACT'LAB 360 (bloc B du cahier des charges, modules M05 à M08) :
# plan stratégique → objectifs → axes → actions → indicateurs et budgets annuels → PTBA.
# Aucun total n'est stocké : ils sont recalculés dans calculs.py.


class PlanStrategique(models.Model):

    class Statut(models.TextChoices):
        BROUILLON    = 'brouillon',    'Brouillon'
        CONSULTATION = 'consultation', 'Consultation interne'
        VALIDE_CA    = 'valide_ca',    'Validé par le CA'
        ADOPTE_AG    = 'adopte_ag',    "Adopté par l'AG"
        EN_EXECUTION = 'en_execution', 'En exécution'
        REVISE       = 'revise',       'Révisé à mi-parcours'
        CLOTURE      = 'cloture',      'Clôturé'

    intitule    = models.CharField(max_length=200)
    code        = models.CharField(max_length=30, unique=True)
    annee_debut = models.PositiveIntegerField()
    duree       = models.PositiveSmallIntegerField(
        default=5, validators=[MinValueValidator(3), MaxValueValidator(5)])  # 3 à 5 ans (M05-01)
    statut      = models.CharField(max_length=20, choices=Statut.choices, default=Statut.BROUILLON)

    created_at  = models.DateTimeField(auto_now_add=True)
    updated_at  = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-annee_debut']

    def __str__(self):
        return self.intitule

    @property
    def annees(self):
        return list(range(self.annee_debut, self.annee_debut + self.duree))


class ObjectifStrategique(models.Model):
    plan    = models.ForeignKey(PlanStrategique, on_delete=models.CASCADE, related_name='objectifs')
    numero  = models.PositiveIntegerField()
    libelle = models.CharField(max_length=300)

    class Meta:
        ordering = ['numero']
        unique_together = ['plan', 'numero']

    def __str__(self):
        return f"OS {self.numero} — {self.libelle}"


class AxeStrategique(models.Model):
    objectif = models.ForeignKey(ObjectifStrategique, on_delete=models.CASCADE, related_name='axes')
    numero   = models.PositiveIntegerField()  # numérotation continue dans le plan (Axe 1 à 8), pas par objectif
    libelle  = models.CharField(max_length=300)

    class Meta:
        ordering = ['numero']

    def __str__(self):
        return f"Axe {self.numero} — {self.libelle}"


class Action(models.Model):
    axe                 = models.ForeignKey(AxeStrategique, on_delete=models.CASCADE, related_name='actions')
    libelle             = models.CharField(max_length=300)
    objectif_specifique = models.TextField(blank=True)
    resultats_attendus  = models.TextField(blank=True)
    departement         = models.CharField(max_length=100, blank=True)
    # shortcut: nom libre, à relier à la fiche personne unique quand le socle IMPACT'LAB 360 existera
    referent            = models.CharField(max_length=200, blank=True)
    ordre               = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ['ordre', 'id']

    def __str__(self):
        return self.libelle


class Indicateur(models.Model):

    class Agregation(models.TextChoices):
        CUMUL    = 'cumul',    'Cumul des années'
        DERNIERE = 'derniere', 'Valeur de la dernière année'

    action     = models.ForeignKey(Action, on_delete=models.CASCADE, related_name='indicateurs')
    libelle    = models.CharField(max_length=300)
    unite      = models.CharField(max_length=50, blank=True)
    agregation = models.CharField(max_length=10, choices=Agregation.choices, default=Agregation.CUMUL)
    reference  = models.FloatField(null=True, blank=True)  # valeur de référence à fin N-1

    class Meta:
        ordering = ['id']

    def __str__(self):
        return self.libelle


class CibleAnnuelle(models.Model):
    indicateur = models.ForeignKey(Indicateur, on_delete=models.CASCADE, related_name='cibles')
    annee      = models.PositiveIntegerField()
    valeur     = models.FloatField()

    class Meta:
        unique_together = ['indicateur', 'annee']
        ordering = ['annee']


class BudgetAnnuel(models.Model):
    """Budget d'une action pour une année, en FCFA entiers."""
    action                = models.ForeignKey(Action, on_delete=models.CASCADE, related_name='budgets')
    annee                 = models.PositiveIntegerField()
    budget                = models.PositiveBigIntegerField(default=0)
    financement_exterieur = models.PositiveBigIntegerField(default=0)
    fonds_propres         = models.PositiveBigIntegerField(default=0)

    class Meta:
        unique_together = ['action', 'annee']
        ordering = ['annee']


class PTBA(models.Model):
    """Plan de travail et budget annuel : la tranche d'une année du plan stratégique."""

    class Statut(models.TextChoices):
        PREPARATION = 'preparation', 'En préparation'
        ARBITRAGE   = 'arbitrage',   'En arbitrage'
        VALIDE_DE   = 'valide_de',   'Validé par la Direction Exécutive'
        VOTE_CA     = 'vote_ca',     'Voté par le CA'
        ADOPTE      = 'adopte',      "Présenté à l'AG"

    plan   = models.ForeignKey(PlanStrategique, on_delete=models.CASCADE, related_name='ptbas')
    annee  = models.PositiveIntegerField()
    statut = models.CharField(max_length=20, choices=Statut.choices, default=Statut.PREPARATION)
    # Règle d'équilibre : part maximale du personnel et du fonctionnement (40 % dans le PTBA 2027)
    plafond_fonctionnement = models.FloatField(
        default=0.40, validators=[MinValueValidator(0), MaxValueValidator(1)])

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ['plan', 'annee']
        ordering = ['annee']

    def __str__(self):
        return f"PTBA {self.annee} — {self.plan}"


class LignePTBA(models.Model):
    """Une action retenue pour l'année : budget par nature de dépense et mois d'exécution."""
    ptba   = models.ForeignKey(PTBA, on_delete=models.CASCADE, related_name='lignes')
    action = models.ForeignKey(Action, on_delete=models.CASCADE, related_name='lignes_ptba')

    personnel       = models.PositiveBigIntegerField(default=0)
    fonctionnement  = models.PositiveBigIntegerField(default=0)
    activites       = models.PositiveBigIntegerField(default=0)
    investissements = models.PositiveBigIntegerField(default=0)
    imprevus        = models.PositiveBigIntegerField(default=0)

    financement_exterieur = models.PositiveBigIntegerField(default=0)
    mois = models.JSONField(default=list, blank=True)  # mois d'exécution, de 1 (janvier) à 12

    class Meta:
        unique_together = ['ptba', 'action']
