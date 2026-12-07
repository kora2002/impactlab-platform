from datetime import date

from django.test import TestCase
from rest_framework.test import APIClient

from apps.users.models import Utilisateur

from . import calculs
from .models import Membre, Paiement, Sanction

J = date


def membre(nom, categorie="adherent", type_="physique", adhesion=J(2025, 2, 1), numero=None, statut="actif", **champs):
    return Membre.objects.create(nom=nom, categorie=categorie, type=type_, statut=statut, date_adhesion=adhesion,
                                 numero=numero, **champs)


def cotisation(m, annee, montant, jour):
    return Paiement.objects.create(membre=m, nature="cotisation", annee=annee, montant=montant, date=jour)


def demo():
    """Awa (adhérente), Koffi (fondateur), ONG Alpha (personne morale), Mme Honneur, Yao (démission au 30/06/2026)."""
    awa = membre("Awa", numero="M-0001")
    Paiement.objects.create(membre=awa, nature="adhesion", annee=2025, montant=10_000, date=J(2025, 2, 1))
    cotisation(awa, 2025, 30_000, J(2025, 2, 1))
    cotisation(awa, 2026, 30_000, J(2026, 5, 10))
    Sanction.objects.create(membre=awa, type="suspension", motif="Absences répétées", statut="prononcee",
                            date_saisine=J(2026, 8, 1), date_decision=J(2026, 9, 1), fin_suspension=J(2026, 12, 31))
    koffi = membre("Koffi", categorie="fondateur", adhesion=J(2020, 1, 1), numero="M-0002")
    cotisation(koffi, 2025, 30_000, J(2025, 3, 1))
    ong = membre("ONG Alpha", type_="morale", representant="Fatou Bamba", adhesion=J(2024, 6, 1), numero="M-0003")
    cotisation(ong, 2026, 30_000, J(2026, 2, 1))
    membre("Mme Honneur", categorie="honneur", adhesion=J(2023, 1, 1), numero="M-0004")
    yao = membre("Yao", adhesion=J(2022, 1, 1), numero="M-0005", date_fin=J(2026, 6, 30), statut="demission")
    cotisation(yao, 2026, 30_000, J(2026, 1, 15))
    return {m.nom: m for m in calculs.membres_complets()}


class CotisationsTests(TestCase):

    def setUp(self):
        self.m = demo()

    def a_jour(self, nom, jour):
        return calculs.a_jour(self.m[nom], jour)

    def test_bareme_par_defaut(self):
        self.assertEqual(calculs.bareme(2031), {"droit_adhesion": 10_000, "cotisation_physique": 30_000,
                                                "cotisation_morale": 60_000, "date_limite": J(2031, 3, 31)})
        self.assertEqual([calculs.montant_du(self.m[n], 2026) for n in ("Awa", "ONG Alpha", "Mme Honneur")], [30_000, 60_000, 0])

    def test_a_jour_avec_le_delai_de_grace(self):
        self.assertTrue(self.a_jour("Awa", J(2026, 3, 15)))    # 2026 pas encore payée, 2025 payée, avant le 31 mars
        self.assertFalse(self.a_jour("Awa", J(2026, 4, 15)))   # délai passé, 2026 payée seulement le 10 mai
        self.assertTrue(self.a_jour("Awa", J(2026, 6, 1)))
        self.assertTrue(self.a_jour("Koffi", J(2026, 3, 15)))
        self.assertFalse(self.a_jour("Koffi", J(2026, 4, 15)))
        self.assertFalse(self.a_jour("ONG Alpha", J(2026, 6, 1)))  # 30 000 payés sur 60 000
        self.assertTrue(self.a_jour("Mme Honneur", J(2026, 6, 1)))

    def test_votants_de_l_ag(self):
        def noms(jour):
            return [m.nom for m in calculs.votants(self.m.values(), jour)]

        self.assertEqual(noms(J(2026, 6, 1)), ["Awa", "Yao"])
        self.assertEqual(noms(J(2026, 10, 1)), [])  # Awa suspendue, Yao a démissionné

    def test_appel_de_cotisations(self):
        appel = calculs.appel(2026, self.m.values(), J(2026, 12, 4))
        self.assertEqual({l["nom"]: (l["du"], l["paye"], l["reste"]) for l in appel["lignes"]}, {
            "Awa": (30_000, 30_000, 0), "Koffi": (30_000, 0, 30_000), "ONG Alpha": (60_000, 30_000, 30_000),
            "Yao": (30_000, 30_000, 0)})
        self.assertEqual((appel["du"], appel["paye"], appel["taux"]), (150_000, 90_000, 0.6))


