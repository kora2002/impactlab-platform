from datetime import date

from django.test import TestCase
from rest_framework.test import APIClient

from apps.financements.models import Bailleur, Financement
from apps.planification import calculs as calculs_plan
from apps.planification.models import Action, Indicateur
from apps.planification.tests import plan_demo
from apps.planification.views import plan_complet
from apps.programmes.models import Programme
from apps.users.models import Utilisateur

from . import calculs
from .models import Activite, Intervenant, Projet, Realisation, Tranche
from .views import projets_complets

M = 1_000_000
AUJOURD_HUI = date(2026, 11, 14)


def projet_demo():
    """Projet IGBS 2026 rattaché aux actions A et B du plan de démonstration.

    Trois activités (Formation : 2 tâches, en retard ; Suivi : 20 % ; Lancement : terminée),
    budget 12 M, une convention GIZ de 10 M en deux tranches (6 M reçue, 3 M échue non reçue).
    """
    plan_demo()
    programme = Programme.objects.create(nom="IGBS", type="insertion", date_debut=date(2026, 1, 1))
    awa = Intervenant.objects.create(nom="Awa Koné", fonction="Chargée de projet")
    projet = Projet.objects.create(
        programme=programme, intitule="Insertion des jeunes de Bouaké", chef_projet=awa,
        date_debut=date(2026, 2, 1), date_fin=date(2026, 12, 31), budget=12 * M)
    projet.actions.set(Action.objects.filter(libelle__in=["Action A", "Action B"]))

    formation = projet.activites.create(
        libelle="Formation", date_debut=date(2026, 3, 1), date_fin=date(2026, 6, 30), statut="en_cours", avancement=10)
    formation.taches.create(libelle="Recruter", statut="termine")
    formation.taches.create(libelle="Former", statut="en_cours", avancement=50)
    projet.activites.create(libelle="Suivi", date_fin=date(2026, 12, 15), avancement=20)
    projet.activites.create(libelle="Lancement", date_fin=date(2026, 2, 28), statut="termine")

    giz = Bailleur.objects.create(nom="GIZ", type="agence")
    convention = Financement.objects.create(
        programme=programme, projet=projet, bailleur=giz, montant_prevu=10 * M,
        date_debut=date(2026, 2, 1), convention_ref="GIZ-2026-01")
    Tranche.objects.create(financement=convention, libelle="Avance", date_prevue=date(2026, 3, 1),
                           montant_prevu=6 * M, date_reception=date(2026, 3, 10), montant_recu=6 * M)
    Tranche.objects.create(financement=convention, libelle="Solde", date_prevue=date(2026, 10, 1),
                           montant_prevu=3 * M, condition="Rapport intermédiaire")
    return projet


def fiche(projet):
    return calculs.fiche(projets_complets().get(pk=projet.pk), AUJOURD_HUI)


class CodeProjetTests(TestCase):

    def test_code_genere_par_programme_et_annee(self):
        projet = projet_demo()
        self.assertEqual(projet.code, "IL-GDC-IGBS-2026-01")
        suivant = Projet.objects.create(programme=projet.programme, intitule="Phase 2", date_debut=date(2026, 5, 1))
        self.assertEqual(suivant.code, "IL-GDC-IGBS-2026-02")
        boost = Programme.objects.create(nom="Boost Job Été", type="insertion", date_debut=date(2027, 1, 1))
        autre = Projet.objects.create(programme=boost, intitule="Pilote", date_debut=date(2027, 1, 1))
        self.assertEqual(autre.code, "IL-GDC-BOOSTJOBETE-2027-01")

    def test_code_saisi_conserve(self):
        projet = projet_demo()
        projet.code = "IL-GDC-IGBS-2026-A"
        projet.save()
        self.assertEqual(Projet.objects.get(pk=projet.pk).code, "IL-GDC-IGBS-2026-A")


