from django.conf import settings
from django.core.exceptions import PermissionDenied
from django.core.serializers.json import DjangoJSONEncoder
from django.db import models

from apps.decaissements.models import numero_suivant
from apps.users.models import Utilisateur

# Référentiel des procédures et moteur de workflows d'IMPACT'LAB 360 (bloc E, module M20) : manuel versionné par note,
# circuits paramétrables, demandes génériques signées par empreinte, modèles de documents et journal d'audit.
# Règles métier dans regles.py ; intergiciel du journal dans journal.py.

COMPTE = dict(to=settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True)
ROLES = Utilisateur.Role.choices


class Note(models.Model):
    """Note numérotée du PCA ou de la DE qui modifie le manuel (manuel I.2)."""

    class Auteur(models.TextChoices):
        PCA = 'pca', "Présidence du Conseil d'administration (PCA)"
        DE  = 'de',  'Direction exécutive (DE)'

    numero     = models.CharField(max_length=50, unique=True)  # numéro porté par la note signée
    auteur     = models.CharField(max_length=3, choices=Auteur.choices)
    objet      = models.CharField(max_length=250)
    date       = models.DateField()
    fichier    = models.FileField(upload_to='workflows/notes/', blank=True)
    saisie_par = models.ForeignKey(**COMPTE, related_name='+')

    class Meta:
        ordering = ['-date', '-id']

    def __str__(self):
        return self.numero


class Modele(models.Model):
    """Modèle de document (annexes du manuel) ; les champs à remplir s'écrivent {{nom}} dans le corps (M20-07)."""
    code   = models.SlugField(max_length=30, unique=True)
    titre  = models.CharField(max_length=200)
    annexe = models.CharField(max_length=50, blank=True)  # annexe du manuel d'où vient le modèle
    corps  = models.TextField()

    class Meta:
        ordering = ['titre']

    def __str__(self):
        return self.titre


class Procedure(models.Model):
    """Une version d'une procédure du manuel (M20-01, M20-06). Une version publiée ne change plus : une nouvelle version,
    appuyée sur une note, la remplace à sa date d'effet, et chaque demande garde la version en vigueur à sa date."""
    code        = models.SlugField(max_length=30)  # commun à toutes les versions ; repris par <AideProcedure code="…" />
    version     = models.PositiveSmallIntegerField(default=1)
    titre       = models.CharField(max_length=200)
    rubrique    = models.CharField(max_length=50, blank=True)  # chapitre du manuel, par exemple VIII.1
    objet       = models.TextField(blank=True)
    champ       = models.TextField(blank=True)  # champ d'application
    regles      = models.TextField(blank=True)
    acteurs     = models.TextField(blank=True)
    documents   = models.TextField(blank=True)
    modeles     = models.ManyToManyField(Modele, blank=True, related_name='procedures')
    note        = models.ForeignKey(Note, on_delete=models.PROTECT, null=True, blank=True, related_name='procedures')
    date_effet  = models.DateField()
    publiee_par = models.ForeignKey(**COMPTE, related_name='+')
    publiee_le  = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['code', '-version']
        constraints = [models.UniqueConstraint(fields=['code', 'version'], name='procedure_code_version')]

    def __str__(self):
        return f"{self.titre} (v{self.version})"


class Circuit(models.Model):
    """Définition d'un circuit de validation (M20-02, M20-03). Un circuit déjà exécuté par un module (module renseigné)
    est décrit ici pour la bibliothèque ; ses dossiers passent par l'écran de ce module, pas par le moteur."""
    code      = models.SlugField(max_length=30, unique=True)
    libelle   = models.CharField(max_length=200)
    source    = models.CharField(max_length=100, blank=True)  # texte de référence : Manuel VIII.1, Statuts art. 26…
    condition = models.CharField(max_length=200, blank=True)  # seuil ou condition en clair (§ 10 du cahier des charges)
    procedure = models.SlugField(max_length=30, blank=True)   # code de la procédure du manuel qui le régit
    module    = models.CharField(max_length=100, blank=True)  # module qui l'exécute déjà, par exemple « Finances › Réquisitions »
    lien      = models.CharField(max_length=100, blank=True)  # écran de ce module
    actif     = models.BooleanField(default=True)

    class Meta:
        ordering = ['libelle']

    def __str__(self):
        return self.libelle


class Etape(models.Model):
    circuit       = models.ForeignKey(Circuit, on_delete=models.CASCADE, related_name='etapes')
    ordre         = models.PositiveSmallIntegerField(default=1)
    libelle       = models.CharField(max_length=200)
    role          = models.CharField(max_length=20, choices=ROLES)
    seuil         = models.PositiveBigIntegerField(null=True, blank=True)  # FCFA : étape requise seulement au-delà
    delai         = models.PositiveSmallIntegerField(default=3)  # jours ouvrés
    role_escalade = models.CharField(max_length=20, choices=ROLES, default=Utilisateur.Role.DIRECTION)

    class Meta:
        ordering = ['ordre', 'id']


