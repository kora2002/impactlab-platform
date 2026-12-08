"""Logistique, missions, courrier et archives (IMPACT'LAB 360, module M19)."""
from django.conf import settings
from django.core.files.storage import FileSystemStorage
from django.db import models

COMPTE = settings.AUTH_USER_MODEL


def stockage_prive():
    """Courriers numérisés, archives et visas hors du dossier media public : ils ne sortent que par les vues protégées."""
    return FileSystemStorage(location=settings.BASE_DIR / 'prive' / 'logistique')


# ─── Courrier et visites (M19-01, M19-02) ─────────────────────────────────────

class Courrier(models.Model):
    """Courrier ou courriel arrivé ou parti, numéroté dans l'ordre chronologique de l'année (M19-01)."""

    class Sens(models.TextChoices):
        ARRIVEE = 'arrivee', 'Arrivée'
        DEPART  = 'depart',  'Départ'

    class Canal(models.TextChoices):
        COURRIER = 'courrier', 'Courrier papier'
        COURRIEL = 'courriel', 'Courriel'
        PORTEUR  = 'porteur',  'Dépôt par porteur'

    class Statut(models.TextChoices):
        ENREGISTRE = 'enregistre', 'Enregistré'
        IMPUTE     = 'impute',     'Imputé'
        TRAITE     = 'traite',     'Traité'

    numero         = models.CharField(max_length=20, unique=True)  # CA-AAAA-NNN (arrivée) ou CD-AAAA-NNN (départ)
    sens           = models.CharField(max_length=7, choices=Sens.choices)
    canal          = models.CharField(max_length=8, choices=Canal.choices, default=Canal.COURRIER)
    date           = models.DateField()  # réception ou envoi
    correspondant  = models.CharField(max_length=200)  # expéditeur ou destinataire
    objet          = models.CharField(max_length=300)
    reference      = models.CharField(max_length=100, blank=True)  # référence portée par la lettre
    fichier        = models.FileField(upload_to='courrier/', storage=stockage_prive, blank=True)  # numérisation
    en_reponse_a   = models.ForeignKey('self', on_delete=models.SET_NULL, null=True, blank=True, related_name='reponses')
    statut         = models.CharField(max_length=10, choices=Statut.choices, default=Statut.ENREGISTRE)
    impute_a       = models.ForeignKey(COMPTE, on_delete=models.SET_NULL, null=True, blank=True, related_name='courriers_imputes')
    instructions   = models.TextField(blank=True)
    echeance       = models.DateField(null=True, blank=True)  # réponse attendue
    impute_le      = models.DateField(null=True, blank=True)
    suite          = models.TextField(blank=True)  # suite donnée
    traite_le      = models.DateField(null=True, blank=True)
    traite_par     = models.ForeignKey(COMPTE, on_delete=models.SET_NULL, null=True, blank=True, related_name='+')
    enregistre_par = models.ForeignKey(COMPTE, on_delete=models.SET_NULL, null=True, blank=True, related_name='+')
    cree_le        = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-id']

    def __str__(self):
        return f"{self.numero} {self.objet}"


class Visite(models.Model):
    """Visite ou appel important (M19-02)."""

    class Type(models.TextChoices):
        VISITE = 'visite', 'Visite'
        APPEL  = 'appel',  'Appel'

    type         = models.CharField(max_length=6, choices=Type.choices, default=Type.VISITE)
    date         = models.DateTimeField()
    personne     = models.CharField(max_length=200)
    organisme    = models.CharField(max_length=200, blank=True)
    contact      = models.CharField(max_length=200, blank=True)
    objet        = models.CharField(max_length=300)
    personne_vue = models.CharField(max_length=200, blank=True)  # personne rencontrée ou demandée
    suite        = models.TextField(blank=True)
    saisi_par    = models.ForeignKey(COMPTE, on_delete=models.SET_NULL, null=True, blank=True, related_name='+')

    class Meta:
        ordering = ['-date', '-id']


