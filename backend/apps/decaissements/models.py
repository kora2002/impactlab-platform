from datetime import date

from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models
from django.db.models.functions import Length


def numero_suivant(modele, champ, prefixe):
    """PREFIXE-AAAA-NNN suivant pour l'année en cours (REQ-2026-001, BC-2026-014…)."""
    # shortcut: deux créations simultanées peuvent viser le même numéro (l'unicité refuse la seconde), à verrouiller si l'usage le demande
    debut = f"{prefixe}-{date.today().year}-"
    # tri par longueur puis texte : à préfixe égal, c'est l'ordre numérique (CA-2026-1000 vient après CA-2026-999)
    dernier = (modele.objects.filter(**{f"{champ}__startswith": debut}).order_by(Length(champ).desc(), f"-{champ}")
               .values_list(champ, flat=True).first())
    return f"{debut}{(int(dernier.rsplit('-', 1)[1]) + 1) if dernier else 1:03d}"


class LigneBudgetaire(models.Model):
    """Ligne du budget d'un projet, au format du bailleur (M09-04) : toute dépense s'impute sur l'une d'elles (M17-02)."""
    projet        = models.ForeignKey('projets.Projet', on_delete=models.CASCADE, related_name='lignes_budgetaires')
    convention    = models.ForeignKey('financements.Financement', on_delete=models.SET_NULL, null=True, blank=True,
                                      related_name='lignes_budgetaires')
    code          = models.CharField(max_length=30)
    libelle       = models.CharField(max_length=200)
    montant_prevu = models.PositiveBigIntegerField()  # FCFA entiers

    class Meta:
        ordering = ['projet', 'code']
        constraints = [models.UniqueConstraint(fields=['projet', 'code'], name='ligne_budgetaire_code_unique')]

    def __str__(self):
        return f"{self.code} {self.libelle}"


class Requisition(models.Model):
    """Demande de décaissement (formulaire de réquisition)."""

    class Statut(models.TextChoices):
        BROUILLON = 'brouillon', 'Brouillon'
        SOUMISE   = 'soumise',   'À vérifier'
        VERIFIEE  = 'verifiee',  'Mise en concurrence'
        OFFRE_RETENUE = 'offre_retenue', 'À approuver'  # la Direction approuve sur la base de l'offre retenue
        APPROUVEE = 'approuvee', 'Approuvée'
        COMMANDEE = 'commandee', 'Commandée'
        RECUE     = 'receptionnee', 'Réceptionnée'
        FACTUREE  = 'facturee',  'Facturée, à payer'
        PAYEE     = 'payee',     'Payée'
        REJETEE   = 'rejetee',   'Rejetée'

    reference     = models.CharField(max_length=20, unique=True, blank=True)  # REQ-AAAA-NNN, posée par save()
    projet        = models.ForeignKey('projets.Projet', on_delete=models.PROTECT, related_name='requisitions')
    activite      = models.ForeignKey('projets.Activite', on_delete=models.SET_NULL, null=True, blank=True,
                                      related_name='requisitions')
    demandeur     = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='requisitions')
    objet         = models.CharField(max_length=200)
    justification = models.TextField(blank=True)
    statut        = models.CharField(max_length=20, choices=Statut.choices, default=Statut.BROUILLON)
    created_at    = models.DateTimeField(auto_now_add=True)
    updated_at    = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at', '-id']

    def __str__(self):
        return f"{self.reference} {self.objet}"

    def save(self, *args, **kwargs):
        if not self.reference:
            self.reference = numero_suivant(Requisition, 'reference', 'REQ')
        super().save(*args, **kwargs)


class LigneBesoin(models.Model):
    """Un besoin chiffré : quantité × prix unitaire, répété chaque mois sur nb_mois à partir de premier_mois."""
    requisition   = models.ForeignKey(Requisition, on_delete=models.CASCADE, related_name='besoins')
    designation   = models.CharField(max_length=200)
    quantite      = models.PositiveIntegerField(default=1, validators=[MinValueValidator(1)])
    prix_unitaire = models.PositiveBigIntegerField()  # FCFA entiers
    premier_mois  = models.DateField()  # ramené au 1er du mois par les règles
    nb_mois       = models.PositiveSmallIntegerField(default=1, validators=[MinValueValidator(1)])

    class Meta:
        ordering = ['id']

    @property
    def montant(self):
        return self.quantite * self.prix_unitaire * self.nb_mois


