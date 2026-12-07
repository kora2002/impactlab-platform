from datetime import date

from django.test import TestCase
from rest_framework.test import APIClient

from apps.programmes.models import Programme
from apps.projets.models import Activite, Projet
from apps.users.models import Utilisateur

from . import calculs
from .models import Affectation, Benevole, Indemnite, Pointage

API = "/api/benevoles/"
J = date


class BenevolesTests(TestCase):
    """Réglage par défaut : 2 000 FCFA de l'heure, alerte à 75 000 FCFA sur un mois ou à 3 mois consécutifs."""

    def setUp(self):
        programme = Programme.objects.create(nom="Going Beyond", type="incubation", date_debut=J(2026, 1, 1))
        self.projet = Projet.objects.create(programme=programme, intitule="Projet A", date_debut=J(2026, 1, 1))
        self.autre = Projet.objects.create(programme=programme, intitule="Projet B", date_debut=J(2026, 1, 1))
        self.activite = Activite.objects.create(projet=self.projet, libelle="Atelier")
        self.awa = Benevole.objects.create(nom="Kouassi", prenom="Awa")
        self.client = APIClient()
        self.direction = self.connecter("direction")

    def connecter(self, role):
        compte, _ = Utilisateur.objects.get_or_create(username=role, defaults={"role": role})
        self.client.force_authenticate(compte)
        return compte

    def indemnite(self, jour, montant):
        return Indemnite.objects.create(benevole=self.awa, date=jour, nature="transport", montant=montant, auteur=self.direction)

    def alertes(self, jour):
        return [a["type"] for a in calculs.alertes(self.awa.indemnites.all(), jour, calculs.reglage())]

    def test_alerte_de_montant(self):
        self.indemnite(J(2026, 3, 2), 40_000)
        self.indemnite(J(2026, 3, 20), 34_999)
        self.assertEqual(self.alertes(J(2026, 6, 1)), [])
        self.indemnite(J(2026, 3, 25), 1)  # 75 000 sur mars : seuil atteint
        self.assertEqual(self.alertes(J(2026, 6, 1)), ["montant"])
        self.assertIn("75 000 FCFA d'indemnités ou plus, le dernier en 03/2026",
                      calculs.alertes(self.awa.indemnites.all(), J(2026, 6, 1), calculs.reglage())[0]["libelle"])
        self.assertEqual(self.alertes(J(2027, 3, 1)), [])  # mars 2026 sort de la fenêtre de douze mois

    def test_alerte_de_frequence(self):
        for mois in (1, 2, 4, 5):
            self.indemnite(J(2026, mois, 10), 5_000)
        self.assertEqual(self.alertes(J(2026, 6, 1)), [])  # trou en mars : deux fois deux mois
        self.indemnite(J(2026, 3, 10), 5_000)
        self.assertEqual(self.alertes(J(2026, 6, 1)), ["frequence"])
        self.assertEqual(calculs.fenetre(J(2026, 2, 15))[:2], [(2025, 3), (2025, 4)])

    def test_valorisation_au_taux_fige(self):
        affectation = self.client.post(f"{API}affectations/", {"benevole": self.awa.id, "projet": self.projet.id, "activite": self.activite.id,
                                                               "role": "Animatrice", "debut": "2026-02-01"}, format="json").data
        self.client.post(f"{API}pointages/", {"benevole": self.awa.id, "affectation": affectation["id"], "date": "2026-02-10", "heures": "3.5"}, format="json")
        self.client.put(f"{API}reglage/", {"taux_horaire": 3_000}, format="json")
        self.client.post(f"{API}pointages/", {"benevole": self.awa.id, "affectation": affectation["id"], "date": "2026-03-10", "heures": "2"}, format="json")
        self.client.post(f"{API}pointages/", {"benevole": self.awa.id, "date": "2026-03-12", "heures": "1"}, format="json")
        valeur = self.client.get(f"{API}valorisation/?du=2026-01-01&au=2026-12-31").data
        self.assertEqual([(l["code"], l["heures"], l["valeur"], l["benevoles"]) for l in valeur["lignes"]],
                         [(self.projet.code, 5.5, 13_000, 1), (None, 1.0, 3_000, 1)])  # 3,5 × 2 000 + 2 × 3 000
        self.assertEqual((valeur["heures"], valeur["valeur"]), (6.5, 16_000))
        self.assertEqual(self.client.get(f"{API}valorisation/?du=2026-04-01&au=2026-03-01").status_code, 400)
        attestation = self.client.get(f"{API}attestation/{self.awa.id}/?du=2026-03-01&au=2026-03-31").data
        self.assertEqual((attestation["heures"], [a["role"] for a in attestation["affectations"]]), (3.0, ["Animatrice"]))
        self.assertEqual(self.client.get(f"{API}attestation/{self.awa.id}/?du=2026-01-01&au=2026-01-31").data["affectations"], [])

    def test_controles_de_saisie(self):
        reponse = self.client.post(f"{API}affectations/", {"benevole": self.awa.id, "projet": self.autre.id, "activite": self.activite.id,
                                                           "debut": "2026-02-01"}, format="json")
        self.assertContains(reponse, "autre projet", status_code=400)
        self.assertContains(self.client.post(f"{API}pointages/", {"benevole": self.awa.id, "date": "2026-02-10", "heures": "25"}, format="json"),
                            "24 heures", status_code=400)
        yao = Benevole.objects.create(nom="Yao")
        affectation = Affectation.objects.create(benevole=yao, projet=self.projet, debut=J(2026, 1, 1))
        reponse = self.client.post(f"{API}pointages/", {"benevole": self.awa.id, "affectation": affectation.id, "date": "2026-02-10", "heures": "2"}, format="json")
        self.assertContains(reponse, "autre bénévole", status_code=400)

    def test_suppression_et_fiche(self):
        Pointage.objects.create(benevole=self.awa, date=J(2026, 2, 1), heures=2, taux=2_000)
        self.assertContains(self.client.delete(f"{API}benevoles/{self.awa.id}/"), "passez-le inactif", status_code=400)
        self.indemnite(J(2026, 2, 5), 5_000)
        fiche = self.client.get(f"{API}benevoles/{self.awa.id}/").data
        self.assertEqual((fiche["heures"], len(fiche["indemnites"]), len(fiche["pointages"])), (2.0, 1, 1))
        yao = Benevole.objects.create(nom="Yao")
        self.assertEqual(self.client.delete(f"{API}benevoles/{yao.id}/").status_code, 204)

    def test_droits(self):
        self.connecter("finances")
        self.assertEqual(self.client.post(f"{API}benevoles/", {"nom": "Test"}, format="json").status_code, 403)
        self.assertEqual(self.client.post(f"{API}indemnites/", {"benevole": self.awa.id, "date": "2026-02-01", "nature": "transport",
                                                                 "montant": 5_000}, format="json").status_code, 201)
        self.assertEqual(self.client.put(f"{API}reglage/", {"taux_horaire": 1}, format="json").status_code, 403)
        self.connecter("responsable")
        self.assertEqual(self.client.post(f"{API}benevoles/", {"nom": "Test"}, format="json").status_code, 201)
        self.assertEqual(self.client.post(f"{API}indemnites/", {"benevole": self.awa.id, "date": "2026-02-01", "nature": "transport",
                                                                 "montant": 5_000}, format="json").status_code, 403)
        self.connecter("terrain")
        self.assertEqual(self.client.get(f"{API}benevoles/").status_code, 403)
