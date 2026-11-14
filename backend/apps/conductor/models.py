from django.conf import settings
from django.db import models

# Miroir des rapports DOT Conductor (annexe A du cahier des charges du 11/11/2026).
# Les données se saisissent dans Conductor : ces tables sont rechargées à chaque import.


class CibleCohorte(models.Model):
    """Cibles et seuils d'un Round, une ligne par cohorte (tbl_Cibles)."""
    round                  = models.CharField(max_length=50)
    cohorte                = models.PositiveIntegerField()
    date_debut             = models.DateField()
    date_fin               = models.DateField()
    cible_jp               = models.PositiveIntegerField(default=750)
    cible_femmes           = models.FloatField(default=0.70)
    # La cible PDH du Round se saisit une seule fois, sur la cohorte 1
    cible_pdh              = models.PositiveIntegerField(null=True, blank=True)
    seuil_presence         = models.FloatField(default=0.70)
    seuil_inactivite_jours = models.PositiveIntegerField(default=30)
    cible_achevement_jp    = models.FloatField(null=True, blank=True)
    cible_deploiement_jl   = models.FloatField(null=True, blank=True)

    class Meta:
        unique_together = ['round', 'cohorte']
        ordering = ['round', 'cohorte']

    def __str__(self):
        return f"{self.round} — cohorte {self.cohorte}"


class JeuneLeader(models.Model):
    """Un JL par Round : rapports « Enregistrés », « Progrès d'apprentissage » et « Login Activity » réunis par e-mail."""
    round               = models.CharField(max_length=50)
    nom                 = models.CharField(max_length=200)
    email               = models.CharField(max_length=254)
    genre               = models.CharField(max_length=10, blank=True)
    pdh                 = models.BooleanField(default=False)
    statut              = models.CharField(max_length=30, blank=True)
    cohorte             = models.CharField(max_length=100, blank=True)
    nb_jp               = models.PositiveIntegerField(null=True, blank=True)
    modules_faits       = models.PositiveIntegerField(null=True, blank=True)
    modules_total       = models.PositiveIntegerField(null=True, blank=True)
    date_enregistrement = models.DateField(null=True, blank=True)
    code_conduite       = models.BooleanField(null=True, blank=True)
    protection_enfant   = models.BooleanField(null=True, blank=True)
    contrat_jl          = models.BooleanField(null=True, blank=True)
    organisation_hote   = models.CharField(max_length=200, blank=True)

    # Progrès d'apprentissage
    nb_en_cours         = models.PositiveIntegerField(null=True, blank=True)
    nb_non_commences    = models.PositiveIntegerField(null=True, blank=True)

    # Login Activity
    activite             = models.CharField(max_length=50, blank=True)
    double_auth          = models.BooleanField(null=True, blank=True)
    derniere_connexion   = models.DateField(null=True, blank=True)
    derniere_utilisation = models.DateField(null=True, blank=True)
    pages_vues           = models.PositiveIntegerField(null=True, blank=True)

    class Meta:
        unique_together = ['round', 'email']
        ordering = ['nom']

    def __str__(self):
        return f"{self.nom} ({self.round})"


class JeunePair(models.Model):
    """Un JP par Round et par cohorte (tbl_JP)."""
    round               = models.CharField(max_length=50)
    id_jp               = models.CharField(max_length=255)
    nom                 = models.CharField(max_length=200)
    genre               = models.CharField(max_length=10, blank=True)
    date_naissance      = models.DateField(null=True, blank=True)
    telephone           = models.CharField(max_length=30, blank=True)
    email               = models.CharField(max_length=254, blank=True)
    consentement        = models.BooleanField(null=True, blank=True)
    pdh                 = models.BooleanField(default=False)
    deplace             = models.BooleanField(default=False)
    refugie             = models.BooleanField(default=False)
    rural               = models.BooleanField(default=False)
    nb_enfants          = models.PositiveIntegerField(null=True, blank=True)
    jeune_leader        = models.CharField(max_length=200, blank=True)
    classe              = models.CharField(max_length=100, blank=True)
    cohorte             = models.PositiveIntegerField(null=True, blank=True)
    pct_presence        = models.FloatField(null=True, blank=True)   # entre 0 et 1
    statut_conductor    = models.CharField(max_length=30, blank=True)
    motif_abandon       = models.CharField(max_length=200, blank=True)
    date_enregistrement = models.DateField(null=True, blank=True)
    est_test            = models.BooleanField(default=False)

    class Meta:
        indexes = [models.Index(fields=['round', 'id_jp'])]
        ordering = ['nom']

    def __str__(self):
        return f"{self.nom} ({self.round})"


