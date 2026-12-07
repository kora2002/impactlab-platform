from django.conf import settings
from django.db import models


class ImportPlan(models.Model):
    """Trace d'un import du plan comptable (CDC §10.1) : copie du fichier, empreinte et rapport des changements."""
    fichier     = models.FileField(upload_to='comptabilite/plans/')
    nom_fichier = models.CharField(max_length=255)
    empreinte   = models.CharField(max_length=64)  # SHA-256 du fichier source
    nb_comptes  = models.PositiveIntegerField()
    rapport     = models.TextField(blank=True)
    auteur      = models.CharField(max_length=150)
    date        = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-date']


class Compte(models.Model):
    """Compte du plan SYCEBNL, code et intitulé repris sans altération du fichier source."""
    numero    = models.CharField(max_length=12, unique=True)
    intitule  = models.CharField(max_length=255)
    classe    = models.PositiveSmallIntegerField()
    imputable = models.BooleanField()  # aucun sous-compte : seul niveau qui reçoit des écritures
    actif     = models.BooleanField(default=True)

    class Meta:
        ordering = ['numero']

    def __str__(self):
        return f"{self.numero} {self.intitule}"


class Exercice(models.Model):
    code      = models.CharField(max_length=10, unique=True)  # « 2026 »
    debut     = models.DateField()
    fin       = models.DateField()
    cloture   = models.BooleanField(default=False)
    cloture_par = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True, related_name='+')
    cloture_le  = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['-debut']

    def __str__(self):
        return self.code


class Journal(models.Model):
    code    = models.CharField(max_length=5, unique=True)
    libelle = models.CharField(max_length=100)

    class Meta:
        ordering = ['code']

    def __str__(self):
        return f"{self.code} {self.libelle}"


class Ecriture(models.Model):
    """Écriture de comptabilité générale : brouillard modifiable, puis validée et figée (CDC §40)."""

    class Statut(models.TextChoices):
        BROUILLARD = 'brouillard', 'Brouillard'
        VALIDEE    = 'validee',    'Validée'

    numero    = models.CharField(max_length=30, unique=True, null=True, blank=True)  # attribué à la validation
    journal   = models.ForeignKey(Journal, on_delete=models.PROTECT, related_name='ecritures')
    exercice  = models.ForeignKey(Exercice, on_delete=models.PROTECT, related_name='ecritures')
    date      = models.DateField()
    piece     = models.CharField(max_length=50)
    libelle   = models.CharField(max_length=255)
    statut    = models.CharField(max_length=12, choices=Statut.choices, default=Statut.BROUILLARD)
    auteur    = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='ecritures_saisies')
    valideur  = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True, related_name='ecritures_validees')
    valide_le = models.DateTimeField(null=True, blank=True)
    origine   = models.ForeignKey('self', on_delete=models.PROTECT, null=True, blank=True, related_name='contrepassations')
    motif     = models.TextField(blank=True)
    # Opération source (lot C2) : l'écriture générée reste reliée à la réquisition
    facture   = models.ForeignKey('decaissements.Facture', on_delete=models.PROTECT, null=True, blank=True, related_name='ecritures')
    paiement  = models.ForeignKey('decaissements.Paiement', on_delete=models.PROTECT, null=True, blank=True, related_name='ecritures')
    encaissement = models.ForeignKey('Encaissement', on_delete=models.PROTECT, null=True, blank=True, related_name='ecritures')
    mission_avance = models.ForeignKey('Mission', on_delete=models.PROTECT, null=True, blank=True, related_name='ecritures_avance')
    mission_regularisation = models.ForeignKey('Mission', on_delete=models.PROTECT, null=True, blank=True, related_name='ecritures_regularisation')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-date', '-id']

    def __str__(self):
        return self.numero or f"Brouillard {self.id}"


class LigneEcriture(models.Model):
    ecriture = models.ForeignKey(Ecriture, on_delete=models.CASCADE, related_name='lignes')
    compte   = models.ForeignKey(Compte, on_delete=models.PROTECT, related_name='lignes')
    libelle  = models.CharField(max_length=255, blank=True)
    tiers    = models.CharField(max_length=200, blank=True)  # shortcut: tiers en texte libre, à relier au fichier fournisseurs avec le lot C2
    debit    = models.PositiveBigIntegerField(default=0)  # FCFA entiers
    credit   = models.PositiveBigIntegerField(default=0)

    class Meta:
        ordering = ['id']


# ─── Lot C2 : moteur comptable et analytique ─────────────────────────────────

