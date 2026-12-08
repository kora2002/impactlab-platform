from django.conf import settings
from django.db import models

# Portail et intégrations aux plateformes Impact'Lab (IMPACT'LAB 360, module M24) : applications clientes et leurs clés
# d'API, webhooks signés, registre partagé des bénéficiaires (identifiants, consentement, fusions), comptes du portail
# extranet et paiements en ligne simulés. Les règles vivent dans regles.py.

COMPTE = dict(to=settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='+')

# Objets lus par les plateformes (portées des clés) et exportés en CSV ou JSON
PORTEES = (('beneficiaires', 'Bénéficiaires'), ('membres', 'Membres'), ('projets', 'Projets'), ('dons', 'Dons'))
EVENEMENTS = (
    ('beneficiaire.cree', 'Bénéficiaire créé'),
    ('beneficiaires.importes', 'Bénéficiaires importés'),
    ('beneficiaire.fusionne', 'Bénéficiaires fusionnés'),
    ('don.cree', 'Don enregistré'),
    ('cotisation.payee', 'Cotisation ou adhésion payée'),
    ('paiement.confirme', 'Paiement en ligne confirmé'),
)


class Application(models.Model):
    """Plateforme de l'écosystème qui lit l'API avec sa clé (M24-01) ; la clé n'est gardée que hachée."""

    class Plateforme(models.TextChoices):
        SITE       = 'site',       'Site web impactlab-cilis.org'
        ACADEMY    = 'academy',    "Impact'Lab Academy"
        INCUBATION = 'incubation', "Plateforme d'incubation (IGBS, SAGEO)"
        ASSO_PRO   = 'asso_pro',   'ASSO-PRO'
        BLEBLE     = 'bleble',     'Blêblê'
        COLLECTE   = 'collecte',   'Outils de collecte (KoboToolbox, ODK)'
        AUTRE      = 'autre',      'Autre'

    nom         = models.CharField(max_length=150)
    plateforme  = models.CharField(max_length=12, choices=Plateforme.choices)
    prefixe     = models.CharField(max_length=12)  # début de la clé, pour la reconnaître sans la montrer
    cle_hachee  = models.CharField(max_length=64, unique=True)
    portees     = models.JSONField(default=list)  # lecture seule, parmi PORTEES
    cree_par    = models.ForeignKey(**COMPTE)
    cree_le     = models.DateTimeField(auto_now_add=True)
    utilise_le  = models.DateTimeField(null=True, blank=True)
    revoquee_le = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['-cree_le', '-id']


class Abonnement(models.Model):
    """Webhook : adresse appelée à chaque événement choisi, corps signé en HMAC-SHA256 avec le secret (M24-02)."""
    nom        = models.CharField(max_length=150)
    url        = models.URLField(max_length=500)
    evenements = models.JSONField(default=list)  # parmi EVENEMENTS
    secret     = models.CharField(max_length=64)  # gardé en clair : il sert à signer chaque envoi
    actif      = models.BooleanField(default=True)
    cree_par   = models.ForeignKey(**COMPTE)
    cree_le    = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['nom', 'id']


class Envoi(models.Model):
    """Journal des appels d'un webhook."""
    abonnement = models.ForeignKey(Abonnement, on_delete=models.CASCADE, related_name='envois')
    evenement  = models.CharField(max_length=40)
    corps      = models.TextField()
    code_http  = models.PositiveSmallIntegerField(null=True, blank=True)
    reussi     = models.BooleanField(default=False)
    erreur     = models.CharField(max_length=300, blank=True)
    date       = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-date', '-id']


class Identifiant(models.Model):
    """Identifiant d'un bénéficiaire (pièce d'identité, numéro d'une plateforme) ; sert au dédoublonnage (M24-03)."""
    beneficiaire = models.ForeignKey('beneficiaires.Beneficiaire', on_delete=models.CASCADE, related_name='identifiants')
    nature       = models.CharField(max_length=60, default="Pièce d'identité")
    valeur       = models.CharField(max_length=64, db_index=True)

    class Meta:
        ordering = ['id']


