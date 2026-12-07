from django.conf import settings
from django.db import models

# Dons, donateurs et collecte d'IMPACT'LAB 360 (bloc C du cahier des charges, module M13) : registre des dons,
# contrôle éthique, reçus et attestations. Un don financier validé devient une recette de nature « don » (comptabilite).


class Reglage(models.Model):
    """Une seule ligne (pk 1) : seuil d'alerte du contrôle éthique (M13-07)."""
    seuil_alerte = models.PositiveBigIntegerField(default=1_000_000)  # FCFA ; valeur à reprendre du code d'éthique


class Donateur(models.Model):

    class Type(models.TextChoices):
        PARTICULIER = 'particulier', 'Particulier'
        ENTREPRISE  = 'entreprise',  'Entreprise'
        FONDATION   = 'fondation',   'Fondation'
        DIASPORA    = 'diaspora',    'Diaspora'

    class Canal(models.TextChoices):
        COURRIEL  = 'courriel',  'Courriel'
        SMS       = 'sms',       'SMS'
        WHATSAPP  = 'whatsapp',  'WhatsApp'
        TELEPHONE = 'telephone', 'Téléphone'
        COURRIER  = 'courrier',  'Courrier'

    type         = models.CharField(max_length=12, choices=Type.choices, default=Type.PARTICULIER)
    nom          = models.CharField(max_length=200)  # nom de la personne ou de l'organisation
    prenom       = models.CharField(max_length=150, blank=True)
    representant = models.CharField(max_length=200, blank=True)  # organisation
    email        = models.EmailField(blank=True)
    telephone    = models.CharField(max_length=30, blank=True)
    adresse      = models.CharField(max_length=300, blank=True)
    canal        = models.CharField(max_length=10, choices=Canal.choices, blank=True)
    consentement = models.BooleanField(default=False)  # accepte d'être contacté
    date_consentement = models.DateField(null=True, blank=True)
    segment      = models.CharField(max_length=100, blank=True)
    notes        = models.TextField(blank=True)
    created_at   = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['nom', 'prenom']

    def __str__(self):
        return f"{self.prenom} {self.nom}".strip()


class Don(models.Model):

    class Forme(models.TextChoices):
        FINANCIER = 'financier', 'Don financier'
        NATURE    = 'nature',    'Don en nature'

    class Mode(models.TextChoices):
        ESPECES      = 'especes',      'Espèces'
        MOBILE_MONEY = 'mobile_money', 'Mobile Money'
        VIREMENT     = 'virement',     'Virement'
        CHEQUE       = 'cheque',       'Chèque'
        CARTE        = 'carte',        'Carte'

    class TypeNature(models.TextChoices):
        BIEN        = 'bien',        'Bien'
        SERVICE     = 'service',     'Service'
        COMPETENCES = 'competences', 'Mécénat de compétences'

    class Statut(models.TextChoices):
        A_VERIFIER = 'a_verifier', 'À vérifier'
        VALIDE     = 'valide',     'Validé'
        REFUSE     = 'refuse',     'Refusé'

    donateur    = models.ForeignKey(Donateur, on_delete=models.PROTECT, related_name='dons')
    numero      = models.CharField(max_length=20, unique=True, blank=True)  # D-AAAA-NNNN, attribué seul
    date        = models.DateField()
    forme       = models.CharField(max_length=10, choices=Forme.choices, default=Forme.FINANCIER)
    recurrent   = models.BooleanField(default=False)
    mode        = models.CharField(max_length=15, choices=Mode.choices, blank=True)          # don financier
    type_nature = models.CharField(max_length=12, choices=TypeNature.choices, blank=True)    # don en nature
    description = models.TextField(blank=True)
    montant     = models.PositiveBigIntegerField()  # FCFA entiers : somme versée ou valorisation
    projet      = models.ForeignKey('projets.Projet', on_delete=models.PROTECT, null=True, blank=True, related_name='dons')
    programme   = models.ForeignKey('programmes.Programme', on_delete=models.PROTECT, null=True, blank=True, related_name='dons')
    justificatif = models.FileField(upload_to='dons/', blank=True)
    statut      = models.CharField(max_length=10, choices=Statut.choices, default=Statut.A_VERIFIER)
    note_controle = models.TextField(blank=True)
    controle_par = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True, related_name='+')
    controle_le  = models.DateField(null=True, blank=True)
    recette     = models.OneToOneField('comptabilite.Recette', on_delete=models.PROTECT, null=True, blank=True, related_name='don')
    auteur      = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='+')
    created_at  = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-date', '-id']

    def save(self, *args, **kwargs):
        if not self.numero:  # D-AAAA-NNNN, à la suite des dons de l'année du don
            prefixe = f"D-{self.date.year}-"
            numeros = Don.objects.filter(numero__startswith=prefixe).values_list('numero', flat=True)
            self.numero = f"{prefixe}{max((int(n[len(prefixe):]) for n in numeros), default=0) + 1:04d}"
        super().save(*args, **kwargs)
