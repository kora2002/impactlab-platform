"""Événements des webhooks émis par les autres modules (M24-02), sans toucher à leur code."""
from django.db.models.signals import post_save
from django.dispatch import receiver

from apps.beneficiaires.models import Beneficiaire
from apps.dons.models import Don
from apps.membres.models import Paiement

from .regles import publier


@receiver(post_save, sender=Beneficiaire, dispatch_uid='portail_beneficiaire_cree')
def beneficiaire_cree(sender, instance, created, raw=False, **kwargs):
    if created and not raw:
        publier('beneficiaire.cree', {'id': instance.pk})


@receiver(post_save, sender=Don, dispatch_uid='portail_don_cree')
def don_cree(sender, instance, created, raw=False, **kwargs):
    if created and not raw:
        publier('don.cree', {'id': instance.pk, 'numero': instance.numero, 'date': instance.date, 'montant': instance.montant,
                             'forme': instance.forme, 'projet': instance.projet_id})


@receiver(post_save, sender=Paiement, dispatch_uid='portail_cotisation_payee')
def cotisation_payee(sender, instance, created, raw=False, **kwargs):
    if created and not raw:
        publier('cotisation.payee', {'id': instance.pk, 'membre': instance.membre_id, 'nature': instance.nature,
                                     'annee': instance.annee, 'montant': instance.montant})
