from datetime import date

from django.test import SimpleTestCase, TestCase
from rest_framework.test import APIClient

from apps.programmes.models import Programme
from apps.projets.models import Projet
from apps.users.models import Utilisateur

from . import regles
from .models import LigneBesoin, LigneBudgetaire, Requisition

API = "/api/decaissements/"


class CalculsTests(SimpleTestCase):

    def test_echeancier_sur_plusieurs_mois_et_changement_d_annee(self):
        besoins = [
            LigneBesoin(designation="Salle", quantite=1, prix_unitaire=50_000, premier_mois=date(2026, 11, 1), nb_mois=3),
            LigneBesoin(designation="Pauses", quantite=20, prix_unitaire=2_500, premier_mois=date(2026, 12, 1), nb_mois=1),
        ]
        self.assertEqual(regles.echeancier(besoins), {"2026-11": 50_000, "2026-12": 100_000, "2027-01": 50_000})
        self.assertEqual(regles.montant_total(besoins), 200_000)

    def test_approbation_renforcee_au_dela_de_50_000(self):
        self.assertEqual([regles.approbations_requises(m) for m in (50_000, 50_001)], [1, 2])


class CircuitTests(TestCase):

    def setUp(self):
        programme = Programme.objects.create(nom="Going Beyond", type="incubation", date_debut=date(2026, 1, 1))
        self.projet = Projet.objects.create(programme=programme, intitule="Going Beyond", date_debut=date(2026, 1, 1))
        self.ligne_1 = LigneBudgetaire.objects.create(projet=self.projet, code="1.1", libelle="Formations", montant_prevu=100_000)
        self.ligne_2 = LigneBudgetaire.objects.create(projet=self.projet, code="1.2", libelle="Logistique", montant_prevu=500_000)
        self.clients = {nom: self.client_pour(nom, role) for nom, role in [
            ("demandeur", "terrain"), ("autre", "terrain"), ("finance", "finances"), ("de", "direction"), ("pca", "direction")]}

    @staticmethod
    def client_pour(nom, role):
        api = APIClient()
        api.force_authenticate(Utilisateur.objects.create_user(nom, password="x", role=role))
        return api

    def demande(self, prix_unitaire=30_000, nb_mois=4):
        reponse = self.clients["demandeur"].post(API + "requisitions/", {
            "projet": self.projet.id, "objet": "Ateliers d'orientation", "besoins": [
                {"designation": "Location de salle", "quantite": 1, "prix_unitaire": prix_unitaire,
                 "premier_mois": "2026-12-15", "nb_mois": nb_mois}]}, format="json")
        self.assertEqual(reponse.status_code, 201, reponse.data)
        return reponse.data

    def agir(self, qui, requisition, action, **donnees):
        return self.clients[qui].post(f"{API}requisitions/{requisition['id']}/{action}/", donnees, format="json")

    def test_circuit_complet_avec_approbation_renforcee(self):
        req = self.demande()  # 30 000 × 4 mois = 120 000 FCFA
        self.assertRegex(req["reference"], r"^REQ-\d{4}-001$")
        self.assertEqual(req["echeancier"], {"2026-12": 30_000, "2027-01": 30_000, "2027-02": 30_000, "2027-03": 30_000})
        self.assertEqual(self.agir("demandeur", req, "soumettre").data["statut"], "soumise")

        # Le demandeur ne vérifie pas sa propre demande, et la somme des imputations doit tomber juste
        self.assertEqual(self.agir("demandeur", req, "verifier", imputations=[]).status_code, 400)
        mauvais = self.agir("finance", req, "verifier", imputations=[{"ligne": self.ligne_2.id, "montant": 100_000}])
        self.assertEqual(mauvais.status_code, 400)

        # 120 000 sur deux lignes, dont 100 000 sur la ligne 1.1 qui en prévoit 100 000 : pas de dérogation
        verifiee = self.agir("finance", req, "verifier", imputations=[
            {"ligne": self.ligne_1.id, "montant": 100_000}, {"ligne": self.ligne_2.id, "montant": 20_000}])
        self.assertEqual(verifiee.data["statut"], "verifiee", verifiee.data)
        self.assertEqual(verifiee.data["imputations"][0]["situation"]["disponible"], 0)

        # Plus de 50 000 FCFA : deux personnes de la Direction, chacune une seule fois
        self.assertEqual(self.agir("de", req, "approuver").data["statut"], "verifiee")
        self.assertEqual(self.agir("de", req, "approuver").status_code, 400)
        approuvee = self.agir("pca", req, "approuver").data
        self.assertEqual(approuvee["statut"], "approuvee")
        self.assertEqual(approuvee["approbations"], {"requises": 2, "obtenues": 2})
        self.assertEqual([d["etape"] for d in approuvee["decisions"]],
                         ["Soumission", "Vérification finance", "Approbation", "Approbation"])
        self.assertEqual(regles.situation(self.ligne_1)["engage"], 100_000)

    def test_depassement_exige_une_derogation_motivee(self):
        req = self.demande()
        self.agir("demandeur", req, "soumettre")
        trop = [{"ligne": self.ligne_1.id, "montant": 120_000}]
        self.assertIn("1.1", str(self.agir("finance", req, "verifier", imputations=trop).data))
        reponse = self.agir("finance", req, "verifier", imputations=trop, commentaire="Révision budgétaire en cours")
        self.assertEqual(reponse.data["statut"], "verifiee")
        self.assertTrue(reponse.data["decisions"][-1]["derogation"])

    def test_renvoi_puis_rejet_avec_motif(self):
        req = self.demande(prix_unitaire=10_000, nb_mois=1)
        self.agir("demandeur", req, "soumettre")
        self.assertEqual(self.agir("finance", req, "renvoyer").status_code, 400)  # motif obligatoire
        self.assertEqual(self.agir("finance", req, "renvoyer", commentaire="Préciser le lieu").data["statut"], "brouillon")
        modifie = self.clients["demandeur"].patch(f"{API}requisitions/{req['id']}/", {"objet": "Atelier à Yopougon"}, format="json")
        self.assertEqual(modifie.data["objet"], "Atelier à Yopougon")
        self.agir("demandeur", req, "soumettre")
        self.agir("finance", req, "verifier", imputations=[{"ligne": self.ligne_2.id, "montant": 10_000}])
        self.assertEqual(self.agir("de", req, "rejeter", commentaire="Hors priorités").data["statut"], "rejetee")
        self.assertEqual(regles.situation(self.ligne_2)["reserve"], 0)

    def test_chacun_voit_ses_demandes_et_ne_modifie_que_son_brouillon(self):
        req = self.demande()
        self.assertEqual(len(self.clients["autre"].get(API + "requisitions/").data), 0)
        self.assertEqual(len(self.clients["finance"].get(API + "requisitions/").data), 1)
        self.agir("demandeur", req, "soumettre")
        refus = self.clients["demandeur"].patch(f"{API}requisitions/{req['id']}/", {"objet": "Autre"}, format="json")
        self.assertEqual(refus.status_code, 400)
        self.assertEqual(Requisition.objects.get().objet, "Ateliers d'orientation")

    def test_lignes_budgetaires_reservees_aux_finances_et_a_la_direction(self):
        nouvelle = {"projet": self.projet.id, "code": "2.1", "libelle": "Communication", "montant_prevu": 80_000}
        self.assertEqual(self.clients["demandeur"].post(API + "lignes/", nouvelle, format="json").status_code, 403)
        self.assertEqual(self.clients["finance"].post(API + "lignes/", nouvelle, format="json").status_code, 201)
