"""Dépôt des notifications : un seul point d'entrée, appelé par les règles métier."""
from apps.users.models import Utilisateur

from .models import Notification


def fcfa(montant):
    """Montant lisible à la française : 10 000 FCFA (comme les écrans et les autres messages)."""
    return f"{int(montant):,} FCFA".replace(",", " ")


def par_role(*roles):
    """Les comptes actifs d'un ou plusieurs rôles (finances, direction…)."""
    # les comptes du portail extranet (M24) ont le rôle terrain mais ne sont pas de l'équipe
    return Utilisateur.objects.filter(role__in=roles, is_active=True, compte_portail__isnull=True)


def notifier(destinataires, titre, message='', lien='', categorie=Notification.Categorie.SYSTEME, sauf=None):
    """Dépose une notification pour chaque destinataire actif, sans notifier l'auteur de l'action.

    Le lien est toujours une route de l'application : une adresse externe est ignorée, pour que
    la cloche ne puisse pas servir de redirection vers un site tiers.
    """
    lien = lien if lien.startswith('/') else ''
    personnes = {personne.pk: personne for personne in destinataires
                 if personne is not None and personne.is_active and (sauf is None or personne.pk != sauf.pk)}
    return Notification.objects.bulk_create([
        Notification(destinataire=personne, titre=titre[:200], message=message, lien=lien[:255], categorie=categorie)
        for personne in personnes.values()])
