from datetime import date
from io import BytesIO

import openpyxl
from django.test import TestCase
from rest_framework.test import APIClient

from apps.comptabilite.models import Compte, CompteTresorerie, Encaissement, Recette
from apps.programmes.models import Programme
from apps.projets.models import Projet
from apps.users.models import Utilisateur

from . import calculs
from .models import Don, Donateur, Reglage

API = "/api/dons/"
J = date


class DonsTests(TestCase):
    """Seuil d'alerte par défaut : 1 000 000 FCFA."""

    def setUp(self):
        programme = Programme.objects.create(nom="Going Beyond", type="incubation", date_debut=J(2026, 1, 1))
        self.projet = Projet.objects.create(programme=programme, intitule="Projet A", date_debut=J(2026, 1, 1))
        self.awa = Donateur.objects.create(nom="Kouassi", prenom="Awa", adresse="Cocody, Abidjan", email="awa@exemple.ci")
        self.fondation = Donateur.objects.create(type="fondation", nom="Fondation Alpha")
        self.client = APIClient()
        self.connecter("finances")

    def connecter(self, role):
        compte, _ = Utilisateur.objects.get_or_create(username=role, defaults={"role": role})
        self.client.force_authenticate(compte)
        return compte

    def don(self, donateur, montant, **champs):
        corps = {"donateur": donateur.id, "date": "2026-05-10", "forme": "financier", "mode": "mobile_money", "montant": montant, **champs}
        return self.client.post(f"{API}dons/", corps, format="json")

    def test_seuil_et_recette_du_don_financier(self):
        petit = self.don(self.awa, 50_000, projet=self.projet.id).data
        self.assertEqual((petit["numero"], petit["statut"]), ("D-2026-0001", "valide"))
        recette = Recette.objects.get(pk=petit["recette"])
        self.assertEqual((recette.nature, recette.tiers, recette.montant, recette.projet, recette.echeance),
                         ("don", "Awa Kouassi", 50_000, self.projet, J(2026, 5, 10)))
        grand = self.don(self.fondation, 1_000_000).data  # égal au seuil : à vérifier
        self.assertEqual((grand["numero"], grand["statut"], grand["recette"]), ("D-2026-0002", "a_verifier", None))
        nature = self.don(self.awa, 200_000, forme="nature", mode="", type_nature="bien", description="Dix ordinateurs").data
        self.assertEqual((nature["statut"], nature["recette"]), ("valide", None))  # pas de recette pour un don en nature
        self.assertContains(self.don(self.awa, 10_000, forme="nature", mode=""), "bien, d'un service", status_code=400)
        self.assertContains(self.don(self.awa, 10_000, mode=""), "mode de paiement", status_code=400)

    def test_controle_ethique(self):
        don = self.don(self.fondation, 5_000_000).data
        url = f"{API}dons/{don['id']}/"
        self.assertEqual(self.client.post(f"{url}valider/").status_code, 403)  # Finances : pas de contrôle
        self.connecter("direction")
        self.assertContains(self.client.post(f"{url}refuser/"), "motif du refus", status_code=400)
        self.assertEqual(self.client.post(f"{url}annuler/").status_code, 404)
        valide = self.client.post(f"{url}valider/", {"note": "Provenance vérifiée"}, format="json").data
        self.assertEqual((valide["statut"], valide["note_controle"], valide["recette_reference"][:4]), ("valide", "Provenance vérifiée", "REC-"))
        self.assertContains(self.client.post(f"{url}refuser/", {"note": "x"}, format="json"), "déjà été contrôlé", status_code=400)
        refuse = self.don(self.fondation, 2_000_000).data
        self.client.post(f"{API}dons/{refuse['id']}/refuser/", {"note": "Conflit d'intérêts"}, format="json")
        self.assertEqual(Don.objects.get(pk=refuse["id"]).statut, "refuse")
        self.assertFalse(Recette.objects.filter(libelle=f"Don {refuse['numero']}").exists())

    def test_don_controle_fige_et_suppression(self):
        valide = self.don(self.awa, 50_000).data
        url = f"{API}dons/{valide['id']}/"
        self.assertContains(self.client.patch(url, {"montant": 60_000}, format="json"), "ne change plus", status_code=400)
        self.assertEqual(self.client.patch(url, {"description": "Don de soutien"}, format="json").status_code, 200)
        self.assertContains(self.client.delete(url), "reste au registre", status_code=400)
        attente = self.don(self.awa, 3_000_000).data
        self.assertEqual(self.client.patch(f"{API}dons/{attente['id']}/", {"montant": 2_500_000}, format="json").status_code, 200)
        self.assertEqual(self.client.delete(f"{API}dons/{attente['id']}/").status_code, 204)
        self.assertContains(self.client.delete(f"{API}donateurs/{self.awa.id}/"), "ne se supprime pas", status_code=400)
        self.assertEqual(self.client.delete(f"{API}donateurs/{self.fondation.id}/").status_code, 204)

    def test_registre_attestation_et_fonds_affectes(self):
        self.don(self.awa, 50_000, projet=self.projet.id)
        self.don(self.awa, 30_000, date="2025-12-20")
        self.don(self.awa, 4_000_000)  # à vérifier : hors registre
        self.don(self.awa, 200_000, forme="nature", mode="", type_nature="service", projet=self.projet.id)
        attestation = self.client.get(f"{API}attestation/{self.awa.id}/2026/").data
        self.assertEqual((len(attestation["dons"]), attestation["financier"], attestation["nature"]), (2, 50_000, 200_000))
        compte = Compte.objects.create(numero="521100", intitule="Banque", classe=5, imputable=True)
        banque = CompteTresorerie.objects.create(libelle="Banque test", type="banque", compte=compte)
        recette = Don.objects.get(montant=50_000).recette
        Encaissement.objects.create(recette=recette, date=J(2026, 5, 12), montant=50_000, compte_tresorerie=banque, reference="AVIS-1",
                                    auteur=Utilisateur.objects.get(username="finances"))
        synthese = self.client.get(f"{API}synthese/?annee=2026").data
        self.assertEqual((synthese["financier"], synthese["nature"], synthese["donateurs"], synthese["a_verifier"], synthese["seuil"]),
                         (50_000, 200_000, 1, 1, 1_000_000))
        self.assertEqual([(l["financier"], l["encaisse"], l["nature"]) for l in synthese["fonds_affectes"]], [(50_000, 50_000, 200_000)])
        reponse = self.client.get(f"{API}registre/?annee=2026")
        feuille = openpyxl.load_workbook(BytesIO(reponse.content)).active
        self.assertEqual([ligne[0] for ligne in feuille.iter_rows(min_row=4, values_only=True)], ["D-2026-0001", "D-2026-0003"])
        self.assertEqual(feuille.cell(4, 3).value, "Awa Kouassi, Cocody, Abidjan")
        self.assertEqual(self.client.get(f"{API}donateurs/{self.awa.id}/").data["annees"], [2026, 2025])

    def test_seuil_reglable_et_droits(self):
        self.assertEqual(self.client.put(f"{API}reglage/", {"seuil_alerte": 100}, format="json").status_code, 403)
        self.connecter("direction")
        self.assertEqual(self.client.put(f"{API}reglage/", {"seuil_alerte": 100_000}, format="json").data, {"seuil_alerte": 100_000})
        self.assertEqual(self.don(self.awa, 100_000).data["statut"], "a_verifier")
        self.assertEqual(Reglage.objects.count(), 1)
        self.connecter("merl")
        self.assertEqual(self.client.get(f"{API}dons/").status_code, 403)

    def test_recette_don_hors_registre_refusee(self):
        self.connecter("finances")
        reponse = self.client.post("/api/comptabilite/recettes/", {"nature": "don", "tiers": "X", "libelle": "Don", "montant": 1000,
                                                                   "echeance": "2026-05-10"}, format="json")
        self.assertContains(reponse, "registre des dons", status_code=400)

    def test_numero_selon_annee_du_don(self):
        auteur = self.connecter("finances")
        Don.objects.create(donateur=self.awa, date=J(2025, 1, 5), montant=1, mode="especes", auteur=auteur)
        self.assertEqual(Don.objects.create(donateur=self.awa, date=J(2025, 2, 5), montant=1, mode="especes", auteur=auteur).numero,
                         "D-2025-0002")
        self.assertEqual(calculs.seuil(), 1_000_000)
