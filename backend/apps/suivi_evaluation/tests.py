from datetime import date
from types import SimpleNamespace as Objet

from django.test import SimpleTestCase, TestCase
from rest_framework.test import APIClient

from apps.planification.models import Action
from apps.planification.tests import plan_demo
from apps.programmes.models import Programme
from apps.projets.models import Intervenant, Projet
from apps.users.models import Utilisateur

from . import calculs
from .models import Echeance, Evaluation, LignePlan, PlanSE, Retour
from .views import projets_suivis

AUJOURD_HUI = date(2026, 12, 4)
M = 1_000_000


def demo():
    """Trois projets : P1 sur 18 mois rattaché aux actions A et B du plan de démonstration, P2 sur 6 mois, P3 sans fin."""
    plan_demo()
    igbs = Programme.objects.create(nom="IGBS", type="insertion", date_debut=date(2026, 1, 1))
    p1 = Projet.objects.create(programme=igbs, intitule="Insertion à Bouaké", date_debut=date(2026, 2, 1),
                               date_fin=date(2027, 7, 31), budget=12 * M)
    p1.actions.set(Action.objects.filter(libelle__in=["Action A", "Action B"]))
    p2 = Projet.objects.create(programme=igbs, intitule="Pilote court", date_debut=date(2026, 9, 1),
                               date_fin=date(2027, 2, 28))
    p3 = Projet.objects.create(programme=igbs, intitule="Sans fin connue", date_debut=date(2026, 10, 1))
    Intervenant.objects.create(nom="Awa Koné")
    return p1, p2, p3


class CalendrierTests(SimpleTestCase):

    def test_budget_par_defaut(self):
        self.assertEqual(calculs.budget_par_defaut(12_345_678), 617_284)

    def test_dates_d_un_projet_de_18_mois(self):
        self.assertEqual(calculs.dates_calendrier(date(2026, 2, 1), date(2027, 7, 31)), {
            "plan_se": date(2026, 2, 1), "reference": date(2026, 5, 1), "mi_parcours": date(2026, 10, 31),
            "finale": date(2027, 7, 31), "impact_12": date(2028, 7, 31), "impact_24": date(2029, 7, 31),
            "impact_36": date(2030, 7, 31),
        })

    def test_pas_de_mi_parcours_sous_12_mois_ni_de_fin_sans_date_de_fin(self):
        self.assertNotIn("mi_parcours", calculs.dates_calendrier(date(2026, 9, 1), date(2027, 2, 28)))
        self.assertEqual(list(calculs.dates_calendrier(date(2026, 10, 1), None)), ["plan_se", "reference"])

    def test_etat_d_une_echeance(self):
        def etat(prevue, realisee=None):
            return calculs.etat_echeance(Objet(date_prevue=prevue, date_realisee=realisee), AUJOURD_HUI)

        self.assertEqual([etat(date(2026, 11, 1)), etat(date(2026, 12, 20)), etat(date(2027, 3, 1)),
                          etat(date(2026, 11, 1), date(2026, 11, 3))],
                         ["en_retard", "proche", "a_venir", "realisee"])

    def test_note_et_taux(self):
        self.assertEqual(calculs.note_moyenne({"pertinence": {"note": 3}, "efficacite": {"note": 2},
                                               "impact": {"note": None}}), 2.5)
        self.assertIsNone(calculs.note_moyenne({}))
        recommandations = [Objet(reponse=r, statut=s) for r, s in [
            ("acceptee", "realisee"), ("partielle", "en_cours"), ("acceptee", "abandonnee"),
            ("rejetee", "a_lancer"), ("en_attente", "a_lancer")]]
        self.assertEqual(calculs.taux_mise_en_oeuvre(recommandations), 0.5)

    def test_retards_et_delais_des_retours(self):
        recu = Objet(date_reception=date(2026, 11, 10), statut="recu", date_reponse=None)
        recent = Objet(date_reception=date(2026, 11, 25), statut="en_traitement", date_reponse=None)
        repondu = Objet(date_reception=date(2026, 11, 10), statut="repondu", date_reponse=date(2026, 11, 22))
        self.assertEqual([calculs.retour_en_retard(r, AUJOURD_HUI) for r in (recu, recent, repondu)], [True, False, False])
        self.assertEqual(calculs.delai_reponse(repondu), 12)


