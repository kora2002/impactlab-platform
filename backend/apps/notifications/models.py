from django.conf import settings
from django.db import models


class Notification(models.Model):
    """Ce qui attend une personne, déposé par le circuit métier (décaissement, justification).

    Une notification est personnelle : elle n'est visible que par son destinataire, se marque
    lue, et pointe vers l'écran où l'action est attendue.
    """

    class Categorie(models.TextChoices):
        DECAISSEMENT = 'decaissement', 'Décaissement'
        JUSTIFICATION = 'justification', 'Justification'
        SYSTEME = 'systeme', 'Système'

    destinataire = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='notifications')
    categorie    = models.CharField(max_length=20, choices=Categorie.choices, default=Categorie.SYSTEME)
    titre        = models.CharField(max_length=200)
    message      = models.TextField(blank=True)
    lien         = models.CharField(max_length=255, blank=True)  # route interne, jamais une adresse externe
    lu           = models.BooleanField(default=False)
    created_at   = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at', '-id']
        # La cloche interroge « mes non lues » à chaque page : l'index couvre cette requête
        indexes = [models.Index(fields=['destinataire', 'lu', '-created_at'], name='notif_dest_lu_idx')]

    def __str__(self):
        return f"{self.titre} → {self.destinataire}"
