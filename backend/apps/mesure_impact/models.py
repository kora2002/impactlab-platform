from decimal import Decimal

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

# Mesure d'impact à 1, 2 et 3 ans et retour sur investissement d'IMPACT'LAB 360 (bloc F du cahier des charges, module M26) :
# enquêtes de suivi des bénéficiaires, valeurs de référence, ajustements, carte d'impact ; les calculs sont dans calculs.py.

POURCENT = [MinValueValidator(Decimal(0)), MaxValueValidator(Decimal(100))]
COMPTE = dict(to=settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True)


def _pourcent(defaut=0):
    return models.DecimalField(max_digits=5, decimal_places=2, default=Decimal(defaut), validators=POURCENT)


class Reglage(models.Model):
    """Une seule ligne (pk 1). Valeurs retenues faute de chiffre dans le CDC."""
    taux_structure  = _pourcent(10)   # frais de structure, en % des coûts directs
    ecart_scenarios = _pourcent(20)   # scénarios bas et haut : VA des bénéfices ∓ cet écart


class Suivi(models.Model):
    class Groupe(models.TextChoices):
        SUIVI      = 'suivi',      'Groupe suivi'
        COMPARAISON = 'comparaison', 'Groupe de comparaison'

    projet       = models.ForeignKey('projets.Projet', on_delete=models.CASCADE, related_name='suivis_impact')
    beneficiaire = models.ForeignKey('beneficiaires.Beneficiaire', on_delete=models.CASCADE, related_name='suivis_impact')
    cohorte      = models.ForeignKey('programmes.Cohorte', on_delete=models.SET_NULL, null=True, blank=True, related_name='+')
    groupe       = models.CharField(max_length=12, choices=Groupe.choices, default=Groupe.SUIVI)
    date_sortie  = models.DateField()
    created_at   = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['projet', 'groupe', 'beneficiaire__nom', 'beneficiaire__prenom']
        constraints = [models.UniqueConstraint(fields=['projet', 'beneficiaire'], name='suivi_impact_unique')]


class Enquete(models.Model):
    class Vague(models.IntegerChoices):
        REFERENCE = 0,  'Référence (à la sortie)'
        M12       = 12, 'À 12 mois'
        M24       = 24, 'À 24 mois'
        M36       = 36, 'À 36 mois'

    class Statut(models.TextChoices):
        A_FAIRE     = 'a_faire',     'À faire'
        REPONDUE    = 'repondue',    'Répondue'
        INJOIGNABLE = 'injoignable', 'Injoignable'
        REFUS       = 'refus',       'Refus'

    class Emploi(models.TextChoices):
        SALARIE     = 'salarie',     'Salarié(e)'
        AUTO_EMPLOI = 'auto_emploi', 'Auto-emploi'
        SANS_EMPLOI = 'sans_emploi', 'Sans emploi'
        ETUDES      = 'etudes',      'En études ou en formation'

    suivi            = models.ForeignKey(Suivi, on_delete=models.CASCADE, related_name='enquetes')
    vague            = models.PositiveSmallIntegerField(choices=Vague.choices)
    date_prevue      = models.DateField()
    statut           = models.CharField(max_length=12, choices=Statut.choices, default=Statut.A_FAIRE)
    date_reponse     = models.DateField(null=True, blank=True)
    relances         = models.PositiveSmallIntegerField(default=0)
    derniere_relance = models.DateField(null=True, blank=True)
    # Grille fixe, remplie seulement quand l'enquête est répondue
    emploi             = models.CharField(max_length=12, choices=Emploi.choices, blank=True)
    revenu_mensuel     = models.PositiveBigIntegerField(null=True, blank=True)   # FCFA
    entreprise_active  = models.BooleanField(null=True, blank=True)
    emplois_crees      = models.PositiveIntegerField(null=True, blank=True)
    financements_leves = models.PositiveBigIntegerField(null=True, blank=True)   # FCFA
    commentaire        = models.TextField(blank=True)
    auteur             = models.ForeignKey(**COMPTE, related_name='+')

    class Meta:
        ordering = ['suivi', 'vague']
        constraints = [models.UniqueConstraint(fields=['suivi', 'vague'], name='enquete_impact_unique')]


class ValeurReference(models.Model):
    """Valeur monétaire de référence (proxy financier) ; seule une valeur validée par la Direction entre dans un calcul."""
    libelle         = models.CharField(max_length=200)
    unite           = models.CharField(max_length=120)          # ex. « par emploi créé et par an »
    valeur          = models.PositiveBigIntegerField()          # FCFA
    source          = models.TextField()
    date_source     = models.DateField()
    validee         = models.BooleanField(default=False)
    validee_par     = models.ForeignKey(**COMPTE, related_name='+')
    date_validation = models.DateField(null=True, blank=True)

    class Meta:
        ordering = ['libelle']

    def __str__(self):
        return self.libelle


class Parametres(models.Model):
    """Ajustements du calcul d'impact d'un projet, avec leurs hypothèses et sources (M26-06)."""

    class Methode(models.TextChoices):
        CONTRIBUTION = 'contribution', 'Analyse de contribution'
        RECOLTE      = 'recolte',      'Récolte des effets'
        CPS          = 'cps',          'Changement le plus significatif'

    projet         = models.OneToOneField('projets.Projet', on_delete=models.CASCADE, related_name='parametres_impact')
    aubaine        = _pourcent()
    deplacement    = _pourcent()
    attribution    = _pourcent()    # part attribuable à d'autres acteurs
    degressivite   = _pourcent()    # baisse annuelle de l'effet
    actualisation  = _pourcent('3.5')
    duree          = models.PositiveSmallIntegerField(default=3, validators=[MinValueValidator(1), MaxValueValidator(10)])
    hypotheses     = models.TextField(blank=True)
    methode_qualitative = models.CharField(max_length=12, choices=Methode.choices, blank=True)
    notes_qualitatives  = models.TextField(blank=True)
    modifie_par    = models.ForeignKey(**COMPTE, related_name='+')
    modifie_le     = models.DateTimeField(auto_now=True)


class Resultat(models.Model):
    """Ligne de la carte d'impact : une quantité d'effets et la valeur de référence qui la monétise."""

    class Source(models.TextChoices):
        SAISIE      = 'saisie',      'Quantité saisie'
        EMPLOI      = 'emploi',      'Personnes en emploi (enquêtes)'
        ENTREPRISES = 'entreprises', 'Entreprises actives (enquêtes)'
        EMPLOIS     = 'emplois',     'Emplois créés (enquêtes)'

    projet   = models.ForeignKey('projets.Projet', on_delete=models.CASCADE, related_name='resultats_impact')
    libelle  = models.CharField(max_length=200)
    source   = models.CharField(max_length=12, choices=Source.choices, default=Source.SAISIE)
    quantite = models.PositiveIntegerField(null=True, blank=True)
    valeur   = models.ForeignKey(ValeurReference, on_delete=models.PROTECT, related_name='resultats')

    class Meta:
        ordering = ['projet', 'id']
