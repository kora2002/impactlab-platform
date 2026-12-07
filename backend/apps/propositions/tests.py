from datetime import date
from decimal import Decimal

from django.test import TestCase
from rest_framework.test import APIClient

from apps.financements.models import Bailleur
from apps.programmes.models import Programme
from apps.users.models import Utilisateur

from . import calculs
from .models import LigneBudget, Modele, Proposition, SectionModele

API = "/api/propositions/"
J = date


class PropositionsTests(TestCase):

    def setUp(self):
        self.programme = Programme.objects.create(nom="Going Beyond", type="incubation", date_debut=J(2026, 1, 1))
        self.bailleur = Bailleur.objects.create(nom="Fondation Test", type="fondation")
        self.comptes = {r: Utilisateur.objects.create(username=r, role=r) for r in ("direction", "responsable", "finances", "merl", "terrain")}
        self.client = APIClient()
        self.connecter("responsable")

    def connecter(self, role):
        self.client.force_authenticate(self.comptes[role])

    def creer(self, **autres):
        r = self.client.post(f"{API}propositions/", {"intitule": "Emploi des jeunes", "bailleur": self.bailleur.id,
                                                      "programme": self.programme.id, **autres}, format="json")
        self.assertEqual(r.status_code, 201, r.data)
        return Proposition.objects.get(pk=r.data["id"])

    def action(self, p, action, **donnees):
        return self.client.post(f"{API}propositions/{p.id}/{action}/", donnees, format="json")

    def preparer(self, p):
        """Sections remplies et validées, une ligne de budget, critères cochés : prête pour le circuit."""
        for s in p.sections.all():
            s.texte, s.validee_par, s.date_validation = "Texte de la section", self.comptes["responsable"], J(2026, 12, 1)
            s.save()
        LigneBudget.objects.create(proposition=p, categorie="activites", libelle="Ateliers", activite="Formation", quantite=2, cout_unitaire=500_000)
        p.criteres.update(coche=True)

    def test_sections_standard_ou_du_modele(self):
        p = self.creer()
        self.assertEqual(p.reference[:9], f"PROP-{date.today().year}")
        self.assertEqual(p.sections.count(), 8)
        self.assertEqual(p.criteres.count(), 4)
        modele = Modele.objects.create(nom="Format court", criteres="Lettre de soutien\n\nBudget en euros")
        SectionModele.objects.create(modele=modele, ordre=2, titre="Résumé", limite=5)
        SectionModele.objects.create(modele=modele, ordre=1, titre="Contexte", limite=20, unite="caracteres")
        p2 = self.creer(modele=modele.id)
        self.assertEqual([s.titre for s in p2.sections.all()], ["Contexte", "Résumé"])
        self.assertEqual(p2.criteres.count(), 6)
        self.assertEqual(self.client.patch(f"{API}propositions/{p2.id}/", {"modele": None}, format="json").status_code, 400)

    def test_compteur_limite_et_verrouillage(self):
        modele = Modele.objects.create(nom="Format court")
        SectionModele.objects.create(modele=modele, titre="Résumé", limite=3)
        s = self.creer(modele=modele.id).sections.get()
        url = f"{API}sections/{s.id}/"
        self.assertEqual(self.client.post(f"{url}valider/").status_code, 400)  # vide
        r = self.client.patch(url, {"texte": "un  deux trois quatre"}, format="json")
        self.assertEqual((r.data["compte"], r.data["depasse"]), (4, True))
        self.assertIn("limite de 3 mots", self.client.post(f"{url}valider/").data["detail"])
        self.client.patch(url, {"texte": "un deux trois"}, format="json")
        self.connecter("merl")
        self.assertEqual(self.client.post(f"{url}valider/").status_code, 403)
        self.connecter("responsable")
        self.assertIsNotNone(self.client.post(f"{url}valider/").data["date_validation"])
        self.assertEqual(self.client.patch(url, {"texte": "autre"}, format="json").status_code, 400)  # verrouillée
        self.client.post(f"{url}deverrouiller/")
        self.assertEqual(self.client.patch(url, {"texte": "autre"}, format="json").status_code, 200)

    def test_budget(self):
        p = self.creer(taux_indirects="7", devise="EUR", taux_change="655.957")
        r = self.client.post(f"{API}lignes/", {"proposition": p.id, "libelle": "Formateur", "categorie": "honoraires", "quantite": "2.5",
                                               "cout_unitaire": 100_000, "cofinance": 50_000}, format="json")
        self.assertEqual(r.data["montant"], 250_000)
        LigneBudget.objects.create(proposition=p, libelle="Salle", quantite=1, cout_unitaire=750_000)
        b = calculs.budget(p)
        self.assertEqual((b["directs"], b["indirects"], b["total"], b["cofinancement"], b["demande"]), (1_000_000, 70_000, 1_070_000, 50_000, 1_020_000))
        self.assertEqual(b["en_devise"]["total"], 1631.2)  # 1 070 000 / 655,957

    def test_budget_cofinancement_arrondi(self):
        p = self.creer()
        r = self.client.post(f"{API}lignes/", {"proposition": p.id, "libelle": "X", "quantite": "2.5", "cout_unitaire": 100_001, "cofinance": 250_003},
                             format="json")
        self.assertEqual((r.status_code, r.data["montant"]), (201, 250_003))  # 250 002,5 arrondi au franc supérieur
        r = self.client.post(f"{API}lignes/", {"proposition": p.id, "libelle": "X", "quantite": "1", "cout_unitaire": 10, "cofinance": 11}, format="json")
        self.assertEqual(r.status_code, 400)

    def test_controles_automatiques(self):
        modele = Modele.objects.create(nom="Format", plafond_indirects=Decimal("5"))
        SectionModele.objects.create(modele=modele, titre="Analyse genre")
        p = self.creer(modele=modele.id, plafond=900_000, taux_indirects="10")
        LigneBudget.objects.create(proposition=p, categorie="activites", libelle="Atelier", quantite=1, cout_unitaire=1_000_000)
        etat = {c["code"]: c["ok"] for c in calculs.controles(p)}
        self.assertEqual(etat, {"sections": False, "limites": True, "genre": False, "risques": False, "suivi": False,
                                "budget": True, "activites": False, "plafond": False, "indirects": False})

    def test_circuit_complet_avec_renvoi(self):
        p = self.creer()
        self.assertIn("validées", self.action(p, "transmettre").data["detail"])
        self.preparer(p)
        self.assertEqual(self.action(p, "transmettre").data["statut"], "programmes")
        self.assertEqual(self.client.patch(f"{API}propositions/{p.id}/", {"intitule": "Autre"}, format="json").status_code, 400)
        self.assertEqual(self.client.post(f"{API}lignes/", {"proposition": p.id, "libelle": "X", "cout_unitaire": 1}, format="json").status_code, 400)
        self.connecter("finances")
        self.assertEqual(self.action(p, "approuver").status_code, 403)  # étape du Responsable Programmes
        self.connecter("responsable")
        self.assertEqual(self.action(p, "approuver").data["statut"], "raf")
        self.connecter("finances")
        self.assertEqual(self.action(p, "renvoyer").status_code, 400)  # commentaire obligatoire
        self.assertEqual(self.action(p, "renvoyer", commentaire="Revoir les coûts").data["statut"], "redaction")
        self.connecter("responsable")
        self.action(p, "transmettre")
        self.action(p, "approuver")
        self.connecter("finances")
        self.assertEqual(self.action(p, "approuver").data["statut"], "de")
        self.connecter("direction")
        r = self.action(p, "valider")
        self.assertEqual(r.data["statut"], "validee")
        self.assertEqual([a["decision"] for a in r.data["avis"]], ["transmise", "approuvee", "renvoyee", "transmise", "approuvee", "approuvee", "validee"])

    def test_validation_de_et_soumission(self):
        p = self.creer()
        self.preparer(p)
        p.statut = "de"
        p.save()
        critere = p.criteres.first()
        self.connecter("direction")
        self.client.patch(f"{API}criteres/{critere.id}/", {"coche": False}, format="json")
        self.assertIn("Critère non coché", self.action(p, "valider").data["detail"])
        r = self.client.patch(f"{API}criteres/{critere.id}/", {"coche": True}, format="json")
        self.assertEqual(r.data["coche_par"], self.comptes["direction"].id)
        self.assertEqual(self.action(p, "soumettre").status_code, 400)  # pas encore validée
        self.assertEqual(self.action(p, "valider").data["statut"], "validee")
        r = self.action(p, "soumettre")
        self.assertEqual((r.data["statut"], r.data["date_soumission"]), ("soumise", date.today().isoformat()))
        self.assertEqual([a["decision"] for a in r.data["avis"]], ["validee", "soumise"])
        self.assertEqual(self.action(p, "abandonner").status_code, 400)

    def test_conversion_en_projet(self):
        p = self.creer(taux_indirects="10", debut_prevu="2027-01-01", fin_prevue="2027-12-31")
        self.preparer(p)
        LigneBudget.objects.create(proposition=p, categorie="personnel", libelle="Coordinatrice", quantite=12, cout_unitaire=100_000, cofinance=200_000)
        LigneBudget.objects.create(proposition=p, categorie="activites", libelle="Kits", activite="Formation", quantite=1, cout_unitaire=300_000)
        Proposition.objects.filter(pk=p.pk).update(statut="soumise")
        self.connecter("responsable")
        self.assertEqual(self.action(p, "retenir").status_code, 403)
        self.connecter("direction")
        self.assertEqual(self.action(p, "retenir").data["statut"], "retenue")
        p.refresh_from_db()
        projet = p.projet
        self.assertEqual((projet.budget, projet.phase, projet.type_financement, projet.date_debut), (2_750_000, "demarrage", "cofinancement", J(2027, 1, 1)))
        convention = projet.financements.get()
        self.assertEqual((convention.bailleur, convention.montant_prevu, convention.convention_ref), (self.bailleur, 2_550_000, p.reference))
        self.assertEqual([(l.code, l.libelle, l.montant_prevu) for l in projet.lignes_budgetaires.all()],
                         [("01", "Ateliers", 1_000_000), ("02", "Kits", 300_000), ("03", "Coordinatrice", 1_200_000), ("04", "Frais indirects", 250_000)])
        self.assertEqual([a.libelle for a in projet.activites.all()], ["Formation"])

    def test_rejet_et_droits(self):
        p = self.creer()
        Proposition.objects.filter(pk=p.pk).update(statut="soumise")
        self.connecter("direction")
        self.assertEqual(self.action(p, "rejeter", motifs_rejet="Hors priorités").status_code, 400)
        r = self.action(p, "rejeter", motifs_rejet="Hors priorités", lecons="Mieux cibler l'appel")
        self.assertEqual((r.data["statut"], r.data["lecons"]), ("rejetee", "Mieux cibler l'appel"))
        self.connecter("terrain")
        self.assertEqual(self.client.get(f"{API}propositions/").status_code, 403)
        self.connecter("merl")
        self.assertEqual(self.client.get(f"{API}propositions/").data[0]["demande"], 0)
        self.assertEqual(self.client.post(f"{API}contenus/", {"titre": "Présentation", "texte": "IMPACT'LAB"}, format="json").status_code, 403)
        self.connecter("responsable")
        self.assertEqual(self.client.post(f"{API}contenus/", {"titre": "Présentation", "texte": "IMPACT'LAB"}, format="json").status_code, 201)
        choix = self.client.get(f"{API}choix/").data
        self.assertEqual(([b["nom"] for b in choix["bailleurs"]], len(choix["contributeurs"])), (["Fondation Test"], 4))