class ExecutionTests(TestCase):

    def setUp(self):
        self.fiche = fiche(projet_demo())

    def test_avancement_des_activites_et_du_projet(self):
        # Formation : moyenne de ses tâches (100 et 50), pas les 10 % saisis ; Lancement : terminée, donc 100
        avancements = {activite["libelle"]: activite["avancement"] for activite in self.fiche["activites"]}
        self.assertEqual(avancements, {"Formation": 75, "Suivi": 20, "Lancement": 100})
        self.assertEqual(self.fiche["avancement"], 65)

    def test_retard(self):
        # Lancement a une date de fin passée mais elle est terminée ; Suivi finit après le 14/11/2026
        self.assertEqual([a["libelle"] for a in self.fiche["activites"] if a["en_retard"]], ["Formation"])
        self.assertEqual(self.fiche["retards"], 1)


class FinancementTests(TestCase):

    def setUp(self):
        self.projet = projet_demo()
        self.convention = Financement.objects.get(convention_ref="GIZ-2026-01")

    def test_acquis_recu_et_soldes(self):
        finances = fiche(self.projet)["finances"]
        self.assertEqual(
            (finances["acquis"], finances["reste_a_financer"], finances["recu"], finances["solde_a_recevoir"]),
            (10 * M, 2 * M, 6 * M, 4 * M))
        self.assertEqual(finances["conventions"][0]["solde"], 4 * M)
        self.assertEqual([t["echue"] for t in finances["conventions"][0]["tranches"]], [False, True])

    def test_controles(self):
        anomalies = {(a["type"], a["detail"]) for a in fiche(self.projet)["finances"]["anomalies"]}
        self.assertEqual(anomalies, {
            ("Échéancier différent du montant de la convention", "GIZ-2026-01"),   # 9 M planifiés pour 10 M
            ("Tranche échue non reçue", "GIZ-2026-01 — Solde"),
        })
        Projet.objects.filter(pk=self.projet.pk).update(budget=5 * M)
        types = {a["type"] for a in fiche(self.projet)["finances"]["anomalies"]}
        self.assertIn("Financement supérieur au budget", types)

    def test_montant_realise_suit_les_tranches(self):
        self.assertEqual(self.convention.montant_realise, 6 * M)
        solde = self.convention.tranches.get(libelle="Solde")
        solde.montant_recu = 3 * M
        solde.save()
        self.convention.refresh_from_db()
        self.assertEqual(self.convention.montant_realise, 9 * M)
        solde.delete()
        self.convention.refresh_from_db()
        self.assertEqual(self.convention.montant_realise, 6 * M)

    def test_financement_deja_saisi_reste_valide(self):
        # un financement d'avant ce module : ni projet, ni devise, ni taux, ni tranche
        ancien = Financement.objects.create(
            programme=self.projet.programme, bailleur=self.convention.bailleur,
            montant_prevu=2 * M, montant_realise=1 * M, date_debut=date(2025, 1, 1))
        ancien.refresh_from_db()
        self.assertEqual((ancien.projet, ancien.devise, ancien.taux_change), (None, "XOF", 1))
        # rattaché au projet sans tranche, il compte avec son montant réalisé saisi
        Financement.objects.filter(pk=ancien.pk).update(projet=self.projet)
        finances = fiche(self.projet)["finances"]
        self.assertEqual((finances["acquis"], finances["recu"]), (12 * M, 7 * M))