class Imputation(models.Model):
    """Part d'une réquisition sur une ligne budgétaire, posée par l'équipe finance."""
    requisition = models.ForeignKey(Requisition, on_delete=models.CASCADE, related_name='imputations')
    ligne       = models.ForeignKey(LigneBudgetaire, on_delete=models.PROTECT, related_name='imputations')
    montant     = models.PositiveBigIntegerField()

    class Meta:
        constraints = [models.UniqueConstraint(fields=['requisition', 'ligne'], name='imputation_unique')]


class Decision(models.Model):
    """Piste d'audit du circuit (M20-05) : chaque passage d'étape, avec son auteur et son motif."""

    class Etape(models.TextChoices):
        SOUMISSION   = 'soumission',   'Soumission'
        VERIFICATION = 'verification', 'Vérification finance'
        APPROBATION  = 'approbation',  'Approbation'
        CONSULTATION = 'consultation', 'Mise en concurrence'
        COMMANDE     = 'commande',     'Bon de commande'
        RECEPTION    = 'reception',    'Réception'
        FACTURE      = 'facture',      'Facture'
        PAIEMENT     = 'paiement',     'Paiement'

    class Sens(models.TextChoices):
        VALIDEE  = 'validee',  'Validée'
        RENVOYEE = 'renvoyee', 'Renvoyée pour correction'
        REJETEE  = 'rejetee',  'Rejetée'

    requisition = models.ForeignKey(Requisition, on_delete=models.CASCADE, related_name='decisions')
    etape       = models.CharField(max_length=20, choices=Etape.choices)
    sens        = models.CharField(max_length=20, choices=Sens.choices)
    auteur      = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='decisions_decaissement')
    commentaire = models.TextField(blank=True)
    derogation  = models.BooleanField(default=False)  # imputation au-delà du disponible, motivée par le commentaire
    date        = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['date', 'id']


# ─── Lot D2 : mise en concurrence, commande, réception, facture ───────────────

class Fournisseur(models.Model):
    """Fichier fournisseurs (M18-04)."""
    nom         = models.CharField(max_length=200, unique=True)
    rccm        = models.CharField('RCCM', max_length=50, blank=True)
    ncc         = models.CharField('numéro de compte contribuable', max_length=50, blank=True)
    telephone   = models.CharField(max_length=30, blank=True)
    email       = models.EmailField(blank=True)
    liste_noire = models.BooleanField(default=False)
    motif       = models.CharField(max_length=200, blank=True)  # raison de la liste noire

    class Meta:
        ordering = ['nom']

    def __str__(self):
        return self.nom


class Offre(models.Model):
    requisition = models.ForeignKey(Requisition, on_delete=models.CASCADE, related_name='offres')
    fournisseur = models.ForeignKey(Fournisseur, on_delete=models.PROTECT, related_name='offres')
    montant     = models.PositiveBigIntegerField()
    delai       = models.CharField(max_length=100, blank=True)  # délai de livraison annoncé
    retenue     = models.BooleanField(default=False)

    class Meta:
        ordering = ['montant', 'id']
        constraints = [models.UniqueConstraint(fields=['requisition', 'fournisseur'], name='offre_unique')]


class BonCommande(models.Model):
    requisition = models.OneToOneField(Requisition, on_delete=models.CASCADE, related_name='bon_commande')
    numero      = models.CharField(max_length=20, unique=True, blank=True)  # BC-AAAA-NNN, posé par save()
    fournisseur = models.ForeignKey(Fournisseur, on_delete=models.PROTECT, related_name='bons_commande')
    montant     = models.PositiveBigIntegerField()
    signataire  = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='bons_commande_signes')
    date        = models.DateTimeField(auto_now_add=True)

    def save(self, *args, **kwargs):
        if not self.numero:
            self.numero = numero_suivant(BonCommande, 'numero', 'BC')
        super().save(*args, **kwargs)


