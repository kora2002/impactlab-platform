from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

# Gestion des risques d'IMPACT'LAB 360 (bloc F du cahier des charges, module M28) : registre, cotations datées,
# traitements, incidents, recommandations d'audit, politique et appétence. Les états se calculent dans calculs.py.

COTE = [MinValueValidator(1), MaxValueValidator(5)]  # échelle 1 à 5 du CDC, probabilité comme impact


class Categorie(models.Model):
    """Taxonomie des risques, modifiable par la Direction (préremplie par la migration 0002)."""
    code    = models.SlugField(max_length=30, unique=True)
    libelle = models.CharField(max_length=150)
    ordre   = models.PositiveSmallIntegerField(default=0)
    active  = models.BooleanField(default=True)

    class Meta:
        ordering = ['ordre', 'libelle']

    def __str__(self):
        return self.libelle


class Politique(models.Model):
    """Politique de gestion des risques approuvée par le CA ; la plus récente est en vigueur (M28-01)."""
    version          = models.CharField(max_length=30, unique=True)
    date_approbation = models.DateField()
    resolution       = models.ForeignKey('gouvernance.Resolution', on_delete=models.SET_NULL, null=True, blank=True,
                                         related_name='politiques_risques')
    texte            = models.TextField(blank=True)

    class Meta:
        ordering = ['-date_approbation', '-id']

    def __str__(self):
        return f"Politique {self.version}"


class SeuilAppetence(models.Model):
    """Score résiduel maximal toléré pour une catégorie dans une version de la politique."""
    politique = models.ForeignKey(Politique, on_delete=models.CASCADE, related_name='seuils')
    categorie = models.ForeignKey(Categorie, on_delete=models.CASCADE, related_name='seuils')
    score_max = models.PositiveSmallIntegerField(validators=[MinValueValidator(1), MaxValueValidator(25)])

    class Meta:
        unique_together = ['politique', 'categorie']


class Risque(models.Model):

    class Niveau(models.TextChoices):
        ORGANISATION = 'organisation', 'Organisation et stratégie'
        PROGRAMME    = 'programme',    'Programme'
        PROJET       = 'projet',       'Projet'
        PARTENAIRE   = 'partenaire',   'Partenaire'

    class Efficacite(models.TextChoices):
        EFFICACE     = 'efficace',     'Efficaces'
        PARTIELLE    = 'partielle',    'Partiellement efficaces'
        INSUFFISANTE = 'insuffisante', 'Insuffisants'

    class Strategie(models.TextChoices):
        EVITER     = 'eviter',     'Éviter'
        REDUIRE    = 'reduire',    'Réduire'
        TRANSFERER = 'transferer', 'Transférer ou partager'
        ACCEPTER   = 'accepter',   'Accepter'

    class Statut(models.TextChoices):
        ACTIF = 'actif', 'Actif'
        CLOS  = 'clos',  'Clos'

    intitule   = models.CharField(max_length=300)
    niveau     = models.CharField(max_length=20, choices=Niveau.choices, default=Niveau.ORGANISATION)
    programme  = models.ForeignKey('programmes.Programme', on_delete=models.SET_NULL, null=True, blank=True,
                                   related_name='risques')
    projet     = models.ForeignKey('projets.Projet', on_delete=models.CASCADE, null=True, blank=True,
                                   related_name='risques')
    bailleur   = models.ForeignKey('financements.Bailleur', on_delete=models.CASCADE, null=True, blank=True,
                                   related_name='risques')
    parent     = models.ForeignKey('self', on_delete=models.SET_NULL, null=True, blank=True, related_name='enfants')
    categorie  = models.ForeignKey(Categorie, on_delete=models.PROTECT, related_name='risques')

    cause         = models.TextField(blank=True)
    evenement     = models.TextField(blank=True)
    consequences  = models.TextField(blank=True)
    proprietaire  = models.ForeignKey('projets.Intervenant', on_delete=models.SET_NULL, null=True, blank=True,
                                      related_name='risques')
    controles     = models.TextField(blank=True)
    efficacite_controles = models.CharField(max_length=20, choices=Efficacite.choices, blank=True)
    strategie     = models.CharField(max_length=20, choices=Strategie.choices, default=Strategie.REDUIRE)
    probabilite_cible = models.PositiveSmallIntegerField(null=True, blank=True, validators=COTE)
    impact_cible      = models.PositiveSmallIntegerField(null=True, blank=True, validators=COTE)
    statut        = models.CharField(max_length=10, choices=Statut.choices, default=Statut.ACTIF)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['id']

    def __str__(self):
        return f"{self.reference} — {self.intitule}"

    @property
    def reference(self):
        return f"R-{self.pk:03d}"


