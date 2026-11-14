from io import BytesIO

from django.test import SimpleTestCase, TestCase
from rest_framework.test import APIClient

from apps.users.models import Utilisateur

from . import calculs
from .exports import exporter_mab, exporter_ptba
from .models import PTBA, Action, BudgetAnnuel, CibleAnnuelle, Indicateur, LignePTBA, PlanStrategique
from .views import plan_complet, ptba_complet

M = 1_000_000


def plan_demo():
    """Scénario de démonstration du cahier des charges (§16.4) : 2 objectifs, 3 axes, 4 actions.

    Budgets 2026 : A 10 M, B 5 M, C 4 M, D 1 M ; budget 2027 : A 12 M.
    """
    plan = PlanStrategique.objects.create(
        intitule="Plan stratégique 2026-2030", code="PS-2026", annee_debut=2026, duree=5)
    os1 = plan.objectifs.create(numero=1, libelle="Insertion")
    os2 = plan.objectifs.create(numero=2, libelle="Entrepreneuriat")
    axe1 = os1.axes.create(numero=1, libelle="Formation")
    axe2 = os2.axes.create(numero=2, libelle="Incubation")
    axe3 = os2.axes.create(numero=3, libelle="Financement")
    a = axe1.actions.create(libelle="Action A", departement="Programmes")
    b = axe2.actions.create(libelle="Action B", referent="Awa Koné")
    c = axe3.actions.create(libelle="Action C", departement="Direction Exécutive")
    d = axe3.actions.create(libelle="Action D")  # ni département ni référent, pas d'indicateur
    a.budgets.create(annee=2026, budget=10 * M, financement_exterieur=8 * M, fonds_propres=1 * M)
    a.budgets.create(annee=2027, budget=12 * M, financement_exterieur=6 * M)
    b.budgets.create(annee=2026, budget=5 * M, financement_exterieur=5 * M)
    c.budgets.create(annee=2026, budget=4 * M)
    d.budgets.create(annee=2026, budget=1 * M, financement_exterieur=2 * M)  # financé au-delà du budget
    formes = a.indicateurs.create(libelle="Jeunes formés", unite="jeunes", reference=100)
    formes.cibles.create(annee=2026, valeur=200)
    formes.cibles.create(annee=2027, valeur=300)
    survie = b.indicateurs.create(libelle="Taux de survie à 3 ans", unite="%", agregation="derniere")
    survie.cibles.create(annee=2026, valeur=60)
    survie.cibles.create(annee=2030, valeur=80)
    c.indicateurs.create(libelle="Financements levés")  # sans cible
    return plan


def action(libelle):
    return Action.objects.get(libelle=libelle)


class CibleDePeriodeTests(SimpleTestCase):

    def test_cumul_et_derniere_valeur(self):
        cibles = {2026: 200, 2027: 300}
        self.assertEqual(calculs.cible_periode("cumul", cibles), 500)
        self.assertEqual(calculs.cible_periode("derniere", cibles), 300)
        self.assertIsNone(calculs.cible_periode("cumul", {}))


class MabTests(TestCase):

    def setUp(self):
        self.plan = plan_demo()
        self.mab = calculs.mab(plan_complet(self.plan.pk))

    def test_sous_totaux_par_axe_objectif_et_plan(self):
        os1, os2 = self.mab["objectifs"]
        self.assertEqual(os1["par_annee"][2026]["budget"], 10 * M)
        # l'objectif 2 additionne bien ses deux axes (l'oubli d'un axe est le défaut relevé dans la MAB 2026)
        self.assertEqual([axe["par_annee"][2026]["budget"] for axe in os2["axes"]], [5 * M, 5 * M])
        self.assertEqual(os2["par_annee"][2026]["budget"], 10 * M)
        self.assertEqual(self.mab["totaux"]["par_annee"][2026]["budget"], 20 * M)
        self.assertEqual(self.mab["totaux"]["par_annee"][2028]["budget"], 0)

    def test_cumul_besoin_et_couverture(self):
        totaux = self.mab["totaux"]
        self.assertEqual(totaux["cumul"], {"budget": 32 * M, "financement_exterieur": 21 * M, "fonds_propres": 1 * M})
        self.assertEqual(totaux["besoin"], 10 * M)
        self.assertAlmostEqual(totaux["taux_couverture"], 22 / 32)
        action_a = self.mab["objectifs"][0]["axes"][0]["actions"][0]
        self.assertEqual((action_a["cumul"]["budget"], action_a["besoin"]), (22 * M, 7 * M))

    def test_cibles_de_periode(self):
        formes = self.mab["objectifs"][0]["axes"][0]["actions"][0]["indicateurs"][0]
        survie = self.mab["objectifs"][1]["axes"][0]["actions"][0]["indicateurs"][0]
        self.assertEqual((formes["cible_periode"], survie["cible_periode"]), (500, 80))

    def test_controles(self):
        self.assertEqual({(a["type"], a["action"]) for a in self.mab["anomalies"]}, {
            ("Indicateur sans cible", "Action C"),
            ("Action sans indicateur", "Action D"),
            ("Action sans responsable", "Action D"),
            ("Financement supérieur au budget", "Action D"),
        })

    def test_export_avec_formules_actives(self):
        classeur = exporter_mab(plan_complet(self.plan.pk))
        classeur.save(BytesIO())
        f = classeur["MAB"]
        # rangs : 4 OS1, 5 axe 1, 6 action A, 7 OS2, 8 axe 2, 9 action B, 10 axe 3, 11 action C, 12 action D, 13 total
        self.assertEqual(f["D6"].value, 10 * M)                   # budget 2026 de l'action A, saisi
        self.assertEqual(f["D10"].value, "=D11+D12")              # axe 3 = ses deux actions
        self.assertEqual(f["D7"].value, "=D8+D10")                # objectif 2 = axe 2 + axe 3
        self.assertEqual(f["D13"].value, "=D4+D7")                # plan = les deux objectifs
        self.assertEqual(f["I6"].value, "=SUM(D6:H6)")            # cumul du budget sur les 5 années
        self.assertEqual(f["V6"].value, "=I6-O6-U6")              # besoin à mobiliser
        self.assertEqual(f["W6"].value, '=IF(I6=0,"",(O6+U6)/I6)')


