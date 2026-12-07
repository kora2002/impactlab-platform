from django.conf import settings
from django.core.files.storage import FileSystemStorage
from django.db import models


def stockage_prive():
    """Pièces des alertes hors du dossier media servi publiquement : elles ne sortent que par la vue protégée."""
    return FileSystemStorage(location=settings.BASE_DIR / 'prive' / 'ethique')


COMPTE = settings.AUTH_USER_MODEL


class Reglage(models.Model):
    """Documents à signer chaque année (M21-06) ; une seule ligne."""
    code_ethique   = models.FileField(upload_to='ethique/documents/', blank=True)
    politique_peas = models.FileField(upload_to='ethique/documents/', blank=True)


class Habilitation(models.Model):
    """Comptes qui reçoivent et traitent les alertes (M21-02)."""

    class Qualite(models.TextChoices):
        REFERENT = 'referent', 'Référent éthique'
        COMITE   = 'comite',   "Membre du comité d'éthique"

    compte      = models.OneToOneField(COMPTE, on_delete=models.CASCADE, related_name='habilitation_ethique')
    qualite     = models.CharField(max_length=10, choices=Qualite.choices)
    accorde_par = models.ForeignKey(COMPTE, on_delete=models.SET_NULL, null=True, blank=True, related_name='+')
    date        = models.DateField(auto_now_add=True)


class Alerte(models.Model):
    """Signalement reçu par le canal confidentiel et son traitement (M21-01 à 04)."""

    class Categorie(models.TextChoices):
        FRAUDE         = 'fraude',         'Fraude ou corruption'
        PEAS           = 'peas',           'Exploitation, abus ou harcèlement sexuels'
        HARCELEMENT    = 'harcelement',    'Harcèlement moral'
        DISCRIMINATION = 'discrimination', 'Discrimination'
        CONFLIT        = 'conflit',        "Conflit d'intérêts"
        SECURITE       = 'securite',       'Atteinte à la sécurité des personnes'
        AUTRE          = 'autre',          'Autre manquement'

    class Statut(models.TextChoices):
        RECUE   = 'recue',   'Reçue'
        ACCUSEE = 'accusee', 'Réception accusée'
        ENQUETE = 'enquete', 'En enquête'
        CONCLUE = 'conclue', 'Conclusions rendues'
        DECIDEE = 'decidee', 'Décision prise'
        CLOSE   = 'close',   'Close'

    class Niveau(models.IntegerChoices):
        MINEUR       = 1, 'Niveau 1 — mineur'
        MODERE       = 2, 'Niveau 2 — modéré'
        GRAVE        = 3, 'Niveau 3 — grave'
        TRES_GRAVE   = 4, 'Niveau 4 — très grave'
        TOLERANCE_ZERO = 5, 'Niveau 5 — tolérance zéro'

    numero            = models.CharField(max_length=20, unique=True)
    code_hache        = models.CharField(max_length=128)
    categorie         = models.CharField(max_length=20, choices=Categorie.choices)
    faits             = models.TextField()
    lieu              = models.CharField(max_length=200, blank=True)
    date_faits        = models.DateField(null=True, blank=True)
    personnes_visees  = models.TextField(blank=True)  # telles que le lanceur les nomme
    anonyme           = models.BooleanField(default=True)
    nom               = models.CharField(max_length=200, blank=True)
    contact           = models.CharField(max_length=200, blank=True)
    statut            = models.CharField(max_length=10, choices=Statut.choices, default=Statut.RECUE)
    date_reception    = models.DateField(auto_now_add=True)
    date_accuse       = models.DateField(null=True, blank=True)
    recevable         = models.BooleanField(null=True, blank=True)
    date_recevabilite = models.DateField(null=True, blank=True)
    motif_recevabilite = models.TextField(blank=True)
    mesures_conservatoires = models.TextField(blank=True)
    conclusions       = models.TextField(blank=True)
    niveau            = models.PositiveSmallIntegerField(choices=Niveau.choices, null=True, blank=True)
    sanction          = models.TextField(blank=True)
    date_conclusions  = models.DateField(null=True, blank=True)
    reponse           = models.TextField(blank=True)  # droit de réponse du mis en cause
    decision          = models.TextField(blank=True)
    date_decision     = models.DateField(null=True, blank=True)
    recours           = models.TextField(blank=True)
    date_recours      = models.DateField(null=True, blank=True)
    issue_recours     = models.TextField(blank=True)
    date_cloture      = models.DateField(null=True, blank=True)
    mis_en_cause      = models.ManyToManyField(COMPTE, blank=True, related_name='alertes_visant')

    class Meta:
        ordering = ['-numero']

    def __str__(self):
        return self.numero


class Message(models.Model):
    alerte = models.ForeignKey(Alerte, on_delete=models.CASCADE, related_name='messages')
    auteur = models.ForeignKey(COMPTE, on_delete=models.SET_NULL, null=True, blank=True, related_name='+')  # vide : le lanceur
    texte  = models.TextField()
    date   = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['date', 'id']


