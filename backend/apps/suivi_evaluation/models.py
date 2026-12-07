from django.db import models

# Suivi-évaluation d'IMPACT'LAB 360 (bloc F du cahier des charges, module M25), volet pilotage :
# plan de S&E par projet, calendrier d'évaluation, évaluations et réponse de la Direction, retours des bénéficiaires.
# Les états et les totaux se calculent dans calculs.py.


class PlanSE(models.Model):

    class Statut(models.TextChoices):
        BROUILLON = 'brouillon', 'Brouillon'
        SOUMIS    = 'soumis',    'Soumis pour validation'
        VALIDE_SE = 'valide_se', 'Validé par le suivi-évaluation'
        VALIDE_DE = 'valide_de', 'Validé par la Direction'

    projet = models.OneToOneField('projets.Projet', on_delete=models.CASCADE, related_name='plan_se')
    budget = models.PositiveBigIntegerField(default=0)  # budget de suivi-évaluation, en FCFA entiers
    statut = models.CharField(max_length=20, choices=Statut.choices, default=Statut.BROUILLON)
    date_validation_se = models.DateField(null=True, blank=True)
    date_validation_de = models.DateField(null=True, blank=True)

    def __str__(self):
        return f"Plan de S&E — {self.projet}"


class LignePlan(models.Model):

    class Methode(models.TextChoices):
        ENQUETE     = 'enquete',     'Enquête'
        REGISTRE    = 'registre',    'Registre ou liste de présence'
        OBSERVATION = 'observation', 'Observation'
        ENTRETIEN   = 'entretien',   'Entretiens ou groupes de discussion'
        DOCUMENTS   = 'documents',   'Revue documentaire'
        AUTRE       = 'autre',       'Autre'

    class Frequence(models.TextChoices):
        MENSUELLE     = 'mensuelle',     'Mensuelle'
        TRIMESTRIELLE = 'trimestrielle', 'Trimestrielle'
        SEMESTRIELLE  = 'semestrielle',  'Semestrielle'
        ANNUELLE      = 'annuelle',      'Annuelle'
        PONCTUELLE    = 'ponctuelle',    'Ponctuelle (référence, finale)'

    plan        = models.ForeignKey(PlanSE, on_delete=models.CASCADE, related_name='lignes')
    indicateur  = models.ForeignKey('planification.Indicateur', on_delete=models.SET_NULL, null=True, blank=True,
                                    related_name='lignes_se')
    libelle     = models.CharField(max_length=300)
    definition  = models.TextField(blank=True)
    methode     = models.CharField(max_length=20, choices=Methode.choices, blank=True)
    source      = models.CharField(max_length=200, blank=True)
    frequence   = models.CharField(max_length=20, choices=Frequence.choices, blank=True)
    responsable = models.ForeignKey('projets.Intervenant', on_delete=models.SET_NULL, null=True, blank=True,
                                    related_name='lignes_se')
    valeur_reference = models.FloatField(null=True, blank=True)
    cible            = models.FloatField(null=True, blank=True)

    class Meta:
        ordering = ['id']


class Echeance(models.Model):
    """Échéance du calendrier d'évaluation obligatoire d'un projet."""

    class Type(models.TextChoices):
        PLAN_SE     = 'plan_se',     'Plan de suivi-évaluation'
        REFERENCE   = 'reference',   'Situation de référence'
        MI_PARCOURS = 'mi_parcours', 'Revue à mi-parcours'
        FINALE      = 'finale',      'Situation finale et évaluation finale'
        IMPACT_12   = 'impact_12',   "Suivi d'impact à 12 mois"
        IMPACT_24   = 'impact_24',   "Suivi d'impact à 24 mois"
        IMPACT_36   = 'impact_36',   "Suivi d'impact à 36 mois"

    projet        = models.ForeignKey('projets.Projet', on_delete=models.CASCADE, related_name='echeances_se')
    type          = models.CharField(max_length=20, choices=Type.choices)
    date_prevue   = models.DateField()
    date_realisee = models.DateField(null=True, blank=True)
    commentaire   = models.TextField(blank=True)

    class Meta:
        unique_together = ['projet', 'type']
        ordering = ['date_prevue', 'id']