class PtbaTests(TestCase):

    def setUp(self):
        self.plan = plan_demo()
        self.ptba = calculs.generer_ptba(self.plan, 2026)

    def calculer(self):
        return calculs.ptba(ptba_complet(self.ptba.pk))

    def ligne(self, libelle):
        return LignePTBA.objects.get(ptba=self.ptba, action__libelle=libelle)

    def test_generation_reprend_budget_et_financement_de_l_annee(self):
        self.assertEqual(self.ptba.lignes.count(), 4)
        ligne_a = self.ligne("Action A")
        self.assertEqual((ligne_a.activites, ligne_a.financement_exterieur), (10 * M, 8 * M))
        resultat = self.calculer()
        self.assertEqual(resultat["totaux"]["budget"], 20 * M)
        self.assertEqual([o["totaux"]["budget"] for o in resultat["objectifs"]], [10 * M, 10 * M])

    def test_generation_des_autres_annees(self):
        self.assertEqual(calculs.generer_ptba(self.plan, 2027).lignes.count(), 1)     # seule A a un budget
        ptba_2030 = calculs.generer_ptba(self.plan, 2030)                             # B n'a qu'une cible
        self.assertEqual([(l.action.libelle, l.activites) for l in ptba_2030.lignes.all()], [("Action B", 0)])

    def test_regle_d_equilibre(self):
        LignePTBA.objects.filter(pk=self.ligne("Action A").pk).update(
            personnel=5 * M, fonctionnement=1 * M, activites=4 * M)
        resultat = self.calculer()
        self.assertAlmostEqual(resultat["part_fonctionnement"], 0.30)
        self.assertTrue(resultat["regle_respectee"])

        LignePTBA.objects.filter(pk=self.ligne("Action B").pk).update(personnel=5 * M, activites=0)
        resultat = self.calculer()
        self.assertAlmostEqual(resultat["part_fonctionnement"], 0.55)
        self.assertFalse(resultat["regle_respectee"])
        self.assertEqual(resultat["anomalies"][0]["type"], "Règle d'équilibre dépassée")

    def test_ecart_avec_la_mab_et_mois_non_planifies(self):
        LignePTBA.objects.filter(pk=self.ligne("Action C").pk).update(activites=3 * M, mois=[1, 2])
        anomalies = {(a["type"], a["action"], a["detail"]) for a in self.calculer()["anomalies"]}
        self.assertIn(("Écart avec la MAB", "Action C", "-1 000 000 FCFA"), anomalies)
        self.assertIn(("Aucun mois planifié", "Action A", ""), anomalies)
        self.assertNotIn(("Aucun mois planifié", "Action C", ""), anomalies)
        self.assertIn(("Financement supérieur au budget", "Action D", ""), anomalies)

    def test_export_avec_formules_actives(self):
        LignePTBA.objects.filter(pk=self.ligne("Action A").pk).update(mois=[1, 12])
        classeur = exporter_ptba(ptba_complet(self.ptba.pk))
        classeur.save(BytesIO())
        f = classeur["PTBA 2026"]
        self.assertEqual(f["I6"].value, "=SUM(D6:H6)")   # budget de la ligne = somme des 5 natures
        self.assertEqual(f["I7"].value, "=I8+I10")       # objectif 2 = axe 2 + axe 3
        self.assertEqual((f["K6"].value, f["V6"].value, f["L6"].value), ("X", "X", None))  # janvier et décembre