class ClotureTests(TestCase):

    def setUp(self):
        self.projet = projet_demo()
        self.formes = Indicateur.objects.get(libelle="Jeunes formés")             # cumul, cibles 200 puis 300
        self.survie = Indicateur.objects.get(libelle="Taux de survie à 3 ans")    # dernière année, cibles 60 et 80

    def cloturer(self, libelle, jour, valeurs):
        calculs.cloturer(Activite.objects.get(libelle=libelle), jour, valeurs)

    def test_cloture_termine_l_activite_et_enregistre_les_realisations(self):
        self.cloturer("Formation", date(2026, 7, 5), {self.formes.pk: 120})
        formation = Activite.objects.get(libelle="Formation")
        self.assertEqual((formation.statut, formation.date_cloture), ("termine", date(2026, 7, 5)))
        self.assertEqual(Realisation.objects.get(activite=formation).valeur, 120)

    def test_nouvelle_cloture_corrige_ou_supprime_une_realisation(self):
        self.cloturer("Formation", date(2026, 7, 5), {self.formes.pk: 120, self.survie.pk: 40})
        self.cloturer("Formation", date(2026, 7, 5), {self.formes.pk: 130, self.survie.pk: ""})
        self.assertEqual([(r.indicateur_id, r.valeur) for r in Realisation.objects.all()], [(self.formes.pk, 130)])

    def test_indicateur_etranger_au_projet_refuse(self):
        etranger = Indicateur.objects.get(libelle="Financements levés")   # action C, non rattachée au projet
        with self.assertRaises(ValueError):
            self.cloturer("Formation", date(2026, 7, 5), {self.formes.pk: 120, etranger.pk: 5})
        self.assertFalse(Realisation.objects.exists())
        self.assertEqual(Activite.objects.get(libelle="Formation").statut, "en_cours")

    def test_valeur_non_numerique_refusee(self):
        with self.assertRaises(ValueError):
            self.cloturer("Formation", date(2026, 7, 5), {self.formes.pk: "beaucoup"})

    def test_remontee_dans_la_mab(self):
        self.cloturer("Formation", date(2026, 7, 5), {self.formes.pk: 120, self.survie.pk: 40})
        self.cloturer("Suivi", date(2026, 12, 1), {self.formes.pk: 50, self.survie.pk: 55})
        self.cloturer("Lancement", date(2027, 1, 10), {self.formes.pk: 100})
        plan = self.formes.action.axe.objectif.plan
        mab = calculs_plan.mab(plan_complet(plan.pk))
        formes = mab["objectifs"][0]["axes"][0]["actions"][0]["indicateurs"][0]
        survie = mab["objectifs"][1]["axes"][0]["actions"][0]["indicateurs"][0]

        # cumul : les réalisations d'une année s'additionnent
        self.assertEqual(formes["realise"], {2026: 170, 2027: 100})
        self.assertEqual(formes["realise_periode"], 270)
        self.assertAlmostEqual(formes["taux"][2026], 0.85)
        self.assertAlmostEqual(formes["taux_periode"], 0.54)
        self.assertEqual((formes["niveaux"], formes["niveau_periode"]), ({2026: "vert", 2027: "rouge"}, "orange"))

        # dernière année : on retient la dernière valeur saisie, pas la somme
        self.assertEqual((survie["realise"], survie["realise_periode"]), ({2026: 55}, 55))
        self.assertAlmostEqual(survie["taux_periode"], 55 / 80)
        self.assertEqual(survie["niveaux"], {2026: "vert"})

    def test_indicateur_sans_realisation(self):
        plan = self.formes.action.axe.objectif.plan
        formes = calculs_plan.mab(plan_complet(plan.pk))["objectifs"][0]["axes"][0]["actions"][0]["indicateurs"][0]
        self.assertEqual((formes["realise"], formes["realise_periode"], formes["taux"], formes["taux_periode"]),
                         ({}, None, {}, None))

    def test_indicateurs_du_projet(self):
        self.cloturer("Formation", date(2026, 7, 5), {self.formes.pk: 120})
        self.cloturer("Lancement", date(2027, 1, 10), {self.formes.pk: 100})
        indicateurs = fiche(self.projet)["indicateurs"]
        self.assertEqual([(i["libelle"], i["cible_periode"], i["realise"]) for i in indicateurs],
                         [("Jeunes formés", 500, 220), ("Taux de survie à 3 ans", 80, None)])