class Consentement(models.Model):
    """Trace du consentement au partage des données dans l'écosystème Impact'Lab ; le dernier enregistré fait foi."""

    class Source(models.TextChoices):
        PAPIER   = 'papier',   'Formulaire papier signé'
        EN_LIGNE = 'en_ligne', 'Formulaire en ligne'
        ORAL     = 'oral',     'Accord oral recueilli par un agent'
        IMPORT   = 'import',   'Import de fichier'

    beneficiaire = models.ForeignKey('beneficiaires.Beneficiaire', on_delete=models.CASCADE, related_name='consentements')
    accorde      = models.BooleanField()
    source       = models.CharField(max_length=10, choices=Source.choices)
    saisi_par    = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True, related_name='+')
    date         = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-date', '-id']


class Fusion(models.Model):
    """Fusion de deux fiches par la Direction : la fiche gardée et la copie de la fiche supprimée."""
    principal = models.ForeignKey('beneficiaires.Beneficiaire', on_delete=models.CASCADE, related_name='fusions')
    doublon   = models.JSONField()  # champs de la fiche supprimée, dont son ancien numéro
    par       = models.ForeignKey(**COMPTE)
    date      = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-date', '-id']


class ComptePortail(models.Model):
    """Compte extranet relié à une fiche : il ne voit que ses propres données, en lecture (M24-04)."""

    class Espace(models.TextChoices):
        MEMBRE     = 'membre',     'Espace membre'
        BENEVOLE   = 'benevole',   'Espace bénévole'
        CONSULTANT = 'consultant', 'Espace consultant'
        PARTENAIRE = 'partenaire', 'Espace bailleur ou partenaire'
        DONATEUR   = 'donateur',   'Espace donateur'

    utilisateur = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='compte_portail')
    espace      = models.CharField(max_length=10, choices=Espace.choices)
    fiche       = models.PositiveBigIntegerField()  # numéro de la fiche dans le registre de l'espace (regles.FICHES)
    cree_par    = models.ForeignKey(**COMPTE)
    cree_le     = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['espace', 'id']
        constraints = [models.UniqueConstraint(fields=['espace', 'fiche'], name='portail_un_compte_par_fiche')]


class PaiementEnLigne(models.Model):
    """Paiement Mobile Money (M24-05) : intention avec référence, puis retour de l'opérateur, simulé tant que
    l'agrégateur de paiement n'est pas branché."""

    class Objet(models.TextChoices):
        COTISATION = 'cotisation', 'Cotisation annuelle'
        DON        = 'don',        'Don'

    class Operateur(models.TextChoices):
        ORANGE = 'orange', 'Orange Money'
        MTN    = 'mtn',    'MTN MoMo'
        MOOV   = 'moov',   'Moov Money'
        WAVE   = 'wave',   'Wave'

    class Statut(models.TextChoices):
        ATTENTE  = 'en_attente', 'En attente de confirmation'
        CONFIRME = 'confirme',   'Confirmé'
        ECHOUE   = 'echoue',     'Échoué'

    reference           = models.CharField(max_length=20, unique=True)  # PL-AAAA-NNN
    compte              = models.ForeignKey(ComptePortail, on_delete=models.PROTECT, related_name='paiements')
    objet               = models.CharField(max_length=10, choices=Objet.choices)
    operateur           = models.CharField(max_length=6, choices=Operateur.choices)
    telephone           = models.CharField(max_length=30)
    montant             = models.PositiveBigIntegerField()  # FCFA entiers
    annee               = models.PositiveIntegerField(null=True, blank=True)  # cotisation
    projet              = models.ForeignKey('projets.Projet', on_delete=models.PROTECT, null=True, blank=True, related_name='+')  # don orienté
    statut              = models.CharField(max_length=10, choices=Statut.choices, default=Statut.ATTENTE)
    reference_operateur = models.CharField(max_length=100, blank=True)
    cree_le             = models.DateTimeField(auto_now_add=True)
    confirme_le         = models.DateTimeField(null=True, blank=True)
    cotisation          = models.OneToOneField('membres.Paiement', on_delete=models.PROTECT, null=True, blank=True, related_name='paiement_en_ligne')
    don                 = models.OneToOneField('dons.Don', on_delete=models.PROTECT, null=True, blank=True, related_name='paiement_en_ligne')
    ligne_releve        = models.OneToOneField('comptabilite.LigneReleve', on_delete=models.SET_NULL, null=True, blank=True,
                                               related_name='paiement_en_ligne')

    class Meta:
        ordering = ['-cree_le', '-id']
