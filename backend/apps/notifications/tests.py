from django.test import TestCase
from rest_framework.test import APIClient

from apps.users.models import Utilisateur

from .models import Notification
from .services import notifier, par_role

API = "/api/notifications/"


class ServiceNotificationTests(TestCase):

    def setUp(self):
        self.direction = Utilisateur.objects.create_user("direction", password="x", role="direction")
        self.finance = Utilisateur.objects.create_user("finance", password="x", role="finances")
        self.inactif = Utilisateur.objects.create_user("parti", password="x", role="finances", is_active=False)

    def test_notifie_les_destinataires_actifs_sans_l_auteur(self):
        creees = notifier(par_role("direction", "finances"), "Demande à approuver", "REQ-2026-001",
                          "/finances/requisitions/1", sauf=self.finance)
        self.assertEqual([n.destinataire for n in creees], [self.direction])
        self.assertEqual(creees[0].categorie, Notification.Categorie.SYSTEME)

    def test_lien_externe_ignore(self):
        notification = notifier([self.direction], "Titre", lien="https://exemple.test/piege")[0]
        self.assertEqual(notification.lien, "")


class ApiNotificationTests(TestCase):

    def setUp(self):
        self.marie = Utilisateur.objects.create_user("marie", password="x", role="finances")
        self.paul = Utilisateur.objects.create_user("paul", password="x", role="direction")
        self.clients = {nom: self.client_pour(utilisateur) for nom, utilisateur in
                        [("marie", self.marie), ("paul", self.paul)]}
        notifier([self.marie], "Première")
        notifier([self.marie], "Deuxième")
        ancienne = notifier([self.marie], "Ancienne")[0]
        ancienne.lu = True
        ancienne.save(update_fields=["lu"])

    @staticmethod
    def client_pour(utilisateur):
        api = APIClient()
        api.force_authenticate(utilisateur)
        return api

    def test_la_cloche_ne_montre_que_ses_notifications(self):
        donnees = self.clients["marie"].get(API).data
        self.assertEqual(donnees["non_lues"], 2)
        self.assertEqual({n["titre"] for n in donnees["notifications"]}, {"Première", "Deuxième", "Ancienne"})
        self.assertEqual(self.clients["paul"].get(API).data, {"non_lues": 0, "notifications": []})

    def test_marquer_lue_puis_tout_lire(self):
        notifications = self.clients["marie"].get(API).data["notifications"]
        notification = next(n for n in notifications if not n["lu"])
        reponse = self.clients["marie"].post(f"{API}{notification['id']}/lue/")
        self.assertEqual(reponse.status_code, 200)
        self.assertEqual(reponse.data["non_lues"], 1)
        self.assertEqual(self.clients["marie"].post(f"{API}tout-lu/").data["non_lues"], 0)

    def test_on_ne_marque_pas_lue_la_notification_d_un_autre(self):
        notification = self.clients["marie"].get(API).data["notifications"][0]
        self.assertEqual(self.clients["paul"].post(f"{API}{notification['id']}/lue/").status_code, 404)
