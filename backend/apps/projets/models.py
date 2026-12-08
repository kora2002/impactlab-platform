from django.core.validators import MaxValueValidator
from django.db import models
from django.db.models import Sum
from django.utils.text import slugify

from apps.financements.models import Financement

# Exécution du plan (bloc B du cahier des charges IMPACT'LAB 360, modules M09 à M11) :
# projet → activités → tâches, réalisations d'indicateurs à la clôture, tranches des conventions.
# Aucun total n'est stocké : ils sont recalculés dans calculs.py.


class Intervenant(models.Model):
    """Personne qu'on peut désigner chef de projet ou responsable d'une activité ou d'une tâche."""
    # shortcut: référentiel minimal sans compte, à fusionner avec la fiche personne unique quand le socle existera
    nom      = models.CharField(max_length=200, unique=True)
    fonction = models.CharField(max_length=100, blank=True)

    class Meta:
        ordering = ['nom']

    def __str__(self):
        return self.nom


class Projet(models.Model):

    class TypeFinancement(models.TextChoices):
        BAILLEUR      = 'bailleur',      'Bailleur'
        COFINANCEMENT = 'cofinancement', 'Cofinancement'
        FONDS_PROPRES = 'fonds_propres', 'Fonds propres'

    class Phase(models.TextChoices):  # cycle de vie d'un projet (manuel, chapitre IX)
        IDENTIFICATION = 'identification', 'Identification'
        FORMULATION    = 'formulation',    'Formulation'
        DEMARRAGE      = 'demarrage',      'Démarrage'
        EXECUTION      = 'execution',      'Exécution et suivi'
        CLOTURE        = 'cloture',        'Évaluation et clôture'

    programme        = models.ForeignKey('programmes.Programme', on_delete=models.PROTECT, related_name='projets')
    code             = models.CharField(max_length=80, unique=True, blank=True)  # laissé vide : généré par save()
    intitule         = models.CharField(max_length=200)
    type_financement = models.CharField(
        max_length=20, choices=TypeFinancement.choices, default=TypeFinancement.BAILLEUR)
    phase            = models.CharField(max_length=20, choices=Phase.choices, default=Phase.IDENTIFICATION)
    date_debut       = models.DateField()
    date_fin         = models.DateField(null=True, blank=True)
    budget           = models.PositiveBigIntegerField(default=0)  # coût total, en FCFA entiers
    chef_projet      = models.ForeignKey(
        Intervenant, on_delete=models.SET_NULL, null=True, blank=True, related_name='projets')
    actions          = models.ManyToManyField('planification.Action', blank=True, related_name='projets')
    entite           = models.ForeignKey(  # siège ou représentation qui porte le projet (M22-04) ; vide : non rattaché
        'entites.Entite', on_delete=models.PROTECT, null=True, blank=True, related_name='projets')

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['code']

    def __str__(self):
        return f"{self.code} — {self.intitule}"

    def save(self, *args, **kwargs):
        if not self.code:
            self.code = self._nouveau_code()
        super().save(*args, **kwargs)

    def _nouveau_code(self):
        """IL-GDC-[PROGRAMME]-[ANNÉE]-[N°] (M09-02) : le numéro suit le dernier attribué au programme cette année-là."""
        # shortcut: le segment programme vient du nom du programme ; lui donner un sigle dédié si les noms s'allongent
        sigle = slugify(self.programme.nom).replace('-', '').upper()
        prefixe = f"IL-GDC-{sigle}-{self.date_debut.year}-"
        codes = Projet.objects.filter(code__startswith=prefixe).values_list('code', flat=True)
        numeros = [int(code[len(prefixe):]) for code in codes if code[len(prefixe):].isdigit()]
        return f"{prefixe}{max(numeros, default=0) + 1:02d}"


class Travail(models.Model):
    """Ce qu'une activité et une tâche ont en commun."""

    class Statut(models.TextChoices):  # les colonnes du Kanban du cahier des charges (M10-02)
        A_FAIRE       = 'a_faire',       'À faire'
        EN_COURS      = 'en_cours',      'En cours'
        EN_VALIDATION = 'en_validation', 'En validation'
        TERMINE       = 'termine',       'Terminé'

    libelle     = models.CharField(max_length=300)
    responsable = models.ForeignKey(
        Intervenant, on_delete=models.SET_NULL, null=True, blank=True, related_name='%(class)ss')
    date_debut  = models.DateField(null=True, blank=True)
    date_fin    = models.DateField(null=True, blank=True)
    statut      = models.CharField(max_length=20, choices=Statut.choices, default=Statut.A_FAIRE)
    avancement  = models.PositiveSmallIntegerField(default=0, validators=[MaxValueValidator(100)])  # en %

    class Meta:
        abstract = True
        ordering = [models.F('date_debut').asc(nulls_last=True), 'id']

    def __str__(self):
        return self.libelle


class Activite(Travail):
    projet       = models.ForeignKey(Projet, on_delete=models.CASCADE, related_name='activites')
    date_cloture = models.DateField(null=True, blank=True)  # posée par calculs.cloturer, jamais saisie


class Tache(Travail):
    activite = models.ForeignKey(Activite, on_delete=models.CASCADE, related_name='taches')


class Realisation(models.Model):
    """Valeur d'un indicateur du plan atteinte par une activité, saisie à sa clôture (M10-04)."""
    activite   = models.ForeignKey(Activite, on_delete=models.CASCADE, related_name='realisations')
    indicateur = models.ForeignKey('planification.Indicateur', on_delete=models.CASCADE, related_name='realisations')
    valeur     = models.FloatField()

    class Meta:
        unique_together = ['activite', 'indicateur']
        ordering = ['id']


class Tranche(models.Model):
    """Tranche d'une convention de financement, en FCFA comme la convention (M09-06)."""
    financement    = models.ForeignKey(Financement, on_delete=models.CASCADE, related_name='tranches')
    libelle        = models.CharField(max_length=200)
    date_prevue    = models.DateField()
    montant_prevu  = models.DecimalField(max_digits=15, decimal_places=2)
    condition      = models.CharField(max_length=200, blank=True)  # rapport, audit…
    date_reception = models.DateField(null=True, blank=True)
    montant_recu   = models.DecimalField(max_digits=15, decimal_places=2, default=0)

    class Meta:
        ordering = ['date_prevue', 'id']

    def __str__(self):
        return self.libelle

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        self._reporter_le_recu()

    def delete(self, *args, **kwargs):
        resultat = super().delete(*args, **kwargs)
        self._reporter_le_recu()
        return resultat

    def _reporter_le_recu(self):
        # Le « montant réalisé » de la convention suit ses tranches : la page Financements et le tableau de bord restent justes.
        recu = Tranche.objects.filter(financement=self.financement_id).aggregate(total=Sum('montant_recu'))['total'] or 0
        Financement.objects.filter(pk=self.financement_id).update(montant_realise=recu)