# ─── Archives (M19-03) ────────────────────────────────────────────────────────

class Rubrique(models.Model):
    """Rubrique du plan de classement, avec sa durée de conservation et son sort final."""

    class Sort(models.TextChoices):
        DETRUIRE  = 'detruire',  'Destruction'
        CONSERVER = 'conserver', 'Conservation définitive'

    code       = models.CharField(max_length=20, unique=True)  # 1, 1.2, 1.2.3 : le code donne la place dans le plan
    intitule   = models.CharField(max_length=200)
    duree      = models.PositiveSmallIntegerField(default=10)  # années de conservation après la date du document
    sort_final = models.CharField(max_length=9, choices=Sort.choices, default=Sort.DETRUIRE)

    class Meta:
        ordering = ['code']

    def __str__(self):
        return f"{self.code} {self.intitule}"


class Archive(models.Model):
    """Document archivé : métadonnées, niveau d'accès et versions successives."""

    class Acces(models.TextChoices):
        INTERNE      = 'interne',      'Tout le personnel'
        RESTREINT    = 'restreint',    'Encadrement'
        CONFIDENTIEL = 'confidentiel', 'Direction et déposant'

    rubrique      = models.ForeignKey(Rubrique, on_delete=models.PROTECT, related_name='archives')
    titre         = models.CharField(max_length=300)
    reference     = models.CharField(max_length=100, blank=True)
    date_document = models.DateField()
    auteur        = models.CharField(max_length=200, blank=True)  # service ou organisme émetteur
    mots_cles     = models.CharField(max_length=300, blank=True)
    description   = models.TextField(blank=True)
    acces         = models.CharField(max_length=12, choices=Acces.choices, default=Acces.INTERNE)
    texte         = models.TextField(blank=True)  # texte extrait de la dernière version, pour la recherche plein texte
    depose_par    = models.ForeignKey(COMPTE, on_delete=models.SET_NULL, null=True, blank=True, related_name='+')
    cree_le       = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-date_document', '-id']


class Version(models.Model):
    archive     = models.ForeignKey(Archive, on_delete=models.CASCADE, related_name='versions')
    numero      = models.PositiveSmallIntegerField()
    fichier     = models.FileField(upload_to='archives/', storage=stockage_prive)
    commentaire = models.CharField(max_length=300, blank=True)
    deposee_par = models.ForeignKey(COMPTE, on_delete=models.SET_NULL, null=True, blank=True, related_name='+')
    date        = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-numero']
        unique_together = [('archive', 'numero')]


# ─── Missions (M19-06) : la demande, l'avance et la régularisation restent dans apps.comptabilite ─────

class Bareme(models.Model):
    """Barème des frais de mission par zone, modifiable par la Direction et les Finances."""
    zone             = models.CharField(max_length=100, unique=True)
    indemnite_jour   = models.PositiveIntegerField()  # repas et faux frais, par jour de mission
    hebergement_nuit = models.PositiveIntegerField()

    class Meta:
        ordering = ['zone']


class FraisMission(models.Model):
    """Frais au barème, ordre de mission et visa de la structure d'accueil d'une mission de la comptabilité."""
    mission           = models.OneToOneField('comptabilite.Mission', on_delete=models.CASCADE, related_name='frais')
    zone              = models.CharField(max_length=100)  # taux copiés au calcul : réviser le barème ne change pas le passé
    indemnite_jour    = models.PositiveIntegerField()
    hebergement_nuit  = models.PositiveIntegerField()
    transport         = models.PositiveBigIntegerField(default=0)
    autres_frais      = models.PositiveBigIntegerField(default=0)
    structure_accueil = models.CharField(max_length=200, blank=True)
    visa_nom          = models.CharField(max_length=200, blank=True)  # signataire de la structure d'accueil
    visa_date         = models.DateField(null=True, blank=True)
    visa_observations = models.TextField(blank=True)
    visa_fichier      = models.FileField(upload_to='visas/', storage=stockage_prive, blank=True)
    visa_par          = models.ForeignKey(COMPTE, on_delete=models.SET_NULL, null=True, blank=True, related_name='+')