class Evaluation(models.Model):

    class Type(models.TextChoices):
        MI_PARCOURS = 'mi_parcours', 'Mi-parcours'
        FINALE      = 'finale',      'Finale'
        THEMATIQUE  = 'thematique',  'Thématique'
        AUTRE       = 'autre',       'Autre'

    class Mode(models.TextChoices):
        INTERNE = 'interne', 'Interne'
        EXTERNE = 'externe', 'Externe'

    class Statut(models.TextChoices):
        PREPARATION   = 'preparation',   'En préparation'
        EN_COURS      = 'en_cours',      'En cours'
        RAPPORT_REMIS = 'rapport_remis', 'Rapport remis'
        CLOTUREE      = 'cloturee',      'Clôturée'

    projet     = models.ForeignKey('projets.Projet', on_delete=models.CASCADE, related_name='evaluations')
    intitule   = models.CharField(max_length=300)
    type       = models.CharField(max_length=20, choices=Type.choices, default=Type.FINALE)
    mode       = models.CharField(max_length=10, choices=Mode.choices, default=Mode.EXTERNE)
    evaluateur = models.CharField(max_length=200, blank=True)
    date_debut = models.DateField(null=True, blank=True)
    date_fin   = models.DateField(null=True, blank=True)
    statut     = models.CharField(max_length=20, choices=Statut.choices, default=Statut.PREPARATION)
    # {code du critère du CAD : {"note": 1 à 4 ou null, "commentaire": texte}} — validé par le sérialiseur
    criteres   = models.JSONField(default=dict, blank=True)
    conclusion = models.TextField(blank=True)

    class Meta:
        ordering = ['-date_debut', '-id']

    def __str__(self):
        return self.intitule


class RecommandationEvaluation(models.Model):
    """Recommandation d'une évaluation, avec la réponse de la Direction et l'action qui en découle (M25-11)."""

    class Reponse(models.TextChoices):
        EN_ATTENTE = 'en_attente', 'En attente de réponse'
        ACCEPTEE   = 'acceptee',   'Acceptée'
        PARTIELLE  = 'partielle',  'Partiellement acceptée'
        REJETEE    = 'rejetee',    'Rejetée'

    class Statut(models.TextChoices):
        A_LANCER   = 'a_lancer',   'À lancer'
        EN_COURS   = 'en_cours',   'En cours'
        REALISEE   = 'realisee',   'Réalisée'
        ABANDONNEE = 'abandonnee', 'Abandonnée'

    evaluation  = models.ForeignKey(Evaluation, on_delete=models.CASCADE, related_name='recommandations')
    libelle     = models.CharField(max_length=300)
    reponse     = models.CharField(max_length=20, choices=Reponse.choices, default=Reponse.EN_ATTENTE)
    motif       = models.TextField(blank=True)
    action      = models.CharField(max_length=300, blank=True)
    responsable = models.ForeignKey('projets.Intervenant', on_delete=models.SET_NULL, null=True, blank=True,
                                    related_name='recommandations_evaluation')
    echeance    = models.DateField(null=True, blank=True)
    statut      = models.CharField(max_length=20, choices=Statut.choices, default=Statut.A_LANCER)

    class Meta:
        ordering = ['id']


class Retour(models.Model):
    """Retour ou plainte d'un bénéficiaire (M25-13)."""

    class Canal(models.TextChoices):
        FORMULAIRE = 'formulaire', 'Formulaire'
        TELEPHONE  = 'telephone',  'Téléphone'
        WHATSAPP   = 'whatsapp',   'WhatsApp'
        BOITE      = 'boite',      'Boîte à suggestions'
        RENCONTRE  = 'rencontre',  'Rencontre'
        AUTRE      = 'autre',      'Autre'

    class Type(models.TextChoices):
        PLAINTE      = 'plainte',      'Plainte'
        SUGGESTION   = 'suggestion',   'Suggestion'
        QUESTION     = 'question',     'Question'
        FELICITATION = 'felicitation', 'Félicitation'

    class Statut(models.TextChoices):
        RECU          = 'recu',          'Reçu'
        EN_TRAITEMENT = 'en_traitement', 'En traitement'
        REPONDU       = 'repondu',       'Répondu'
        CLOS          = 'clos',          'Clos'

    date_reception = models.DateField()
    canal       = models.CharField(max_length=20, choices=Canal.choices, default=Canal.FORMULAIRE)
    type        = models.CharField(max_length=20, choices=Type.choices, default=Type.PLAINTE)
    sensible    = models.BooleanField(default=False)  # éthique ou protection : à transférer à M21 quand il existera
    projet      = models.ForeignKey('projets.Projet', on_delete=models.SET_NULL, null=True, blank=True,
                                    related_name='retours')
    beneficiaire = models.ForeignKey('beneficiaires.Beneficiaire', on_delete=models.SET_NULL, null=True, blank=True,
                                     related_name='retours')
    objet       = models.CharField(max_length=300)
    description = models.TextField(blank=True)
    statut      = models.CharField(max_length=20, choices=Statut.choices, default=Statut.RECU)
    reponse     = models.TextField(blank=True)
    date_reponse = models.DateField(null=True, blank=True)

    class Meta:
        ordering = ['-date_reception', '-id']