class Piece(models.Model):
    alerte      = models.ForeignKey(Alerte, on_delete=models.CASCADE, related_name='pieces')
    fichier     = models.FileField(upload_to='pieces/', storage=stockage_prive)
    libelle     = models.CharField(max_length=200, blank=True)
    deposee_par = models.ForeignKey(COMPTE, on_delete=models.SET_NULL, null=True, blank=True, related_name='+')  # vide : le lanceur
    date        = models.DateTimeField(auto_now_add=True)


class Audition(models.Model):

    class Qualite(models.TextChoices):
        TEMOIN       = 'temoin',       'Témoin'
        MIS_EN_CAUSE = 'mis_en_cause', 'Personne mise en cause'
        LANCEUR      = 'lanceur',      "Lanceur d'alerte"
        AUTRE        = 'autre',        'Autre'

    alerte       = models.ForeignKey(Alerte, on_delete=models.CASCADE, related_name='auditions')
    date         = models.DateField()
    personne     = models.CharField(max_length=200)
    qualite      = models.CharField(max_length=15, choices=Qualite.choices)
    compte_rendu = models.TextField()
    auteur       = models.ForeignKey(COMPTE, on_delete=models.SET_NULL, null=True, blank=True, related_name='+')

    class Meta:
        ordering = ['date', 'id']


class Acces(models.Model):
    """Journal d'accès aux alertes (M21-02)."""
    alerte = models.ForeignKey(Alerte, on_delete=models.CASCADE, related_name='acces')
    compte = models.ForeignKey(COMPTE, on_delete=models.SET_NULL, null=True, related_name='+')
    action = models.CharField(max_length=100)
    date   = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-date', '-id']


class Declaration(models.Model):
    """Déclaration d'intérêts (M21-05) : annuelle, ou ponctuelle sur un objet dont le déclarant est alors écarté."""

    class Type(models.TextChoices):
        ANNUELLE   = 'annuelle',   'Annuelle'
        PONCTUELLE = 'ponctuelle', 'Ponctuelle'

    type        = models.CharField(max_length=10, choices=Type.choices)
    compte      = models.ForeignKey(COMPTE, on_delete=models.CASCADE, null=True, blank=True, related_name='declarations_conflit')
    mandat      = models.ForeignKey('gouvernance.Mandat', on_delete=models.CASCADE, null=True, blank=True, related_name='declarations_conflit')
    annee       = models.PositiveSmallIntegerField()
    aucun       = models.BooleanField(default=False)  # annuelle : « aucun conflit »
    interets    = models.TextField(blank=True)  # annuelle : intérêts déclarés ; ponctuelle : nature du lien
    resolution  = models.ForeignKey('gouvernance.Resolution', on_delete=models.CASCADE, null=True, blank=True, related_name='conflits')
    fournisseur = models.ForeignKey('decaissements.Fournisseur', on_delete=models.CASCADE, null=True, blank=True, related_name='conflits')
    intervenant = models.ForeignKey('consultants.Intervenant', on_delete=models.CASCADE, null=True, blank=True, related_name='conflits')
    date        = models.DateField(auto_now_add=True)
    saisie_par  = models.ForeignKey(COMPTE, on_delete=models.SET_NULL, null=True, blank=True, related_name='+')

    class Meta:
        ordering = ['-date', '-id']


class Signature(models.Model):
    """Signature annuelle du code éthique ou de la politique PEAS (M21-06)."""

    class Document(models.TextChoices):
        CODE = 'code', 'Code éthique'
        PEAS = 'peas', 'Politique PEAS'

    compte   = models.ForeignKey(COMPTE, on_delete=models.CASCADE, related_name='signatures_ethique')
    annee    = models.PositiveSmallIntegerField()
    document = models.CharField(max_length=4, choices=Document.choices)
    date     = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = [('compte', 'annee', 'document')]


class Formation(models.Model):
    """Formation suivie, notée à la main (M21-07)."""

    class Theme(models.TextChoices):
        PEAS       = 'peas',       'Protection contre l\'exploitation et les abus sexuels'
        ETHIQUE    = 'ethique',    'Éthique et déontologie'
        CORRUPTION = 'corruption', 'Lutte contre la fraude et la corruption'
        AUTRE      = 'autre',      'Autre'

    compte     = models.ForeignKey(COMPTE, on_delete=models.CASCADE, related_name='formations_ethique')
    theme      = models.CharField(max_length=12, choices=Theme.choices)
    intitule   = models.CharField(max_length=200)
    date       = models.DateField()
    organisme  = models.CharField(max_length=200, blank=True)
    saisie_par = models.ForeignKey(COMPTE, on_delete=models.SET_NULL, null=True, blank=True, related_name='+')

    class Meta:
        ordering = ['-date', '-id']
