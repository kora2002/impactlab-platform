from datetime import date

from django.test import TestCase
from rest_framework.test import APIClient

from apps.programmes.models import Programme
from apps.projets.models import Activite, Projet
from apps.users.models import Utilisateur

from . import calculs
from .models import Absence, Agent, AjustementConge, Contrat, FeuilleTemps, LigneTemps

API = "/api/personnel/"
J = date


class PersonnelTests(TestCase):
    """Awa (compte « salarie ») a pour supérieur Yao (compte « chef »). Réglage : 2,2 jours par mois, charges à 0 %."""

    def setUp(self):
        programme = Programme.objects.create(nom="Going Beyond", type="incubation", date_debut=J(2026, 1, 1))
        self.projet = Projet.objects.create(programme=programme, intitule="Projet A", date_debut=J(2026, 1, 1))
        self.activite = Activite.objects.create(projet=self.projet, libelle="Atelier")
        self.comptes = {r: Utilisateur.objects.create(username=n, role=r) for n, r in
                        (("direction", "direction"), ("finances", "finances"), ("chef", "responsable"), ("salarie", "terrain"))}
        self.yao = Agent.objects.create(nom="Yao", compte=self.comptes["responsable"], date_entree=J(2025, 1, 1))
        self.awa = Agent.objects.create(nom="Kouassi", prenom="Awa", compte=self.comptes["terrain"], superieur=self.yao,
                                        date_entree=J(2026, 1, 15))
        self.client = APIClient()
        self.connecter("direction")

    def connecter(self, role):
        self.client.force_authenticate(self.comptes[role])

    def test_matricule_mois_de_service_et_solde(self):
        self.assertEqual((self.yao.matricule, self.awa.matricule), ("P-0001", "P-0002"))
        self.assertEqual(calculs.mois_de_service(self.awa, J(2026, 6, 14)), 4)
        self.assertEqual(calculs.mois_de_service(self.awa, J(2026, 6, 15)), 5)
        AjustementConge.objects.create(agent=self.awa, date=J(2026, 2, 1), jours=3, motif="Reprise")
        for statut in ("validee", "demandee", "refusee"):
            Absence.objects.create(agent=self.awa, type="conge", debut=J(2026, 3, 2), fin=J(2026, 3, 4), jours=3, statut=statut)
        Absence.objects.create(agent=self.awa, type="maladie", debut=J(2026, 4, 1), fin=J(2026, 4, 2), jours=2, statut="validee")
        solde = calculs.solde(self.awa, J(2026, 6, 15), calculs.reglage())
        self.assertEqual((solde["acquis"], solde["pris"], solde["solde"]), (11.0, 3, 11.0))  # 5 × 2,2 + 3 − 3 : seul le congé validé compte
        self.awa.date_sortie = J(2026, 3, 20)
        self.assertEqual(calculs.mois_de_service(self.awa, J(2026, 12, 1)), 2)  # arrêt à la sortie
        self.assertEqual(calculs.jours_ouvrables(J(2026, 12, 5), J(2026, 12, 7)), 2)  # samedi, dimanche, lundi

    def test_demande_et_decision_d_absence(self):
        self.connecter("terrain")
        demande = {"agent": self.awa.id, "type": "conge", "debut": "2026-12-07", "fin": "2026-12-12"}
        absence = self.client.post(f"{API}absences/", demande, format="json").data
        self.assertEqual((absence["jours"], absence["statut"]), (6, "demandee"))
        self.assertContains(self.client.post(f"{API}absences/", {**demande, "debut": "2026-12-10", "fin": "2026-12-15"}, format="json"),
                            "recoupe", status_code=400)
        self.assertContains(self.client.post(f"{API}absences/", {**demande, "debut": "2026-12-13", "fin": "2026-12-13"}, format="json"),
                            "Aucun jour ouvrable", status_code=400)
        self.assertEqual(self.client.post(f"{API}absences/", {**demande, "agent": self.yao.id}, format="json").status_code, 403)
        self.assertEqual(self.client.post(f"{API}absences/{absence['id']}/valider/").status_code, 403)  # pas sa propre demande
        self.connecter("responsable")
        self.assertContains(self.client.post(f"{API}absences/{absence['id']}/refuser/"), "motif", status_code=400)
        self.assertEqual(self.client.post(f"{API}absences/{absence['id']}/valider/").data["statut"], "validee")
        self.assertEqual(self.client.post(f"{API}absences/{absence['id']}/annuler/").status_code, 403)
        self.connecter("terrain")
        self.assertContains(self.client.post(f"{API}absences/{absence['id']}/annuler/"), "déjà été traitée", status_code=400)
        calendrier = self.client.get(f"{API}calendrier/?mois=2026-12").data
        self.assertEqual([(c["agent_nom"], c["type_libelle"]) for c in calendrier], [("Awa Kouassi", "Congé annuel")])

    def test_circuit_de_la_feuille(self):
        self.connecter("terrain")
        feuille = self.client.post(f"{API}feuilles/", {"agent": self.awa.id, "mois": "2026-11-17"}, format="json").data
        self.assertEqual(feuille["mois"], "2026-11-01")
        self.assertContains(self.client.post(f"{API}feuilles/", {"agent": self.awa.id, "mois": "2026-11-01"}, format="json"),
                            "existe déjà", status_code=400)
        self.assertContains(self.client.post(f"{API}feuilles/{feuille['id']}/soumettre/"), "vide", status_code=400)
        ligne = {"feuille": feuille["id"], "projet": self.projet.id, "activite": self.activite.id, "heures": "120"}
        ligne_id = self.client.post(f"{API}lignes/", ligne, format="json").data["id"]
        self.assertContains(self.client.post(f"{API}lignes/", {**ligne, "projet": None}, format="json"), "projet choisi", status_code=400)
        self.client.post(f"{API}lignes/", {"feuille": feuille["id"], "heures": "40"}, format="json")
        self.assertEqual(self.client.post(f"{API}feuilles/{feuille['id']}/soumettre/").data["statut"], "soumise")
        self.assertEqual(self.client.patch(f"{API}lignes/{ligne_id}/", {"heures": "100"}, format="json").status_code, 400)
        self.assertEqual(self.client.post(f"{API}feuilles/{feuille['id']}/valider/").status_code, 403)
        self.connecter("responsable")
        self.assertTrue(self.client.get(f"{API}feuilles/{feuille['id']}/").data["peut_decider"])
        self.assertContains(self.client.post(f"{API}feuilles/{feuille['id']}/rejeter/"), "motif", status_code=400)
        self.client.post(f"{API}feuilles/{feuille['id']}/rejeter/", {"note": "Heures du 12 à revoir"}, format="json")
        self.connecter("terrain")
        self.assertEqual(self.client.patch(f"{API}lignes/{ligne_id}/", {"heures": "100"}, format="json").status_code, 200)
        self.client.post(f"{API}feuilles/{feuille['id']}/soumettre/")
        self.connecter("direction")
        detail = self.client.post(f"{API}feuilles/{feuille['id']}/valider/").data
        self.assertEqual((detail["statut"], detail["heures"], detail["note"]), ("validee", 140.0, ""))

    def test_imputation_au_prorata(self):
        self.client.put(f"{API}reglage/", {"taux_charges": "20"}, format="json")
        Contrat.objects.create(agent=self.awa, type="cdd", poste="Chargée de projet", debut=J(2026, 1, 15), salaire_brut=300_000)
        feuille = FeuilleTemps.objects.create(agent=self.awa, mois=J(2026, 3, 1), statut="validee")
        LigneTemps.objects.create(feuille=feuille, projet=self.projet, heures=100)
        LigneTemps.objects.create(feuille=feuille, heures=50)
        sans_contrat = FeuilleTemps.objects.create(agent=self.yao, mois=J(2026, 3, 1), statut="validee")
        LigneTemps.objects.create(feuille=sans_contrat, projet=self.projet, heures=10)
        FeuilleTemps.objects.create(agent=self.yao, mois=J(2026, 4, 1), statut="soumise").lignes.create(projet=self.projet, heures=99)
        rapport = self.client.get(f"{API}imputation/?du=2026-01&au=2026-12").data
        self.assertEqual([(l["code"], l["heures"], l["cout"], l["agents"]) for l in rapport["lignes"]],
                         [(self.projet.code, 110.0, 240_000, 2), (None, 50.0, 120_000, 1)])  # 360 000 chargés : 2/3 et 1/3
        self.assertEqual((rapport["cout"], rapport["sans_contrat"]), (360_000, ["Yao"]))
        self.assertEqual(self.client.get(f"{API}imputation/?du=2026-05&au=2026-01").status_code, 400)
        self.connecter("responsable")
        self.assertIsNone(self.client.get(f"{API}feuilles/{feuille.id}/").data["cout"])  # le supérieur ne voit pas les salaires

    def test_contrats_et_suppression(self):
        contrat = {"agent": self.awa.id, "type": "cdd", "poste": "Assistante", "debut": "2026-01-15", "fin": "2026-12-31", "salaire_brut": 250_000}
        self.assertEqual(self.client.post(f"{API}contrats/", contrat, format="json").status_code, 201)
        reponse = self.client.post(f"{API}contrats/", {**contrat, "type": "cdi", "debut": "2026-12-01", "fin": None}, format="json")
        self.assertContains(reponse, "chevauche", status_code=400)
        self.assertEqual(self.client.post(f"{API}contrats/", {**contrat, "type": "cdi", "debut": "2027-01-01", "fin": None}, format="json").status_code, 201)
        self.assertEqual(self.client.get(f"{API}agents/").data[0]["type_contrat"], "CDD")
        Absence.objects.create(agent=self.awa, type="autre", debut=J(2026, 2, 2), fin=J(2026, 2, 2), jours=1)
        self.assertContains(self.client.delete(f"{API}agents/{self.awa.id}/"), "date de sortie", status_code=400)

    def test_droits(self):
        self.connecter("finances")
        self.assertEqual(self.client.post(f"{API}agents/", {"nom": "Test", "date_entree": "2026-01-01"}, format="json").status_code, 403)
        self.assertEqual(self.client.get(f"{API}imputation/").status_code, 200)
        self.assertEqual([a["superieur_nom"] for a in self.client.get(f"{API}agents/").data], ["Yao", None])
        self.connecter("responsable")
        self.assertEqual([a["nom"] for a in self.client.get(f"{API}agents/").data], ["Kouassi", "Yao"])  # lui et son équipe
        self.assertEqual(self.client.get(f"{API}agents/{self.awa.id}/").status_code, 404)  # pas la fiche ni le salaire de l'équipe
        self.assertEqual(self.client.get(f"{API}imputation/").status_code, 403)
        self.connecter("terrain")
        self.assertEqual(self.client.get(f"{API}moi/").data["agent"], self.awa.id)
        self.assertEqual(self.client.get(f"{API}agents/{self.awa.id}/").status_code, 200)
        Utilisateur.objects.create(username="autre", role="terrain")
        self.client.force_authenticate(Utilisateur.objects.get(username="autre"))
        self.assertEqual((self.client.get(f"{API}agents/").data, self.client.get(f"{API}moi/").data["agent"]), ([], None))
        self.assertEqual(self.client.post(f"{API}feuilles/", {"agent": self.awa.id, "mois": "2026-11-01"}, format="json").status_code, 403)
        projets = self.client.get(f"{API}projets/").data  # le terrain ne lit pas /api/projets/, mais remplit sa feuille
        self.assertEqual((projets[0]["code"], projets[0]["activites"]), (self.projet.code, [{"id": self.activite.id, "libelle": "Atelier"}]))