class ApiTests(TestCase):

    def setUp(self):
        self.projet = projet_demo()
        self.client = APIClient()
        self.connecter("responsable")

    def connecter(self, role):
        compte, _ = Utilisateur.objects.get_or_create(username=role, defaults={"role": role})
        self.client.force_authenticate(compte)

    def test_droits_par_role(self):
        activite = {"projet": self.projet.pk, "libelle": "Atelier"}
        tranche = {"financement": Financement.objects.get().pk, "libelle": "Troisième tranche",
                   "date_prevue": "2026-12-01", "montant_prevu": M}
        self.connecter("terrain")
        self.assertEqual(self.client.get("/api/projets/").status_code, 403)
        self.connecter("merl")
        self.assertEqual(self.client.get("/api/projets/").status_code, 200)
        self.assertEqual(self.client.post("/api/projets/activites/", activite).status_code, 403)
        self.connecter("responsable")
        self.assertEqual(self.client.post("/api/projets/activites/", activite).status_code, 201)
        self.assertEqual(self.client.post("/api/projets/tranches/", tranche).status_code, 403)
        self.assertEqual(self.client.post("/api/projets/intervenants/", {"nom": "Yao Kouassi"}).status_code, 403)
        self.connecter("finances")
        self.assertEqual(self.client.post("/api/projets/tranches/", tranche).status_code, 201)
        self.connecter("direction")
        self.assertEqual(self.client.post("/api/projets/intervenants/", {"nom": "Yao Kouassi"}).status_code, 201)

    def test_creation_d_un_projet(self):
        reponse = self.client.post("/api/projets/", {
            "programme": self.projet.programme_id, "intitule": "Phase 2", "date_debut": "2026-09-01",
            "actions": [Action.objects.get(libelle="Action A").pk]}, format="json")
        self.assertEqual((reponse.status_code, reponse.data["code"]), (201, "IL-GDC-IGBS-2026-02"))

    def test_portefeuille_et_fiche(self):
        ligne, = self.client.get("/api/projets/").data["results"]
        self.assertEqual((ligne["code"], ligne["programme_nom"], ligne["chef_projet_nom"]),
                         ("IL-GDC-IGBS-2026-01", "IGBS", "Awa Koné"))
        self.assertEqual((ligne["avancement"], ligne["acquis"], ligne["recu"]), (65, 10 * M, 6 * M))

        donnees = self.client.get(f"/api/projets/{self.projet.pk}/").data
        self.assertEqual((donnees["code"], len(donnees["activites"])), ("IL-GDC-IGBS-2026-01", 3))
        self.assertEqual([i["libelle"] for i in donnees["indicateurs"]], ["Jeunes formés", "Taux de survie à 3 ans"])
        self.assertEqual(len(donnees["finances"]["conventions"][0]["tranches"]), 2)
        self.assertEqual(len(self.client.get("/api/projets/actions-du-plan/").data), 4)

    def test_cloture_par_l_api(self):
        formation = Activite.objects.get(libelle="Formation")
        url = f"/api/projets/activites/{formation.pk}/cloturer/"
        formes = Indicateur.objects.get(libelle="Jeunes formés")
        etranger = Indicateur.objects.get(libelle="Financements levés")
        reponse = self.client.post(
            url, {"date_cloture": "2026-07-05", "realisations": {str(formes.pk): 120}}, format="json")
        self.assertEqual((reponse.status_code, reponse.data["statut"]), (200, "termine"))
        self.assertEqual(Realisation.objects.get().valeur, 120)
        for corps in ({"realisations": {str(etranger.pk): 5}}, {"realisations": {str(formes.pk): "beaucoup"}},
                      {"realisations": [1, 2]}, {"date_cloture": "hier"}):
            self.assertEqual(self.client.post(url, corps, format="json").status_code, 400, corps)

    def test_date_de_cloture_non_modifiable_hors_cloture(self):
        formation = Activite.objects.get(libelle="Formation")
        self.client.patch(f"/api/projets/activites/{formation.pk}/", {"date_cloture": "2026-01-01", "avancement": 40})
        formation.refresh_from_db()
        self.assertEqual((formation.date_cloture, formation.avancement), (None, 40))
        self.assertEqual(self.client.patch(
            f"/api/projets/activites/{formation.pk}/", {"avancement": 140}).status_code, 400)

    def test_convention_d_un_projet(self):
        self.connecter("finances")
        giz = Bailleur.objects.get().pk
        reponse = self.client.post("/api/financements/", {
            "projet": self.projet.pk, "bailleur": giz, "montant_prevu": 2 * M, "date_debut": "2026-06-01",
            "devise": "EUR", "taux_change": "655.957"})
        self.assertEqual((reponse.status_code, reponse.data["programme"]), (201, self.projet.programme_id))
        # ni programme ni projet : refusé
        self.assertEqual(self.client.post("/api/financements/", {
            "bailleur": giz, "montant_prevu": M, "date_debut": "2026-06-01"}).status_code, 400)
        # le montant réalisé d'une convention qui a des tranches ne se saisit plus à la main
        convention = Financement.objects.get(convention_ref="GIZ-2026-01")
        self.client.patch(f"/api/financements/{convention.pk}/", {"montant_realise": 1})
        convention.refresh_from_db()
        self.assertEqual(convention.montant_realise, 6 * M)