class Schema(models.Model):
    """Matrice de correspondance (CDC §10.3, §40) : saisie et validée par le RAF, jamais pré-remplie par le logiciel."""

    class Evenement(models.TextChoices):
        FACTURE           = 'facture',           'Facture fournisseur liquidée'
        PAIEMENT_ESPECES  = 'paiement_especes',  'Paiement en espèces'
        PAIEMENT_CHEQUE   = 'paiement_cheque',   'Paiement par chèque'
        PAIEMENT_VIREMENT = 'paiement_virement', 'Paiement par virement'
        RECETTE_SUBVENTION = 'recette_subvention', 'Encaissement : subvention ou financement'
        RECETTE_COTISATION = 'recette_cotisation', 'Encaissement : cotisation'
        RECETTE_ADHESION   = 'recette_adhesion',   "Encaissement : frais d'adhésion"
        RECETTE_PRESTATION = 'recette_prestation', 'Encaissement : prestation ou service'
        RECETTE_FORMATION  = 'recette_formation',  'Encaissement : formation ou atelier'
        RECETTE_DON        = 'recette_don',        'Encaissement : don'
        RECETTE_AUTRE      = 'recette_autre',      'Encaissement : autre recette'
        AVANCE_MISSION     = 'avance_mission',     'Avance de mission à justifier'
        RETOUR_MONNAIE     = 'retour_monnaie',     'Retour de monnaie non utilisée'
        A_NOUVEAUX         = 'a_nouveaux',         'À-nouveaux : affectation du résultat'

    evenement     = models.CharField(max_length=24, choices=Evenement.choices, unique=True)
    journal       = models.ForeignKey(Journal, on_delete=models.PROTECT, related_name='+')
    # Un compte vide vient de l'opération elle-même (regles.COMPTES_DU_SCHEMA) : ligne budgétaire ou compte de trésorerie
    compte_debit  = models.ForeignKey(Compte, on_delete=models.PROTECT, null=True, blank=True, related_name='+')
    compte_credit = models.ForeignKey(Compte, on_delete=models.PROTECT, null=True, blank=True, related_name='+')
    modifie_par   = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='+')
    modifie_le    = models.DateTimeField(auto_now=True)


class CompteLigne(models.Model):
    """Compte de charge SYCEBNL d'une ligne budgétaire, choisi par le RAF."""
    ligne       = models.OneToOneField('decaissements.LigneBudgetaire', on_delete=models.CASCADE, related_name='compte_charge')
    compte      = models.ForeignKey(Compte, on_delete=models.PROTECT, related_name='+')
    modifie_par = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='+')
    modifie_le  = models.DateTimeField(auto_now=True)


class Ventilation(models.Model):
    """Part analytique d'une ligne d'écriture (CDC §11) ; projet vide = fonctionnement général / hors projet."""
    ligne_ecriture   = models.ForeignKey(LigneEcriture, on_delete=models.CASCADE, related_name='ventilations')
    projet           = models.ForeignKey('projets.Projet', on_delete=models.PROTECT, null=True, blank=True, related_name='+')
    ligne_budgetaire = models.ForeignKey('decaissements.LigneBudgetaire', on_delete=models.PROTECT, null=True, blank=True, related_name='+')
    montant          = models.PositiveBigIntegerField()


# ─── Lot C5 : trésorerie ─────────────────────────────────────────────────────

class CompteTresorerie(models.Model):
    """Banque, caisse ou portefeuille mobile money (CDC §9), adossé à un compte de classe 5 du plan."""

    class Type(models.TextChoices):
        BANQUE = 'banque', 'Banque'
        CAISSE = 'caisse', 'Caisse'
        MOBILE = 'mobile', 'Mobile money'

    libelle = models.CharField(max_length=100, unique=True)
    type    = models.CharField(max_length=10, choices=Type.choices)
    compte  = models.ForeignKey(Compte, on_delete=models.PROTECT, related_name='+')
    actif   = models.BooleanField(default=True)

    class Meta:
        ordering = ['type', 'libelle']

    def __str__(self):
        return self.libelle


class LigneReleve(models.Model):
    """Ligne d'un relevé importé ; montant positif = entrée sur le compte. Rapprochée d'au plus une ligne d'écriture."""
    compte_tresorerie = models.ForeignKey(CompteTresorerie, on_delete=models.CASCADE, related_name='releve')
    date              = models.DateField()
    libelle           = models.CharField(max_length=255)
    montant           = models.BigIntegerField()
    ligne_ecriture    = models.OneToOneField(LigneEcriture, on_delete=models.SET_NULL, null=True, blank=True, related_name='releve')
    importe_le        = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['date', 'id']


