from datetime import date

from django.test import SimpleTestCase, TestCase
from rest_framework.test import APIClient

from apps.programmes.models import Programme
from apps.projets.models import Intervenant, Projet
from apps.users.models import Utilisateur

from . import calculs
from .models import ActionTraitement, Categorie, Incident, Politique, Recommandation, Risque
from .views import risques_complets, seuils_en_vigueur

AUJOURD_HUI = date(2026, 12, 4)
M = 1_000_000


def categorie(code):
    return Categorie.objects.get(code=code)


def demo():
    """Quatre risques, deux versions de la politique, des incidents, actions et recommandations.

    A (projet, financier) : résiduel 12 le 10/02, puis 16 le 20/08 ; seuil financier 12 dans la politique en vigueur.
    B (organisation, fraude) : résiduel 25 le 30/11. C (organisation, SI) : résiduel 3 le 31/01. D : jamais évalué.
    """
    programme = Programme.objects.create(nom="IGBS", type="insertion", date_debut=date(2026, 1, 1))
    projet = Projet.objects.create(programme=programme, intitule="Insertion des jeunes de Bouaké",
                                   date_debut=date(2026, 2, 1))
    awa = Intervenant.objects.create(nom="Awa Koné")

    ancienne = Politique.objects.create(version="2026-1", date_approbation=date(2026, 1, 15))
    ancienne.seuils.create(categorie=categorie("financier"), score_max=9)
    en_vigueur = Politique.objects.create(version="2026-2", date_approbation=date(2026, 6, 1))
    en_vigueur.seuils.create(categorie=categorie("financier"), score_max=12)

    a = Risque.objects.create(intitule="Retard de décaissement du bailleur", niveau="projet", projet=projet,
                              programme=programme, categorie=categorie("financier"), proprietaire=awa)
    a.evaluations.create(date=date(2026, 2, 10), probabilite_inherente=4, impact_inherent=4,
                         probabilite_residuelle=3, impact_residuel=4)
    a.evaluations.create(date=date(2026, 8, 20), probabilite_inherente=5, impact_inherent=4,
                         probabilite_residuelle=4, impact_residuel=4)
    b = Risque.objects.create(intitule="Fraude sur la caisse", niveau="organisation", categorie=categorie("fraude"))
    b.evaluations.create(date=date(2026, 11, 30), probabilite_inherente=5, impact_inherent=5,
                         probabilite_residuelle=5, impact_residuel=5)
    c = Risque.objects.create(intitule="Perte de données", niveau="organisation", categorie=categorie("si"))
    c.evaluations.create(date=date(2026, 1, 31), probabilite_inherente=2, impact_inherent=3,
                         probabilite_residuelle=1, impact_residuel=3)
    Risque.objects.create(intitule="Départ du coordinateur", niveau="organisation", categorie=categorie("operationnel"))

    a.actions.create(libelle="Relancer le bailleur", echeance=date(2026, 11, 1), statut="en_cours")
    a.actions.create(libelle="Fonds de roulement", echeance=date(2026, 9, 1), statut="faite")
    b.actions.create(libelle="Double contrôle de caisse", echeance=date(2027, 1, 15))

    Incident.objects.create(date=date(2026, 10, 15), titre="Écart de caisse", type="fraude", risque=b, perte=500_000)
    Incident.objects.create(date=date(2026, 5, 2), titre="Ordinateur volé", type="securite", perte=900_000)

    Recommandation.objects.create(libelle="Séparer caisse et comptabilité", statut="mise_en_oeuvre")
    Recommandation.objects.create(libelle="Rapprochement mensuel", statut="en_cours", echeance=date(2026, 10, 31))
    Recommandation.objects.create(libelle="Inventaire annuel", statut="abandonnee")
    Recommandation.objects.create(libelle="Charte informatique", statut="a_lancer")
    return projet


def etats():
    seuils = seuils_en_vigueur()
    return {r.intitule: calculs.etat(r, AUJOURD_HUI, seuils) for r in risques_complets()}


class EchelleTests(SimpleTestCase):

    def test_niveaux_de_l_echelle_du_cdc(self):
        self.assertEqual([calculs.niveau(s) for s in (1, 4, 5, 9, 10, 16, 20, 25)],
                         ["faible", "faible", "modere", "modere", "eleve", "eleve", "critique", "critique"])

    def test_ajout_de_mois_en_fin_de_mois(self):
        self.assertEqual(calculs.ajouter_mois(date(2026, 1, 31), 1), date(2026, 2, 28))
        self.assertEqual(calculs.ajouter_mois(date(2026, 11, 20), 3), date(2027, 2, 20))
        self.assertEqual(calculs.ajouter_mois(date(2026, 8, 31), 6), date(2027, 2, 28))

    def test_taux_des_recommandations(self):
        self.assertAlmostEqual(calculs.taux_mise_en_oeuvre(["mise_en_oeuvre", "en_cours", "abandonnee", "a_lancer"]), 1 / 3)
        self.assertIsNone(calculs.taux_mise_en_oeuvre(["abandonnee"]))