class Evaluation(models.Model):
    """Cotation datée d'un risque ; on en ajoute une à chaque revue, sans écraser les précédentes."""
    risque = models.ForeignKey(Risque, on_delete=models.CASCADE, related_name='evaluations')
    date   = models.DateField()
    probabilite_inherente  = models.PositiveSmallIntegerField(validators=COTE)
    impact_inherent        = models.PositiveSmallIntegerField(validators=COTE)
    probabilite_residuelle = models.PositiveSmallIntegerField(validators=COTE)
    impact_residuel        = models.PositiveSmallIntegerField(validators=COTE)
    commentaire = models.TextField(blank=True)

    class Meta:
        ordering = ['date', 'id']


class ActionTraitement(models.Model):

    class Statut(models.TextChoices):
        A_FAIRE    = 'a_faire',    'À faire'
        EN_COURS   = 'en_cours',   'En cours'
        FAITE      = 'faite',      'Faite'
        ABANDONNEE = 'abandonnee', 'Abandonnée'

    risque      = models.ForeignKey(Risque, on_delete=models.CASCADE, related_name='actions')
    libelle     = models.CharField(max_length=300)
    responsable = models.ForeignKey('projets.Intervenant', on_delete=models.SET_NULL, null=True, blank=True,
                                    related_name='actions_risques')
    echeance    = models.DateField(null=True, blank=True)
    cout        = models.PositiveBigIntegerField(default=0)  # en FCFA entiers
    statut      = models.CharField(max_length=20, choices=Statut.choices, default=Statut.A_FAIRE)

    class Meta:
        ordering = [models.F('echeance').asc(nulls_last=True), 'id']


class Incident(models.Model):
    """Incident ou quasi-incident (M28-08)."""

    class Type(models.TextChoices):
        PERTE      = 'perte',      'Perte'
        FRAUDE     = 'fraude',     'Fraude'
        SECURITE   = 'securite',   'Sécurité'
        DONNEES    = 'donnees',    'Données'
        PROTECTION = 'protection', 'Protection'
        AUTRE      = 'autre',      'Autre'

    class Statut(models.TextChoices):
        DECLARE = 'declare', 'Déclaré'
        ANALYSE = 'analyse', 'Analysé'
        CLOS    = 'clos',    'Clos'

    date           = models.DateField()
    titre          = models.CharField(max_length=300)
    type           = models.CharField(max_length=20, choices=Type.choices, default=Type.AUTRE)
    quasi_incident = models.BooleanField(default=False)
    description    = models.TextField(blank=True)
    projet         = models.ForeignKey('projets.Projet', on_delete=models.SET_NULL, null=True, blank=True,
                                       related_name='incidents')
    risque         = models.ForeignKey(Risque, on_delete=models.SET_NULL, null=True, blank=True, related_name='incidents')
    perte          = models.PositiveBigIntegerField(default=0)  # en FCFA entiers
    causes         = models.TextField(blank=True)
    mesures        = models.TextField(blank=True)
    lecons         = models.TextField(blank=True)
    statut         = models.CharField(max_length=20, choices=Statut.choices, default=Statut.DECLARE)

    class Meta:
        ordering = ['-date', '-id']


class Recommandation(models.Model):
    """Recommandation d'audit suivie jusqu'à sa mise en œuvre (M28-12)."""

    class Source(models.TextChoices):
        COMMISSAIRE      = 'commissaire',      'Commissaire aux comptes'
        BAILLEUR         = 'bailleur',         "Audit d'un bailleur"
        CONTROLE_INTERNE = 'controle_interne', 'Contrôle interne'
        AUTRE            = 'autre',            'Autre'

    class Statut(models.TextChoices):
        A_LANCER       = 'a_lancer',       'À lancer'
        EN_COURS       = 'en_cours',       'En cours'
        MISE_EN_OEUVRE = 'mise_en_oeuvre', 'Mise en œuvre'
        ABANDONNEE     = 'abandonnee',     'Abandonnée'

    source        = models.CharField(max_length=20, choices=Source.choices, default=Source.CONTROLE_INTERNE)
    mission       = models.CharField(max_length=200, blank=True)  # rapport ou mission d'audit d'origine
    date_emission = models.DateField(null=True, blank=True)
    libelle       = models.CharField(max_length=300)
    responsable   = models.ForeignKey('projets.Intervenant', on_delete=models.SET_NULL, null=True, blank=True,
                                      related_name='recommandations')
    echeance      = models.DateField(null=True, blank=True)
    statut        = models.CharField(max_length=20, choices=Statut.choices, default=Statut.A_LANCER)
    preuve        = models.TextField(blank=True)
    risque        = models.ForeignKey(Risque, on_delete=models.SET_NULL, null=True, blank=True,
                                      related_name='recommandations')

    class Meta:
        ordering = [models.F('echeance').asc(nulls_last=True), 'id']