class PlanTests(TestCase):

    def setUp(self):
        self.p1, self.p2, self.p3 = demo()

    def test_generation_du_calendrier_sans_ecraser_les_dates_modifiees(self):
        self.assertEqual(calculs.generer_calendrier(self.p1), 7)
        self.assertEqual(calculs.generer_calendrier(self.p2), 6)
        Echeance.objects.filter(projet=self.p1, type="reference").update(date_prevue=date(2026, 6, 15))
        self.assertEqual(calculs.generer_calendrier(self.p1), 0)
        self.assertEqual(Echeance.objects.get(projet=self.p1, type="reference").date_prevue, date(2026, 6, 15))

    def test_lignes_generees_depuis_les_indicateurs_du_projet(self):
        plan = PlanSE.objects.create(projet=self.p1)
        self.assertEqual(calculs.generer_lignes(plan), 2)
        self.assertEqual(calculs.generer_lignes(plan), 0)
        self.assertEqual({(l.libelle, l.valeur_reference, l.cible) for l in plan.lignes.all()},
                         {("Jeunes formés", 100, 500), ("Taux de survie à 3 ans", None, 80)})

    def test_controles_du_plan(self):
        plan = PlanSE.objects.create(projet=self.p1)
        calculs.generer_lignes(plan)
        LignePlan.objects.filter(libelle="Jeunes formés").update(
            methode="registre", source="Listes de présence", frequence="mensuelle",
            responsable=Intervenant.objects.get())
        self.p1.actions.add(Action.objects.get(libelle="Action C"))
        anomalies = calculs.controles_plan(PlanSE.objects.get(pk=plan.pk))
        self.assertEqual({a["detail"] for a in anomalies}, {"Taux de survie à 3 ans", "Financements levés"})
        self.assertEqual(sum(a["detail"] == "Taux de survie à 3 ans" for a in anomalies), 5)
        self.assertIn({"type": "Indicateur du projet absent du plan", "detail": "Financements levés"}, anomalies)

    def test_tableau_de_bord(self):
        plan = PlanSE.objects.create(projet=self.p1, statut="soumis")
        calculs.generer_lignes(plan)
        calculs.generer_calendrier(self.p1)
        evaluation = Evaluation.objects.create(projet=self.p1, intitule="Revue à mi-parcours", type="mi_parcours")
        evaluation.recommandations.create(libelle="Renforcer le suivi", reponse="acceptee", echeance=date(2026, 11, 1))
        Retour.objects.create(date_reception=date(2026, 11, 10), projet=self.p1, objet="Retard des indemnités")
        lignes = {l["code"]: l for l in calculs.tableau_de_bord(projets_suivis(), AUJOURD_HUI)}
        p1, p3 = lignes[self.p1.code], lignes[self.p3.code]
        self.assertEqual((p1["plan"], p1["lignes"], p1["anomalies"]), ("soumis", 2, 9))
        # échéances passées au 04/12/2026 : plan de S&E (01/02), référence (01/05), mi-parcours (31/10)
        self.assertEqual((p1["echeances_en_retard"], p1["prochaine_echeance"]["type"]), (3, "finale"))
        self.assertEqual((p1["recommandations_ouvertes"], p1["recommandations_en_retard"]), (1, 1))
        self.assertEqual((p1["retours_ouverts"], p1["retours_en_retard"]), (1, 1))
        self.assertEqual((p3["plan"], p3["prochaine_echeance"]), (None, None))


