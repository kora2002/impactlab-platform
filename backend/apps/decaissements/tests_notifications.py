from apps.notifications.models import Notification

from .tests import CircuitBase
from .tests_fiches import API, FicheBase


class CircuitNotifieTests(CircuitBase):
    """Chaque passage d'étape dépose une notification pour la personne qui doit agir."""

    def test_soumission_notifie_les_finances(self):
        demande = self.demande()
        self.agir("demandeur", demande, "soumettre")
        notifications = Notification.objects.filter(titre="Nouvelle demande à vérifier")
        self.assertEqual([n.destinataire.username for n in notifications], ["finance"])
        self.assertEqual(notifications[0].lien, f"/finances/requisitions/{demande['id']}")
        self.assertEqual(notifications[0].categorie, Notification.Categorie.DECAISSEMENT)

    def test_renvoi_notifie_le_demandeur(self):
        demande = self.demande()
        self.agir("demandeur", demande, "soumettre")
        self.agir("finance", demande, "renvoyer", commentaire="Précisez le chiffrage")
        notification = Notification.objects.get(titre="Demande renvoyée pour correction")
        self.assertEqual(notification.destinataire.username, "demandeur")
        self.assertIn("Précisez le chiffrage", notification.message)

    def test_offre_retenue_notifie_la_direction(self):
        demande = self.demande()
        self.agir("demandeur", demande, "soumettre")
        self.agir("finance", demande, "verifier", imputations=[
            {"ligne": self.ligne_1.id, "montant": 100_000}, {"ligne": self.ligne_2.id, "montant": 20_000}])
        self.consulter(demande, 100_000)
        notifications = Notification.objects.filter(titre="Demande à approuver")
        self.assertEqual({n.destinataire.username for n in notifications}, {"de", "pca"})
        self.assertTrue(all(n.lien == f"/finances/requisitions/{demande['id']}" for n in notifications))


class FicheNotifieTests(FicheBase):
    """La fiche de dépenses notifie la trésorerie et le bénéficiaire aux bons moments."""

    def test_soumission_notifie_la_tresorerie(self):
        fiche = self.ajouter_ligne(self.creer_fiche(), 50_000)
        self.agir(fiche, "soumettre", qui="demandeur")
        notifications = Notification.objects.filter(titre="Fiche de dépenses à vérifier")
        self.assertEqual({n.destinataire.username for n in notifications}, {"finance", "direction"})
        self.assertEqual(notifications[0].lien, f"/finances/justifications/{fiche['id']}")

    def test_retour_declare_puis_confirme_notifie(self):
        fiche = self.ajouter_ligne(self.creer_fiche(), 60_000)
        fiche = self.retour(fiche, 10_000)
        self.assertEqual(Notification.objects.filter(titre="Retour de monnaie à confirmer").count(), 2)

        Notification.objects.all().delete()
        self.clients["finance"].post(f"{API}retours/{fiche['retours'][0]['id']}/confirmer/")
        notification = Notification.objects.get(titre="Retour de monnaie confirmé")
        self.assertEqual(notification.destinataire.username, "demandeur")
        self.assertIn("10 000 FCFA", notification.message)