class EtatTests(TestCase):

    def setUp(self):
        demo()
        self.etats = etats()

    def test_categories_creees_par_la_migration(self):
        self.assertEqual(Categorie.objects.count(), 12)

    def test_cotation_courante_et_tendance(self):
        a = self.etats["Retard de décaissement du bailleur"]
        self.assertEqual((a["residuel"]["score"], a["residuel"]["niveau"], a["inherent"]["score"]), (16, "eleve", 20))
        self.assertEqual(a["tendance"], "hausse")
        self.assertIsNone(self.etats["Fraude sur la caisse"]["tendance"])  # une seule évaluation

    def test_prochaine_revue_selon_le_niveau(self):
        a, b = self.etats["Retard de décaissement du bailleur"], self.etats["Fraude sur la caisse"]
        c, d = self.etats["Perte de données"], self.etats["Départ du coordinateur"]
        self.assertEqual((a["prochaine_revue"], a["revue_en_retard"]), (date(2026, 11, 20), True))    # élevé : 3 mois
        self.assertEqual((b["prochaine_revue"], b["revue_en_retard"]), (date(2026, 12, 30), False))   # critique : 1 mois
        self.assertEqual(c["prochaine_revue"], date(2027, 1, 31))                                     # faible : 12 mois
        self.assertEqual((d["residuel"], d["revue_en_retard"]), (None, True))                         # jamais évalué

    def test_appetence_de_la_politique_en_vigueur(self):
        # 16 dépasse le seuil financier 12 de la politique 2026-2 ; la politique 2026-1 (seuil 9) ne compte plus
        a = self.etats["Retard de décaissement du bailleur"]
        self.assertEqual((a["seuil"], a["hors_appetence"]), (12, True))
        self.assertEqual((self.etats["Fraude sur la caisse"]["seuil"], self.etats["Fraude sur la caisse"]["hors_appetence"]),
                         (None, False))

    def test_escalade(self):
        self.assertEqual(self.etats["Retard de décaissement du bailleur"]["escalade"], "Direction")
        self.assertEqual(self.etats["Fraude sur la caisse"]["escalade"], "Direction et PCA, information du CA")
        self.assertEqual(self.etats["Perte de données"]["escalade"], "")


class CarteTests(TestCase):

    def setUp(self):
        demo()
        self.risques = list(risques_complets())

    def place(self, carte):
        return {r["intitule"]: (c["probabilite"], c["impact"]) for c in carte["cellules"] for r in c["risques"]}

    def test_carte_a_une_date(self):
        carte = calculs.carte(self.risques, date(2026, 6, 30))
        self.assertEqual(len(carte["cellules"]), 25)
        self.assertEqual(self.place(carte), {"Retard de décaissement du bailleur": (3, 4), "Perte de données": (1, 3)})
        self.assertEqual(self.place(calculs.carte(self.risques, AUJOURD_HUI))["Fraude sur la caisse"], (5, 5))

    def test_comparaison_de_deux_dates(self):
        mouvements = {m["intitule"]: (m["avant"], m["apres"], m["mouvement"])
                      for m in calculs.comparaison(self.risques, date(2026, 6, 30), AUJOURD_HUI)}
        self.assertEqual(mouvements, {
            "Retard de décaissement du bailleur": (12, 16, "hausse"),
            "Fraude sur la caisse": (None, 25, "nouveau"),
        })


class RapportTests(TestCase):

    def setUp(self):
        demo()
        self.rapport = calculs.rapport(
            2026, 4, list(risques_complets()), Incident.objects.all(), ActionTraitement.objects.all(),
            Recommandation.objects.all(), seuils_en_vigueur(), AUJOURD_HUI)

    def intitules(self, cle):
        return [r["intitule"] for r in self.rapport[cle]]

    def test_periode_et_risques(self):
        self.assertEqual((self.rapport["debut"], self.rapport["fin"]), (date(2026, 10, 1), date(2026, 12, 31)))
        self.assertEqual(self.intitules("principaux"), ["Fraude sur la caisse", "Retard de décaissement du bailleur"])
        self.assertEqual([(m["intitule"], m["mouvement"]) for m in self.rapport["evolutions"]],
                         [("Fraude sur la caisse", "nouveau")])
        self.assertEqual(self.intitules("hors_appetence"), ["Retard de décaissement du bailleur"])
        self.assertEqual(self.intitules("revues_en_retard"), ["Retard de décaissement du bailleur", "Départ du coordinateur"])

    def test_incidents_traitements_et_recommandations(self):
        r = self.rapport
        self.assertEqual(([i["titre"] for i in r["incidents"]], r["pertes"]), (["Écart de caisse"], 500_000))
        self.assertEqual(r["actions"]["par_statut"], {"a_faire": 1, "en_cours": 1, "faite": 1, "abandonnee": 0})
        self.assertEqual([a["libelle"] for a in r["actions"]["en_retard"]], ["Relancer le bailleur"])
        self.assertAlmostEqual(r["recommandations"]["taux"], 1 / 3)
        self.assertEqual([x["libelle"] for x in r["recommandations"]["en_retard"]], ["Rapprochement mensuel"])
        self.assertEqual(len(r["recommandations"]["ouvertes"]), 2)