class ApiTests(TestCase):

    def setUp(self):
        self.p1, _, _ = demo()
        self.client = APIClient()
        self.connecter("responsable")

    def connecter(self, role):
        compte, _ = Utilisateur.objects.get_or_create(username=role, defaults={"role": role})
        self.client.force_authenticate(compte)

    def test_droits_par_role(self):
        retour = {"date_reception": "2026-11-20", "objet": "Question sur la formation", "type": "question"}
        self.connecter("terrain")
        self.assertEqual(self.client.get("/api/suivi-evaluation/tableau-de-bord/").status_code, 403)
        self.connecter("finances")
        self.assertEqual(self.client.get("/api/suivi-evaluation/tableau-de-bord/").status_code, 200)
        self.assertEqual(self.client.post("/api/suivi-evaluation/retours/", retour).status_code, 403)
        self.connecter("merl")
        self.assertEqual(self.client.post("/api/suivi-evaluation/retours/", retour).status_code, 201)

    def test_circuit_de_validation_du_plan(self):
        cree = self.client.post("/api/suivi-evaluation/plans/", {"projet": self.p1.pk})
        self.assertEqual((cree.status_code, cree.data["budget"]), (201, 600_000))
        url = f"/api/suivi-evaluation/plans/{cree.data['id']}/"
        self.assertEqual(self.client.post(f"{url}soumettre/").status_code, 400)  # aucune ligne
        self.client.post(f"{url}generer-lignes/")
        self.assertEqual(self.client.post(f"{url}soumettre/").data["statut"], "soumis")
        self.assertEqual(self.client.post(f"{url}valider-se/").status_code, 403)
        self.connecter("merl")
        self.assertEqual(self.client.post(f"{url}valider-se/").data["statut"], "valide_se")
        self.assertEqual(self.client.post(f"{url}valider-de/").status_code, 403)
        self.connecter("direction")
        valide = self.client.post(f"{url}valider-de/").data
        self.assertEqual((valide["statut"], valide["date_validation_de"] is not None), ("valide_de", True))
        self.assertEqual(self.client.post(f"{url}soumettre/").status_code, 400)  # pas depuis « validé »

        ligne = LignePlan.objects.first()
        self.assertEqual(self.client.patch(f"/api/suivi-evaluation/lignes/{ligne.pk}/", {"source": "Registre"}).status_code, 400)
        self.assertEqual(self.client.post(f"{url}renvoyer/").data["statut"], "brouillon")
        self.assertEqual(self.client.patch(f"/api/suivi-evaluation/lignes/{ligne.pk}/", {"source": "Registre"}).status_code, 200)

    def test_fiche_projet_et_calendrier(self):
        self.client.post("/api/suivi-evaluation/echeances/generer/", {"projet": self.p1.pk})
        fiche = self.client.get(f"/api/suivi-evaluation/projets/{self.p1.pk}/").data
        self.assertEqual((fiche["plan"], len(fiche["echeances"])), (None, 7))
        self.assertEqual({e["type"] for e in fiche["echeances"]} >= {"reference", "mi_parcours"}, True)
        toutes = self.client.get("/api/suivi-evaluation/echeances/").data
        self.assertEqual((len(toutes), toutes[0]["projet_code"]), (7, self.p1.code))

    def test_evaluation_criteres_et_reponse_de_la_direction(self):
        url = "/api/suivi-evaluation/evaluations/"
        base = {"projet": self.p1.pk, "intitule": "Évaluation finale", "type": "finale"}
        self.assertEqual(self.client.post(url, {**base, "criteres": {"pertinence": {"note": 5}}}, format="json").status_code, 400)
        self.assertEqual(self.client.post(url, {**base, "criteres": {"elegance": {"note": 3}}}, format="json").status_code, 400)
        cree = self.client.post(url, {**base, "criteres": {"pertinence": {"note": 4, "commentaire": "Très pertinent"},
                                                            "efficience": {"note": 2}}}, format="json")
        self.assertEqual(cree.status_code, 201)
        reco = {"evaluation": cree.data["id"], "libelle": "Réduire les coûts logistiques", "reponse": "rejetee"}
        self.assertEqual(self.client.post("/api/suivi-evaluation/recommandations/", reco).status_code, 400)
        self.assertEqual(self.client.post("/api/suivi-evaluation/recommandations/",
                                          {**reco, "motif": "Coûts déjà au plancher"}).status_code, 201)
        fiche = self.client.get(f"{url}{cree.data['id']}/").data
        self.assertEqual((fiche["note"], len(fiche["recommandations"])), (3, 1))

    def test_date_de_reponse_posee_au_passage_en_repondu(self):
        retour = Retour.objects.create(date_reception=date(2026, 11, 20), objet="Plainte sur les horaires")
        self.client.patch(f"/api/suivi-evaluation/retours/{retour.pk}/", {"statut": "repondu", "reponse": "Horaires revus"})
        retour.refresh_from_db()
        self.assertIsNotNone(retour.date_reponse)