# ─── Stocks et immobilisations (M19-04, M19-05) ───────────────────────────────

class Article(models.Model):
    """Fiche de stock : le solde se calcule sur les mouvements."""
    designation = models.CharField(max_length=200, unique=True)
    unite       = models.CharField(max_length=30, default='unité')
    seuil       = models.PositiveIntegerField(default=0)  # alerte quand le solde descend à ce niveau

    class Meta:
        ordering = ['designation']


class Mouvement(models.Model):

    class Sens(models.TextChoices):
        ENTREE = 'entree', 'Entrée'
        SORTIE = 'sortie', 'Sortie'

    article  = models.ForeignKey(Article, on_delete=models.PROTECT, related_name='mouvements')
    sens     = models.CharField(max_length=6, choices=Sens.choices)
    quantite = models.PositiveIntegerField()
    date     = models.DateField()
    numero   = models.CharField(max_length=20, blank=True)  # BS-AAAA-NNN : bon de sortie
    tiers    = models.CharField(max_length=200, blank=True)  # fournisseur ou bénéficiaire
    motif    = models.CharField(max_length=300, blank=True)
    auteur   = models.ForeignKey(COMPTE, on_delete=models.SET_NULL, null=True, blank=True, related_name='+')

    class Meta:
        ordering = ['-date', '-id']


class Immobilisation(models.Model):
    """Bien durable du registre, codifié et affecté à une personne et à un site."""

    class Categorie(models.TextChoices):
        INFORMATIQUE = 'informatique', 'Matériel informatique'
        MOBILIER     = 'mobilier',     'Mobilier'
        VEHICULE     = 'vehicule',     'Véhicule'
        MATERIEL     = 'materiel',     'Matériel et équipement'
        AUTRE        = 'autre',        'Autre'

    class Sortie(models.TextChoices):
        CESSION = 'cession', 'Cession'
        REBUT   = 'rebut',   'Mise au rebut'
        PERTE   = 'perte',   'Perte ou vol'

    code             = models.CharField(max_length=20, unique=True)  # IM-AAAA-NNN
    designation      = models.CharField(max_length=200)
    categorie        = models.CharField(max_length=12, choices=Categorie.choices, default=Categorie.INFORMATIQUE)
    numero_serie     = models.CharField(max_length=100, blank=True)
    date_acquisition = models.DateField()
    valeur           = models.PositiveBigIntegerField(default=0)  # FCFA
    site             = models.CharField(max_length=100, default='Siège')
    affecte_a        = models.ForeignKey(COMPTE, on_delete=models.SET_NULL, null=True, blank=True, related_name='immobilisations')
    sortie           = models.CharField(max_length=7, choices=Sortie.choices, blank=True)
    date_sortie      = models.DateField(null=True, blank=True)
    note             = models.CharField(max_length=300, blank=True)

    class Meta:
        ordering = ['code']


# ─── Parc automobile, salles et équipements (M19-07) ──────────────────────────

class Ressource(models.Model):

    class Type(models.TextChoices):
        VEHICULE   = 'vehicule',   'Véhicule'
        SALLE      = 'salle',      'Salle'
        EQUIPEMENT = 'equipement', 'Équipement'

    nom         = models.CharField(max_length=200, unique=True)
    type        = models.CharField(max_length=10, choices=Type.choices)
    description = models.CharField(max_length=300, blank=True)
    active      = models.BooleanField(default=True)

    class Meta:
        ordering = ['type', 'nom']


class Reservation(models.Model):
    ressource = models.ForeignKey(Ressource, on_delete=models.CASCADE, related_name='reservations')
    debut     = models.DateTimeField()
    fin       = models.DateTimeField()
    objet     = models.CharField(max_length=300)
    demandeur = models.ForeignKey(COMPTE, on_delete=models.CASCADE, related_name='reservations')

    class Meta:
        ordering = ['debut']
