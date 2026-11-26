from django.core.validators import MinValueValidator
from django.db import models

# Gouvernance statutaire d'IMPACT'LAB 360 (bloc A du cahier des charges, modules M01 à M03).
# Les règles des statuts (quorum, majorité, pouvoirs, mandats) sont des champs de l'organe, modifiables ;
# leur application est dans regles.py.


class Organe(models.Model):

    class Majorite(models.TextChoices):
        EXPRIMES = 'exprimes', 'Plus de voix pour que contre'
        PRESENTS = 'presents', 'Plus de la moitié des voix présentes ou représentées'

    code = models.CharField(max_length=10, unique=True)  # AG, CA, BE, CC… : préfixe des numéros de résolution
    nom  = models.CharField(max_length=200)
    reunions_par_an     = models.PositiveSmallIntegerField(null=True, blank=True)
    # Quorum : part des membres qui doit être présente ou représentée (2/3 pour l'AG)
    quorum_numerateur   = models.PositiveSmallIntegerField(default=1)
    quorum_denominateur = models.PositiveSmallIntegerField(default=2, validators=[MinValueValidator(1)])
    quorum_strict       = models.BooleanField(default=True)  # « majorité des membres » : strictement plus
    majorite            = models.CharField(max_length=10, choices=Majorite.choices, default=Majorite.EXPRIMES)
    # Voix qu'une personne peut porter, la sienne comprise : 1 = aucune procuration, 2 = un pouvoir
    pouvoirs_max        = models.PositiveSmallIntegerField(default=1, validators=[MinValueValidator(1)])
    voix_preponderante  = models.BooleanField(default=False)  # la voix du président départage une égalité
    duree_mandat        = models.PositiveSmallIntegerField(null=True, blank=True)  # en années

    class Meta:
        ordering = ['id']

    def __str__(self):
        return f"{self.code} — {self.nom}"


class Mandat(models.Model):

    class Statut(models.TextChoices):
        ACTIF          = 'actif',          'Actif'
        PROVISOIRE     = 'provisoire',     "Provisoire, à ratifier par l'AG"
        DEMISSIONNAIRE = 'demissionnaire', 'Démissionnaire'
        TERMINE        = 'termine',        'Terminé'

    VOTANTS = (Statut.ACTIF, Statut.PROVISOIRE)

    organe         = models.ForeignKey(Organe, on_delete=models.CASCADE, related_name='mandats')
    # shortcut: nom libre, à relier à la fiche personne unique quand le socle IMPACT'LAB 360 existera
    personne       = models.CharField(max_length=200)
    fonction       = models.CharField(max_length=100, blank=True)
    est_president  = models.BooleanField(default=False)
    date_debut     = models.DateField()
    date_fin       = models.DateField(null=True, blank=True)
    statut         = models.CharField(max_length=20, choices=Statut.choices, default=Statut.ACTIF)
    resolution_ref = models.CharField(max_length=50, blank=True)  # résolution d'élection ou de nomination

    class Meta:
        ordering = ['organe', '-est_president', 'personne']

    def __str__(self):
        return f"{self.personne} ({self.organe.code})"

    def save(self, *args, **kwargs):
        # Échéance par défaut : date de début + durée de mandat de l'organe (CA 5 ans, BE 4 ans…)
        if not self.date_fin and self.organe.duree_mandat:
            annee = self.date_debut.year + self.organe.duree_mandat
            try:
                self.date_fin = self.date_debut.replace(year=annee)
            except ValueError:  # 29 février d'une année bissextile
                self.date_fin = self.date_debut.replace(year=annee, day=28)
        super().save(*args, **kwargs)


class Reunion(models.Model):

    class Type(models.TextChoices):
        ORDINAIRE      = 'ordinaire',      'Ordinaire'
        EXTRAORDINAIRE = 'extraordinaire', 'Extraordinaire'

    class Statut(models.TextChoices):
        PLANIFIEE = 'planifiee', 'Planifiée'
        CONVOQUEE = 'convoquee', 'Convoquée'
        TENUE     = 'tenue',     'Tenue et clôturée'

    organe            = models.ForeignKey(Organe, on_delete=models.CASCADE, related_name='reunions')
    type              = models.CharField(max_length=20, choices=Type.choices, default=Type.ORDINAIRE)
    date              = models.DateField()
    lieu              = models.CharField(max_length=200, blank=True)
    statut            = models.CharField(max_length=20, choices=Statut.choices, default=Statut.PLANIFIEE)
    ordre_du_jour     = models.TextField(blank=True)
    president_seance  = models.CharField(max_length=200, blank=True)
    secretaire_seance = models.CharField(max_length=200, blank=True)
    proces_verbal     = models.TextField(blank=True)  # notes de séance reprises dans le PV

    class Meta:
        ordering = ['-date']

    def __str__(self):
        return f"{self.organe.code} du {self.date:%d/%m/%Y}"