class ApiTests(TestCase):

    def setUp(self):
        self.projet = demo()
        self.client = APIClient()
        self.connecter("responsable")

    def connecter(self, role):
        compte, _ = Utilisateur.objects.get_or_create(username=role, defaults={"role": role})
        self.client.force_authenticate(compte)

    def nouveau(self, **valeurs):
        return {"intitule": "Retrait d'un bailleur", "niveau": "organisation",
                "categorie": categorie("dependance").pk, **valeurs}

    def test_droits_par_role(self):
        self.connecter("terrain")
        self.assertEqual(self.client.get("/api/risques/risques/").status_code, 403)
        self.connecter("merl")
        self.assertEqual(self.client.get("/api/risques/risques/").status_code, 200)
        self.assertEqual(self.client.post("/api/risques/risques/", self.nouveau()).status_code, 403)
        self.connecter("responsable")
        self.assertEqual(self.client.post("/api/risques/risques/", self.nouveau()).status_code, 201)
        self.assertEqual(self.client.post("/api/risques/categories/", {"code": "x", "libelle": "X"}).status_code, 403)
        self.assertEqual(self.client.post("/api/risques/politiques/", {
            "version": "2027-1", "date_approbation": "2027-01-10"}).status_code, 403)
        self.connecter("direction")
        self.assertEqual(self.client.post("/api/risques/categories/", {"code": "x", "libelle": "X"}).status_code, 201)

    def test_objet_requis_selon_le_niveau(self):
        self.assertEqual(self.client.post("/api/risques/risques/", self.nouveau(niveau="projet")).status_code, 400)
        cree = self.client.post("/api/risques/risques/", self.nouveau(niveau="projet", projet=self.projet.pk))
        self.assertEqual((cree.status_code, cree.data["programme"]), (201, self.projet.programme_id))

    def test_evaluation_et_fiche(self):
        risque = Risque.objects.get(intitule="Départ du coordinateur")
        url = "/api/risques/evaluations/"
        cotation = {"risque": risque.pk, "date": "2026-12-01", "probabilite_inherente": 3, "impact_inherent": 4,
                    "probabilite_residuelle": 2, "impact_residuel": 4}
        self.assertEqual(self.client.post(url, {**cotation, "impact_residuel": 6}).status_code, 400)
        self.assertEqual(self.client.post(url, cotation).status_code, 201)
        fiche = self.client.get(f"/api/risques/risques/{risque.pk}/").data
        self.assertEqual((fiche["reference"], fiche["etat"]["residuel"]["score"]), (f"R-{risque.pk:03d}", 8))
        self.assertEqual([(e["inherent"]["score"], e["residuel"]["niveau"]) for e in fiche["evaluations"]], [(12, "modere")])

    def test_liste_carte_et_rapport(self):
        liste = self.client.get("/api/risques/risques/", {"categorie": categorie("financier").pk}).data
        self.assertEqual([r["intitule"] for r in liste], ["Retard de décaissement du bailleur"])
        carte = self.client.get("/api/risques/carte/", {"date": "2026-06-30", "comparer": "2026-12-04"}).data
        self.assertEqual((len(carte["cellules"]), len(carte["comparaison"])), (25, 2))
        # dates données dans l'autre sens : le mouvement se lit quand même du plus ancien au plus récent
        inverse = self.client.get("/api/risques/carte/", {"date": "2026-12-04", "comparer": "2026-06-30"}).data
        self.assertEqual(({m["mouvement"] for m in inverse["comparaison"]}, inverse["comparaison_du"]),
                         ({"hausse", "nouveau"}, date(2026, 6, 30)))
        rapport = self.client.get("/api/risques/rapport/", {"annee": 2026, "trimestre": 4})
        self.assertEqual(rapport.status_code, 200)
        self.assertEqual(self.client.get("/api/risques/rapport/", {"annee": 2026, "trimestre": 5}).status_code, 400)
        export = self.client.get("/api/risques/rapport/export/", {"annee": 2026, "trimestre": 4})
        self.assertEqual((export.status_code, export["Content-Disposition"]),
                         (200, 'attachment; filename="Risques_2026_T4.xlsx"'))

    def test_seuil_cree_puis_mis_a_jour(self):
        self.connecter("direction")
        politique = Politique.objects.get(version="2026-2")
        url, corps = "/api/risques/seuils/", {"politique": politique.pk, "categorie": categorie("fraude").pk}
        self.client.post(url, {**corps, "score_max": 6})
        self.client.post(url, {**corps, "score_max": 4})
        self.assertEqual(politique.seuils.get(categorie__code="fraude").score_max, 4)
        self.assertEqual(self.client.post(url, {**corps, "score_max": 30}).status_code, 400)