class Delegation(models.Model):
    """Délégation ou intérim daté : le remplaçant agit pour le titulaire, aux étapes du rôle du titulaire."""

    class Nature(models.TextChoices):
        DELEGATION = 'delegation', 'Délégation de signature'
        INTERIM    = 'interim',    'Intérim'

    nature     = models.CharField(max_length=10, choices=Nature.choices, default=Nature.DELEGATION)
    titulaire  = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='delegations_donnees')
    remplacant = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='delegations_recues')
    debut      = models.DateField()
    fin        = models.DateField()
    motif      = models.CharField(max_length=250, blank=True)
    creee_par  = models.ForeignKey(**COMPTE, related_name='+')

    class Meta:
        ordering = ['-debut', '-id']


class Demande(models.Model):
    """Dossier générique qui suit un circuit du moteur."""

    class Statut(models.TextChoices):
        EN_COURS  = 'en_cours',  'En cours'
        APPROUVEE = 'approuvee', 'Approuvée'
        REJETEE   = 'rejetee',   'Rejetée'

    reference   = models.CharField(max_length=20, unique=True, blank=True)  # DEM-AAAA-NNN, posée par save()
    circuit     = models.ForeignKey(Circuit, on_delete=models.PROTECT, related_name='demandes')
    procedure   = models.ForeignKey(Procedure, on_delete=models.PROTECT, null=True, blank=True, related_name='demandes')
    objet       = models.CharField(max_length=250)
    montant     = models.PositiveBigIntegerField(default=0)  # FCFA
    description = models.TextField(blank=True)
    demandeur   = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='demandes_circuit')
    statut      = models.CharField(max_length=10, choices=Statut.choices, default=Statut.EN_COURS)
    created_at  = models.DateTimeField(auto_now_add=True)
    cloturee_le = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['-created_at', '-id']

    def __str__(self):
        return self.reference

    def save(self, *args, **kwargs):
        if not self.reference:
            self.reference = numero_suivant(Demande, 'reference', 'DEM')
        super().save(*args, **kwargs)


class Validation(models.Model):
    """Étape d'une demande, copiée du circuit à la création : modifier le circuit ne touche pas les demandes en cours.
    La décision est signée par une empreinte SHA-256 du contenu validé (M20-04)."""

    class Decision(models.TextChoices):
        ATTENTE   = 'attente',   'En attente'
        APPROUVEE = 'approuvee', 'Approuvée'
        REJETEE   = 'rejetee',   'Rejetée'

    demande        = models.ForeignKey(Demande, on_delete=models.CASCADE, related_name='validations')
    ordre          = models.PositiveSmallIntegerField()
    libelle        = models.CharField(max_length=200)
    role           = models.CharField(max_length=20, choices=ROLES)
    delai          = models.PositiveSmallIntegerField(default=3)
    role_escalade  = models.CharField(max_length=20, choices=ROLES, default=Utilisateur.Role.DIRECTION)
    debut          = models.DateTimeField(null=True, blank=True)  # l'étape devient la sienne
    decision       = models.CharField(max_length=10, choices=Decision.choices, default=Decision.ATTENTE)
    auteur         = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True, related_name='+')
    pour_compte_de = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True, related_name='+')
    date           = models.DateTimeField(null=True, blank=True)
    commentaire    = models.TextField(blank=True)
    empreinte      = models.CharField(max_length=64, blank=True)
    escalade_le    = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['ordre']


class JournalQuerySet(models.QuerySet):
    """Ferme aussi les requêtes de masse (update, delete) ; le SET NULL d'un compte supprimé passe par le gestionnaire de base."""

    def update(self, **kwargs):
        raise PermissionDenied("Le journal d'audit ne se modifie pas.")

    def delete(self):
        raise PermissionDenied("Le journal d'audit ne se supprime pas.")


class Journal(models.Model):
    """Journal d'audit (M20-05) : une ligne par requête d'écriture d'un compte connecté. Ni modification ni suppression."""
    objects = JournalQuerySet.as_manager()

    date       = models.DateTimeField(auto_now_add=True, db_index=True)
    compte     = models.ForeignKey(**COMPTE, related_name='+')
    compte_nom = models.CharField(max_length=150)  # identifiant au moment de l'action
    methode    = models.CharField(max_length=10)
    chemin     = models.CharField(max_length=255)
    statut     = models.PositiveSmallIntegerField()
    ip         = models.CharField(max_length=45, blank=True)  # texte : une adresse mal formée ne doit pas faire échouer la requête
    navigateur = models.CharField(max_length=255, blank=True)
    objet      = models.CharField(max_length=200, blank=True)
    avant      = models.JSONField(null=True, blank=True, encoder=DjangoJSONEncoder)
    apres      = models.JSONField(null=True, blank=True, encoder=DjangoJSONEncoder)

    class Meta:
        ordering = ['-date', '-id']

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise PermissionDenied("Le journal d'audit ne se modifie pas.")
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise PermissionDenied("Le journal d'audit ne se supprime pas.")