# ─── Lot C3 : recettes ───────────────────────────────────────────────────────

class Recette(models.Model):
    """Recette attendue (CDC §6, §39.2) : montant accordé, facturé ou appelé, distinct des encaissements reçus."""

    class Nature(models.TextChoices):
        SUBVENTION = 'subvention', 'Subvention ou financement de bailleur'
        COTISATION = 'cotisation', 'Cotisation des membres'
        ADHESION   = 'adhesion',   "Frais d'adhésion"
        PRESTATION = 'prestation', 'Prestation ou vente de services'
        FORMATION  = 'formation',  'Formation ou atelier payant'
        DON        = 'don',        'Don (registre des dons)'
        AUTRE      = 'autre',      'Autre recette'

    reference  = models.CharField(max_length=20, unique=True, blank=True)  # REC-AAAA-NNN
    nature     = models.CharField(max_length=12, choices=Nature.choices)
    tiers      = models.CharField(max_length=200)
    libelle    = models.CharField(max_length=255)
    projet     = models.ForeignKey('projets.Projet', on_delete=models.PROTECT, null=True, blank=True, related_name='recettes')
    tranche    = models.ForeignKey('projets.Tranche', on_delete=models.PROTECT, null=True, blank=True, related_name='recettes')
    montant    = models.PositiveBigIntegerField()
    echeance   = models.DateField()
    auteur     = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='+')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-echeance', '-id']

    def save(self, *args, **kwargs):
        if not self.reference:
            from apps.decaissements.models import numero_suivant
            self.reference = numero_suivant(Recette, 'reference', 'REC')
        super().save(*args, **kwargs)


class Encaissement(models.Model):
    recette           = models.ForeignKey(Recette, on_delete=models.PROTECT, related_name='encaissements')
    date              = models.DateField()
    montant           = models.PositiveBigIntegerField()
    compte_tresorerie = models.ForeignKey(CompteTresorerie, on_delete=models.PROTECT, related_name='encaissements')
    reference         = models.CharField(max_length=100)  # avis de crédit, reçu, transaction mobile money
    auteur            = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='+')

    class Meta:
        ordering = ['-date', '-id']


# ─── Lot C4 : missions et avances ────────────────────────────────────────────

class Mission(models.Model):
    """Ordre de mission (CDC §8, §39.3) : l'avance est une avance à justifier, jamais une charge directe."""

    class Statut(models.TextChoices):
        SOUMISE     = 'soumise',     'À approuver'
        APPROUVEE   = 'approuvee',   'Approuvée'
        AVANCE      = 'avance',      'Avance versée'
        JUSTIFIEE   = 'justifiee',   'Justifiée, à régulariser'
        REGULARISEE = 'regularisee', 'Régularisée'
        REJETEE     = 'rejetee',     'Rejetée'

    reference     = models.CharField(max_length=20, unique=True, blank=True)  # MIS-AAAA-NNN
    missionnaire  = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='missions')
    destination   = models.CharField(max_length=200)
    objet         = models.CharField(max_length=255)
    debut         = models.DateField()
    fin           = models.DateField()
    projet        = models.ForeignKey('projets.Projet', on_delete=models.PROTECT, related_name='missions')
    ligne         = models.ForeignKey('decaissements.LigneBudgetaire', on_delete=models.PROTECT, related_name='missions')
    avance        = models.PositiveBigIntegerField(default=0)  # montant demandé ; aucun barème appliqué sans paramétrage validé
    statut        = models.CharField(max_length=12, choices=Statut.choices, default=Statut.SOUMISE)
    approuve_par  = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True, related_name='+')
    compte_avance = models.ForeignKey(CompteTresorerie, on_delete=models.PROTECT, null=True, blank=True, related_name='+')
    avance_le     = models.DateField(null=True, blank=True)
    depenses      = models.PositiveBigIntegerField(null=True, blank=True)  # dépenses justifiées au retour
    rapport       = models.TextField(blank=True)
    compte_regularisation = models.ForeignKey(CompteTresorerie, on_delete=models.PROTECT, null=True, blank=True, related_name='+')
    regularise_le = models.DateField(null=True, blank=True)
    motif_rejet   = models.TextField(blank=True)
    created_at    = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def save(self, *args, **kwargs):
        if not self.reference:
            from apps.decaissements.models import numero_suivant
            self.reference = numero_suivant(Mission, 'reference', 'MIS')
        super().save(*args, **kwargs)