class PresenceJL(models.Model):
    """Résumé de la présence par JL, au format long : sert à comparer nos totaux à ceux de Conductor."""
    round      = models.CharField(max_length=50)
    nom_jl     = models.CharField(max_length=200)
    cohorte    = models.CharField(max_length=50, blank=True)
    indicateur = models.CharField(max_length=100)
    sexe       = models.CharField(max_length=10)
    valeur     = models.FloatField(default=0)


class PresenceJour(models.Model):
    """Présence quotidienne : une ligne par JP et par séance."""
    round   = models.CharField(max_length=50)
    nom_jl  = models.CharField(max_length=200, blank=True)
    classe  = models.CharField(max_length=100, blank=True)
    date    = models.DateField()
    id_jp   = models.CharField(max_length=255)
    present = models.BooleanField(default=True)
    module  = models.CharField(max_length=200, blank=True)

    class Meta:
        indexes = [models.Index(fields=['round', 'id_jp'])]


class Anomalie(models.Model):
    """Questions opérationnelles : jour sans présence saisie ou à plus de 3 modules."""
    round  = models.CharField(max_length=50)
    nom_jl = models.CharField(max_length=200)
    classe = models.CharField(max_length=100, blank=True)
    date   = models.DateField()
    type   = models.CharField(max_length=50, blank=True)


class Doublon(models.Model):
    """Une fiche d'un groupe de doublons potentiels. « traite » est saisi par le MERL et survit aux imports."""
    round               = models.CharField(max_length=50)
    groupe              = models.CharField(max_length=50)
    probabilite         = models.FloatField(null=True, blank=True)   # entre 0 et 1
    nom                 = models.CharField(max_length=200, blank=True)
    date_naissance      = models.DateField(null=True, blank=True)
    email               = models.CharField(max_length=254, blank=True)
    telephone           = models.CharField(max_length=30, blank=True)
    jeune_leader        = models.CharField(max_length=200, blank=True)
    organisation        = models.CharField(max_length=200, blank=True)
    cohorte             = models.CharField(max_length=50, blank=True)
    pct_presence        = models.FloatField(null=True, blank=True)
    type_correspondance = models.CharField(max_length=50, blank=True)
    autre_partenaire    = models.BooleanField(default=False)
    traite              = models.BooleanField(default=False)


class ImportConductor(models.Model):
    """Journal des imports. La date de relevé la plus récente sert de « aujourd'hui » dans les calculs."""
    round       = models.CharField(max_length=50)
    table       = models.CharField(max_length=30)
    date_ref    = models.DateField()
    nb_lignes   = models.PositiveIntegerField()
    nb_rejets   = models.PositiveIntegerField(default=0)
    fichier     = models.CharField(max_length=200, blank=True)
    utilisateur = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True)
    created_at  = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']


class ReleveKPI(models.Model):
    """Historique : la valeur de chaque indicateur à chaque date de relevé."""
    round    = models.CharField(max_length=50)
    date_ref = models.DateField()
    code     = models.CharField(max_length=30)
    valeur   = models.FloatField()

    class Meta:
        unique_together = ['round', 'date_ref', 'code']
        ordering = ['date_ref']