class Reception(models.Model):
    """Service fait (M18-06) ; au-delà de 250 000 FCFA, la commission signe le procès-verbal."""
    requisition  = models.OneToOneField(Requisition, on_delete=models.CASCADE, related_name='reception')
    date         = models.DateField()
    observations = models.TextField(blank=True)
    commission   = models.CharField(max_length=300, blank=True)  # membres de la commission de réception
    auteur       = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='receptions')


class Facture(models.Model):
    requisition = models.OneToOneField(Requisition, on_delete=models.CASCADE, related_name='facture')
    numero      = models.CharField(max_length=50)  # numéro porté par la facture du fournisseur
    date        = models.DateField()
    montant     = models.PositiveBigIntegerField()
    auteur      = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='factures_saisies')


# ─── Lot D3 : paiement et caisse ──────────────────────────────────────────────

class Paiement(models.Model):
    """Ordre de paiement d'une facture (M17-03), exécuté à la dernière signature requise."""

    class Mode(models.TextChoices):
        ESPECES  = 'especes',  'Espèces'
        CHEQUE   = 'cheque',   'Chèque'
        VIREMENT = 'virement', 'Virement'

    requisition    = models.OneToOneField(Requisition, on_delete=models.CASCADE, related_name='paiement')
    mode           = models.CharField(max_length=10, choices=Mode.choices)
    reference      = models.CharField(max_length=50, blank=True)  # numéro de chèque ou de virement
    montant        = models.PositiveBigIntegerField()
    prepare_par    = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='paiements_prepares')
    date_execution = models.DateField(null=True, blank=True)


class Signature(models.Model):
    """Visa ou signature d'un ordre de paiement ; la qualité est le rôle au moment de signer."""
    paiement   = models.ForeignKey(Paiement, on_delete=models.CASCADE, related_name='signatures')
    signataire = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='signatures_paiement')
    qualite    = models.CharField(max_length=20)  # direction ou finances
    date       = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['date', 'id']


class MouvementCaisse(models.Model):
    """Ligne du brouillard de caisse (M17-04)."""

    class Sens(models.TextChoices):
        ENTREE = 'entree', 'Entrée'
        SORTIE = 'sortie', 'Sortie'

    numero      = models.CharField(max_length=20, unique=True, blank=True)  # CAI-AAAA-NNN, posé par save()
    date        = models.DateField(default=date.today)
    sens        = models.CharField(max_length=10, choices=Sens.choices)
    montant     = models.PositiveBigIntegerField()
    libelle     = models.CharField(max_length=200)
    requisition = models.ForeignKey(Requisition, on_delete=models.PROTECT, null=True, blank=True, related_name='mouvements_caisse')
    auteur      = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='mouvements_caisse')

    class Meta:
        ordering = ['-date', '-id']

    def save(self, *args, **kwargs):
        if not self.numero:
            self.numero = numero_suivant(MouvementCaisse, 'numero', 'CAI')
        super().save(*args, **kwargs)


# ─── Lot D4 : fiche de suivi et de justification des dépenses (CDC §8.5) ──────

class FicheDepense(models.Model):
    """Fiche dématérialisée de justification d'un décaissement (CDC trésorerie §8.5).

    Elle est rattachée à la demande initiale et à son ordre de paiement ; le bénéficiaire
    y détaille ses dépenses, demande un complément, puis déclare le retour du reliquat.
    """

    class Statut(models.TextChoices):
        A_RENSEIGNER    = 'a_renseigner',    'À renseigner'
        SOUMISE         = 'soumise',         'Soumise pour justification'
        EN_VERIFICATION = 'en_verification', 'En cours de vérification'
        A_REGULARISER   = 'a_regulariser',   'À régulariser'
        CLOTUREE        = 'cloturee',        'Clôturée'

    reference         = models.CharField(max_length=20, unique=True, blank=True)  # FD-AAAA-NNN
    requisition       = models.OneToOneField(Requisition, on_delete=models.CASCADE, related_name='fiche_depense')
    paiement          = models.ForeignKey(Paiement, on_delete=models.PROTECT, null=True, blank=True,
                                          related_name='fiches_depense')
    beneficiaire      = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='fiches_depense')
    service           = models.CharField(max_length=100, blank=True)   # service ou équipe du bénéficiaire
    periode           = models.CharField(max_length=100, blank=True)   # période d'exécution annoncée
    lieu              = models.CharField(max_length=200, blank=True)
    statut            = models.CharField(max_length=20, choices=Statut.choices, default=Statut.A_RENSEIGNER)
    # Clôture malgré un reliquat : autorisée par la Direction, motivée et conservée
    derogation        = models.BooleanField(default=False)
    motif_derogation  = models.TextField(blank=True)
    cloturee_par      = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True,
                                          related_name='+')
    cloturee_le       = models.DateTimeField(null=True, blank=True)
    created_at        = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at', '-id']

    def __str__(self):
        return f"{self.reference} {self.requisition.reference}"

    def save(self, *args, **kwargs):
        if not self.reference:
            self.reference = numero_suivant(FicheDepense, 'reference', 'FD')
        super().save(*args, **kwargs)