class Participation(models.Model):

    class Presence(models.TextChoices):
        NON_POINTE = 'non_pointe', 'Non pointé'
        PRESENT    = 'present',    'Présent'
        REPRESENTE = 'represente', 'Représenté'
        EXCUSE     = 'excuse',     'Excusé'
        ABSENT     = 'absent',     'Absent'

    reunion        = models.ForeignKey(Reunion, on_delete=models.CASCADE, related_name='participations')
    mandat         = models.ForeignKey(Mandat, on_delete=models.CASCADE, related_name='participations')
    presence       = models.CharField(max_length=20, choices=Presence.choices, default=Presence.NON_POINTE)
    # Celui qui porte le pouvoir de ce participant ; « pouvoirs » = les participants qu'il représente
    represente_par = models.ForeignKey(
        'self', on_delete=models.SET_NULL, null=True, blank=True, related_name='pouvoirs')

    class Meta:
        unique_together = ['reunion', 'mandat']


class Resolution(models.Model):

    class Type(models.TextChoices):
        COMPTES    = 'comptes',    'Approbation des comptes'
        QUITUS     = 'quitus',     'Quitus'
        ELECTION   = 'election',   'Élection'
        NOMINATION = 'nomination', 'Nomination'
        COTISATION = 'cotisation', 'Cotisations'
        BUDGET     = 'budget',     'Budget'
        RADIATION  = 'radiation',  'Radiation'
        TEXTES     = 'textes',     'Modification des statuts ou du RI'
        AUTRE      = 'autre',      'Autre'

    reunion = models.ForeignKey(Reunion, on_delete=models.CASCADE, related_name='resolutions')
    numero  = models.CharField(max_length=30, unique=True)  # ORGANE-ANNÉE-RNN, attribué à la création
    type    = models.CharField(max_length=20, choices=Type.choices, default=Type.AUTRE)
    libelle = models.CharField(max_length=300)
    texte   = models.TextField(blank=True)

    class Meta:
        ordering = ['numero']

    def __str__(self):
        return f"{self.numero} — {self.libelle}"


class Vote(models.Model):

    class Choix(models.TextChoices):
        POUR       = 'pour',       'Pour'
        CONTRE     = 'contre',     'Contre'
        ABSTENTION = 'abstention', 'Abstention'

    resolution    = models.ForeignKey(Resolution, on_delete=models.CASCADE, related_name='votes')
    participation = models.ForeignKey(Participation, on_delete=models.CASCADE, related_name='votes')
    choix         = models.CharField(max_length=20, choices=Choix.choices)

    class Meta:
        unique_together = ['resolution', 'participation']


class ActionSuivi(models.Model):
    """Ce qu'une décision impose de faire, suivi jusqu'à sa clôture (M03-05)."""

    class Statut(models.TextChoices):
        A_LANCER   = 'a_lancer',   'À lancer'
        EN_COURS   = 'en_cours',   'En cours'
        REALISEE   = 'realisee',   'Réalisée'
        ABANDONNEE = 'abandonnee', 'Abandonnée'

    CLOS = (Statut.REALISEE, Statut.ABANDONNEE)

    resolution  = models.ForeignKey(Resolution, on_delete=models.CASCADE, related_name='actions')
    libelle     = models.CharField(max_length=300)
    responsable = models.CharField(max_length=200, blank=True)
    echeance    = models.DateField(null=True, blank=True)
    statut      = models.CharField(max_length=20, choices=Statut.choices, default=Statut.A_LANCER)
    commentaire = models.TextField(blank=True)

    class Meta:
        ordering = ['echeance', 'id']

    def __str__(self):
        return self.libelle