class ApiTests(TestCase):

    def setUp(self):
        self.plan = plan_demo()
        self.client = APIClient()
        self.connecter("responsable")

    def connecter(self, role):
        compte, _ = Utilisateur.objects.get_or_create(username=role, defaults={"role": role})
        self.client.force_authenticate(compte)

    def test_droits_par_role(self):
        nouveau = {"intitule": "Plan 2031-2033", "code": "PS-2031", "annee_debut": 2031, "duree": 3}
        self.connecter("terrain")
        self.assertEqual(self.client.get("/api/planification/plans/").status_code, 403)
        self.connecter("merl")
        self.assertEqual(self.client.get("/api/planification/plans/").status_code, 200)
        self.assertEqual(self.client.post("/api/planification/plans/", nouveau).status_code, 403)
        self.connecter("finances")
        reponse = self.client.post("/api/planification/plans/", nouveau)
        self.assertEqual((reponse.status_code, reponse.data["annees"]), (201, [2031, 2032, 2033]))

    def test_duree_du_plan_entre_3_et_5_ans(self):
        reponse = self.client.post("/api/planification/plans/", {
            "intitule": "Trop long", "code": "PS-X", "annee_debut": 2031, "duree": 6})
        self.assertEqual(reponse.status_code, 400)

    def test_un_seul_plan_en_execution(self):
        autre = PlanStrategique.objects.create(intitule="Autre", code="PS-2", annee_debut=2031, duree=3)
        self.assertEqual(self.client.patch(
            f"/api/planification/plans/{self.plan.pk}/", {"statut": "en_execution"}).status_code, 200)
        self.assertEqual(self.client.patch(
            f"/api/planification/plans/{autre.pk}/", {"statut": "en_execution"}).status_code, 400)

    def test_saisie_d_un_budget(self):
        a = action("Action A")
        reponse = self.client.post("/api/planification/budgets/", {"action": a.pk, "annee": 2026, "budget": 7 * M})
        self.assertEqual(reponse.status_code, 200)
        budget = BudgetAnnuel.objects.get(action=a, annee=2026)
        self.assertEqual((budget.budget, budget.financement_exterieur), (7 * M, 8 * M))  # le reste est inchangé
        self.assertEqual(self.client.post(
            "/api/planification/budgets/", {"action": a.pk, "annee": 2040, "budget": 1}).status_code, 400)
        self.assertEqual(self.client.post(
            "/api/planification/budgets/", {"action": a.pk, "annee": 2026, "budget": -5}).status_code, 400)

    def test_saisie_puis_suppression_d_une_cible(self):
        indicateur = Indicateur.objects.get(libelle="Financements levés")
        url = "/api/planification/cibles/"
        self.client.post(url, {"indicateur": indicateur.pk, "annee": 2028, "valeur": "12.5"})
        self.assertEqual(CibleAnnuelle.objects.get(indicateur=indicateur, annee=2028).valeur, 12.5)
        self.client.post(url, {"indicateur": indicateur.pk, "annee": 2028, "valeur": ""})
        self.assertFalse(CibleAnnuelle.objects.filter(indicateur=indicateur).exists())

    def test_mab_et_export(self):
        mab = self.client.get(f"/api/planification/plans/{self.plan.pk}/mab/").data
        self.assertEqual((mab["plan"]["code"], mab["totaux"]["cumul"]["budget"]), ("PS-2026", 32 * M))
        export = self.client.get(f"/api/planification/plans/{self.plan.pk}/mab/export/")
        self.assertEqual((export.status_code, export["Content-Disposition"]),
                         (200, 'attachment; filename="MAB_PS-2026.xlsx"'))

    def test_cycle_du_ptba(self):
        url = "/api/planification/ptbas/"
        creation = self.client.post(url, {"plan": self.plan.pk, "annee": 2026})
        self.assertEqual(creation.status_code, 201)
        self.assertEqual(self.client.post(url, {"plan": self.plan.pk, "annee": 2026}).status_code, 400)  # déjà là
        self.assertEqual(self.client.post(url, {"plan": self.plan.pk, "annee": 2035}).status_code, 400)  # hors plan
        self.assertEqual(len(self.client.get(url, {"plan": self.plan.pk}).data), 1)

        ptba_id = creation.data["id"]
        matrice = self.client.get(f"{url}{ptba_id}/").data
        self.assertEqual(matrice["totaux"]["budget"], 20 * M)
        ligne_id = matrice["objectifs"][0]["axes"][0]["lignes"][0]["id"]
        modifiee = self.client.patch(f"/api/planification/lignes-ptba/{ligne_id}/", {"mois": [3, 1, 3]}, format="json")
        self.assertEqual(modifiee.data["mois"], [1, 3])
        self.assertEqual(self.client.patch(
            f"/api/planification/lignes-ptba/{ligne_id}/", {"mois": [13]}, format="json").status_code, 400)
        self.assertEqual(self.client.patch(
            f"{url}{ptba_id}/", {"plafond_fonctionnement": 0.35}).data["plafond_fonctionnement"], 0.35)
        self.assertEqual(self.client.get(f"{url}{ptba_id}/export/").status_code, 200)
        self.assertEqual(self.client.delete(f"{url}{ptba_id}/").status_code, 204)
        self.assertFalse(PTBA.objects.exists())