class ApiTests(TestCase):

    def setUp(self):
        self.m = demo()
        self.client = APIClient()
        self.connecter("direction")

    def connecter(self, role):
        compte, _ = Utilisateur.objects.get_or_create(username=role, defaults={"role": role})
        self.client.force_authenticate(compte)

    def action(self, membre_id, action, **corps):
        return self.client.post(f"/api/membres/membres/{membre_id}/{action}/", corps, format="json")

    def test_circuit_d_admission(self):
        refuse = self.client.post("/api/membres/membres/", {"nom": "Ruth", "type": "physique", "categorie": "adherent"}).data
        self.action(refuse["id"], "verifier")
        self.assertEqual(self.action(refuse["id"], "avis-be", avis="defavorable").data["statut"], "avis_be")
        self.assertEqual(self.action(refuse["id"], "agreer").status_code, 400)
        self.assertEqual(self.action(refuse["id"], "refuser").data["statut"], "refusee")

        nouveau = self.client.post("/api/membres/membres/", {"nom": "Mariam", "type": "physique", "categorie": "adherent"}).data
        self.assertEqual(nouveau["statut"], "demande")
        self.action(nouveau["id"], "verifier")
        self.action(nouveau["id"], "avis-be", avis="favorable")
        self.assertEqual(self.action(nouveau["id"], "agreer").data["statut"], "agreee")
        self.assertEqual(self.action(nouveau["id"], "activer").status_code, 400)  # droit d'adhésion non payé
        self.connecter("finances")
        self.client.post("/api/membres/paiements/", {"membre": nouveau["id"], "nature": "adhesion", "annee": 2026,
                                                     "montant": 10_000, "date": "2026-11-02", "mode": "mobile_money"})
        self.connecter("direction")
        active = self.action(nouveau["id"], "activer").data
        self.assertEqual((active["statut"], active["numero"], active["date_adhesion"] is not None), ("actif", "M-0006", True))

    def test_perte_de_qualite_et_radiation(self):
        koffi, ong = self.m["Koffi"], self.m["ONG Alpha"]
        fin = self.action(koffi.id, "fin", nature="demission", date="2026-12-31", motif="Départ à l'étranger").data
        self.assertEqual((fin["statut"], fin["date_fin"]), ("demission", "2026-12-31"))
        sanction = self.client.post("/api/membres/sanctions/", {"membre": ong.id, "type": "radiation", "date_saisine": "2026-10-01",
                                                                "motif": "Violation des valeurs"}).data
        self.client.post(f"/api/membres/sanctions/{sanction['id']}/prononcer/", {"date_decision": "2026-11-20"}, format="json")
        ong.refresh_from_db()
        self.assertEqual((ong.statut, ong.date_fin), ("radiation", J(2026, 11, 20)))

    def test_pas_de_suppression_au_dela_d_une_demande(self):
        self.assertEqual(self.client.delete(f"/api/membres/membres/{self.m['Awa'].id}/").status_code, 400)
        demande = self.client.post("/api/membres/membres/", {"nom": "Essai", "type": "physique", "categorie": "adherent"}).data
        self.assertEqual(self.client.delete(f"/api/membres/membres/{demande['id']}/").status_code, 204)

    def test_numeros_de_recu(self):
        awa = self.m["Awa"].id
        recus = [self.client.post("/api/membres/paiements/", {"membre": awa, "nature": "cotisation", "annee": 2027,
                                                              "montant": 30_000, "date": jour}).data["numero_recu"]
                 for jour in ("2027-01-05", "2027-01-06")]
        self.assertEqual(recus, ["R-2027-0001", "R-2027-0002"])

    def test_droits_par_role(self):
        self.connecter("merl")
        self.assertEqual(self.client.get("/api/membres/membres/").status_code, 403)
        self.connecter("finances")
        self.assertEqual(self.client.get("/api/membres/votants/", {"date": "2026-06-01"}).status_code, 200)
        self.assertEqual(self.client.post("/api/membres/membres/", {"nom": "X", "type": "physique", "categorie": "adherent"}).status_code, 403)
        cotisations = self.client.get("/api/membres/cotisations/", {"annee": 2026}).data
        self.assertEqual(cotisations["taux"], 0.6)