class LigneDepense(models.Model):
    """Une dépense réellement effectuée, justifiée par une pièce (CDC §8.5.a)."""
    fiche        = models.ForeignKey(FicheDepense, on_delete=models.CASCADE, related_name='lignes')
    designation  = models.CharField(max_length=200)
    quantite     = models.PositiveIntegerField(default=1, validators=[MinValueValidator(1)])
    cout_unitaire = models.PositiveBigIntegerField()  # FCFA entiers
    fournisseur  = models.CharField(max_length=200, blank=True)  # fournisseur ou bénéficiaire de la dépense
    date         = models.DateField(default=date.today)
    justificatif = models.CharField(max_length=200, blank=True)  # référence de la pièce (reçu, facture, liste)

    class Meta:
        ordering = ['date', 'id']

    @property
    def montant(self):
        return self.quantite * self.cout_unitaire


class Complement(models.Model):
    """Décaissement complémentaire demandé depuis une fiche, soumis au circuit habituel (CDC §8.5.b)."""
    fiche        = models.ForeignKey(FicheDepense, on_delete=models.CASCADE, related_name='complements')
    requisition  = models.OneToOneField(Requisition, on_delete=models.CASCADE, related_name='complement_de')
    justification = models.TextField()
    auteur       = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='+')
    created_at   = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['created_at', 'id']


class RetourMonnaie(models.Model):
    """Reliquat non utilisé reversé par le bénéficiaire ; encaissé après confirmation de la trésorerie (CDC §8.5.c)."""

    class Mode(models.TextChoices):
        CAISSE   = 'caisse',   'Caisse'
        VIREMENT = 'virement', 'Virement bancaire'
        MOBILE   = 'mobile',   'Mobile money'
        AUTRE    = 'autre',    'Autre moyen'

    class Statut(models.TextChoices):
        DECLARE  = 'declare',  'Déclaré, en attente de confirmation'
        CONFIRME = 'confirme', 'Retour confirmé'

    fiche             = models.ForeignKey(FicheDepense, on_delete=models.CASCADE, related_name='retours')
    date              = models.DateField(default=date.today)
    montant           = models.PositiveBigIntegerField()
    mode              = models.CharField(max_length=10, choices=Mode.choices, default=Mode.CAISSE)
    compte_tresorerie = models.ForeignKey('comptabilite.CompteTresorerie', on_delete=models.PROTECT,
                                          related_name='retours_monnaie')
    reference         = models.CharField(max_length=100)  # transaction, reçu ou bordereau
    preuve            = models.FileField(upload_to='fiches/retours/', blank=True)
    declare_par       = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='retours_declares')
    statut            = models.CharField(max_length=10, choices=Statut.choices, default=Statut.DECLARE)
    confirme_par      = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True,
                                          related_name='retours_confirmes')
    confirme_le       = models.DateTimeField(null=True, blank=True)
    # Écriture de trésorerie proposée à la confirmation : débit du compte, crédit de la contrepartie du schéma
    ecriture          = models.ForeignKey('comptabilite.Ecriture', on_delete=models.PROTECT, null=True, blank=True,
                                          related_name='retours_monnaie')

    class Meta:
        ordering = ['date', 'id']
