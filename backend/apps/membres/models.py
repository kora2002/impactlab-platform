from django.db import models

# Membres et cotisations d'IMPACT'LAB 360 (bloc C du cahier des charges, module M12), selon les statuts et le RI :
# registre, circuit d'admission, cotisations, sanctions, perte de qualité. Statut « à jour » et votants : calculs.py.


class Bareme(models.Model):
    """Montants d'une année ; sans barème, ceux du CDC s'appliquent (calculs.DEFAUTS)."""
    annee               = models.PositiveIntegerField(unique=True)
    droit_adhesion      = models.PositiveBigIntegerField(default=10_000)
    cotisation_physique = models.PositiveBigIntegerField(default=30_000)
    cotisation_morale   = models.PositiveBigIntegerField(default=60_000)
    date_limite         = models.DateField(null=True, blank=True)  # vide : 31 mars de l'année

    class Meta:
        ordering = ['-annee']


class Membre(models.Model):

    class Type(models.TextChoices):
        PHYSIQUE = 'physique', 'Personne physique'
        MORALE   = 'morale',   'Personne morale'

    class Categorie(models.TextChoices):
        FONDATEUR = 'fondateur', 'Membre fondateur'
        ADHERENT  = 'adherent',  'Membre adhérent'
        HONNEUR   = 'honneur',   "Membre d'honneur"

    class Statut(models.TextChoices):
        DEMANDE   = 'demande',   'Demande reçue'
        VERIFIEE  = 'verifiee',  'Demande vérifiée'
        AVIS_BE   = 'avis_be',   'Avis du BE rendu'
        AGREEE    = 'agreee',    'Agréée'
        REFUSEE   = 'refusee',   'Refusée'
        ACTIF     = 'actif',     'Membre actif'
        DEMISSION = 'demission', 'Démission'
        DECES     = 'deces',     'Décès'
        RADIATION = 'radiation', 'Radiation'

    type        = models.CharField(max_length=10, choices=Type.choices, default=Type.PHYSIQUE)
    nom         = models.CharField(max_length=200)  # nom de la personne ou de l'organisation
    prenom      = models.CharField(max_length=150, blank=True)
    representant = models.CharField(max_length=200, blank=True)  # personne morale
    categorie   = models.CharField(max_length=10, choices=Categorie.choices, default=Categorie.ADHERENT)
    email       = models.EmailField(blank=True)
    telephone   = models.CharField(max_length=30, blank=True)
    adresse     = models.CharField(max_length=300, blank=True)
    competences = models.TextField(blank=True)
    numero      = models.CharField(max_length=20, unique=True, null=True, blank=True)  # attribué à l'activation
    date_demande  = models.DateField(auto_now_add=True)
    date_adhesion = models.DateField(null=True, blank=True)
    statut      = models.CharField(max_length=12, choices=Statut.choices, default=Statut.DEMANDE)
    avis_be     = models.CharField(max_length=12, choices=[('favorable', 'Favorable'), ('defavorable', 'Défavorable')], blank=True)
    resolution_agrement = models.ForeignKey('gouvernance.Resolution', on_delete=models.SET_NULL, null=True, blank=True,
                                            related_name='membres_agrees')
    date_fin    = models.DateField(null=True, blank=True)  # perte de qualité
    motif_fin   = models.TextField(blank=True)

    class Meta:
        ordering = ['nom', 'prenom']

    def __str__(self):
        return f"{self.prenom} {self.nom}".strip()


class Paiement(models.Model):

    class Nature(models.TextChoices):
        ADHESION   = 'adhesion',   "Droit d'adhésion"
        COTISATION = 'cotisation', 'Cotisation annuelle'

    class Mode(models.TextChoices):
        ESPECES      = 'especes',      'Espèces'
        MOBILE_MONEY = 'mobile_money', 'Mobile Money'
        VIREMENT     = 'virement',     'Virement'
        CHEQUE       = 'cheque',       'Chèque'
        CARTE        = 'carte',        'Carte'

    membre      = models.ForeignKey(Membre, on_delete=models.PROTECT, related_name='paiements')
    nature      = models.CharField(max_length=12, choices=Nature.choices, default=Nature.COTISATION)
    annee       = models.PositiveIntegerField()  # année de la cotisation
    montant     = models.PositiveBigIntegerField()  # FCFA entiers
    date        = models.DateField()
    mode        = models.CharField(max_length=15, choices=Mode.choices, default=Mode.ESPECES)
    reference   = models.CharField(max_length=100, blank=True)
    numero_recu = models.CharField(max_length=20, unique=True, blank=True)

    class Meta:
        ordering = ['-date', '-id']

    def save(self, *args, **kwargs):
        if not self.numero_recu:  # R-AAAA-NNNN, à la suite des reçus de l'année du paiement
            prefixe = f"R-{self.date.year}-"
            numeros = Paiement.objects.filter(numero_recu__startswith=prefixe).values_list('numero_recu', flat=True)
            self.numero_recu = f"{prefixe}{max((int(n[len(prefixe):]) for n in numeros), default=0) + 1:04d}"
        super().save(*args, **kwargs)


class Sanction(models.Model):

    class Type(models.TextChoices):
        AVERTISSEMENT = 'avertissement', 'Avertissement (CA)'
        BLAME         = 'blame',         'Blâme (CA)'
        SUSPENSION    = 'suspension',    'Suspension (CA)'
        RADIATION     = 'radiation',     'Radiation (AG)'

    class Statut(models.TextChoices):
        INSTRUCTION = 'instruction', 'En instruction'
        PRONONCEE   = 'prononcee',   'Prononcée'
        CLASSEE     = 'classee',     'Classée sans suite'

    membre         = models.ForeignKey(Membre, on_delete=models.PROTECT, related_name='sanctions')
    type           = models.CharField(max_length=15, choices=Type.choices)
    date_saisine   = models.DateField()
    motif          = models.TextField()
    reponse_membre = models.TextField(blank=True)  # droit de réponse
    statut         = models.CharField(max_length=12, choices=Statut.choices, default=Statut.INSTRUCTION)
    date_decision  = models.DateField(null=True, blank=True)
    resolution     = models.ForeignKey('gouvernance.Resolution', on_delete=models.SET_NULL, null=True, blank=True,
                                       related_name='sanctions')
    fin_suspension = models.DateField(null=True, blank=True)

    class Meta:
        ordering = ['-date_saisine', '-id']
