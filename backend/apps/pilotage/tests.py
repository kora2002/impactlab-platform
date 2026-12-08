import io
from datetime import date, timedelta

from django.test import TestCase, override_settings
from openpyxl import load_workbook
from rest_framework.test import APIClient

from apps.beneficiaires.models import Beneficiaire
from apps.entites.models import Affectation, Entite
from apps.financements.models import Bailleur, Financement
from apps.inscriptions.models import Inscription
from apps.mesure_impact.models import Enquete, Suivi
from apps.personnel.models import Agent, Contrat, FeuilleTemps, LigneTemps
from apps.programmes.models import Cohorte, Programme
from apps.projets.models import Activite, Projet
from apps.risques.models import Incident
from apps.users.models import Utilisateur

from . import regles

API = "/api/pilotage/"
AUJ = date.today()
HIER = AUJ - timedelta(days=1)


def chiffres(tableau):
    return {c["libelle"]: c["valeur"] for c in tableau["chiffres"]}


@override_settings(PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"])
class PilotageTests(TestCase):

    def setUp(self):
        self.comptes = {r: Utilisateur.objects.create(username=r, role=r)
                        for r in ("direction", "responsable", "merl", "finances", "terrain")}
        self.client = APIClient()
        self.connecter("direction")
        self.siege = Entite.objects.create(nom="Siège", type="siege")
        self.bouake = Entite.objects.create(nom="Bouaké", type="regionale", parent=self.siege,
                                            acte_reference="AG-2026-04", acte_date=AUJ)
        self.programme = Programme.objects.create(nom="Insertion", type="insertion", date_debut=AUJ)
        self.abidjan = Projet.objects.create(programme=self.programme, intitule="=1+1", date_debut=AUJ, budget=10_000_000,
                                             entite=self.siege)
        self.korhogo = Projet.objects.create(programme=self.programme, intitule="Bouaké emploi", date_debut=AUJ,
                                             budget=4_000_000, entite=self.bouake)
        Activite.objects.create(projet=self.abidjan, libelle="Formation", date_fin=HIER, avancement=40)
        self.bailleur = Bailleur.objects.create(nom="AFD", type="agence")
        Financement.objects.create(programme=self.programme, projet=self.korhogo, bailleur=self.bailleur,
                                   montant_prevu=3_000_000, date_debut=AUJ)

    def connecter(self, role):
        self.client.force_authenticate(self.comptes[role])

    def tableaux(self, **filtres):
        r = self.client.get(f"{API}tableaux/", filtres)
        self.assertEqual(r.status_code, 200, getattr(r, "data", r))
        return {t["code"]: t for t in r.data["tableaux"]}

    def feuille_de_temps(self):
        """Une feuille validée du mois : 50 h sur Abidjan (siège), 30 h sur Korhogo (Bouaké), 20 h hors projet."""
        janvier = AUJ.replace(month=1, day=1)
        agent = Agent.objects.create(nom="Koné", date_entree=janvier)
        Contrat.objects.create(agent=agent, type="cdi", poste="Animateur", debut=janvier, salaire_brut=100_000)
        feuille = FeuilleTemps.objects.create(agent=agent, mois=AUJ.replace(day=1), statut=FeuilleTemps.Statut.VALIDEE)
        for projet, heures in ((self.abidjan, 50), (self.korhogo, 30), (None, 20)):
            LigneTemps.objects.create(feuille=feuille, projet=projet, heures=heures)

    def test_chaque_role_ne_voit_que_ses_tableaux(self):
        self.assertEqual(len(self.tableaux()), 10)  # la Direction voit les dix, même sur une base presque vide
        attendus = {"responsable": {"ptba", "projet", "mobilisation"}, "merl": {"impact", "inclusion"},
                    "finances": {"finances", "rh", "risques"}}
        for role, codes in attendus.items():
            self.connecter(role)
            self.assertEqual(set(self.tableaux()), codes, role)
        self.connecter("terrain")
        self.assertEqual(self.client.get(f"{API}tableaux/").status_code, 403)
        self.assertEqual(self.client.get(f"{API}options/").status_code, 403)

    def test_tableau_projet_reprend_les_calculs_du_module(self):
        projet = self.tableaux()["projet"]
        self.assertEqual(chiffres(projet)["Projets"], 2)
        self.assertEqual(chiffres(projet)["Activités en retard"], 1)
        self.assertEqual(chiffres(projet)["Budget des projets"], 14_000_000)
        self.assertIn(f"{self.abidjan.code} : 1 activité(s) en retard", projet["alertes"])
        self.assertIn(f"/projets/{self.abidjan.id}", projet["liens"])  # descente vers la fiche du projet

    def test_filtres_projet_bailleur_et_entite(self):
        self.assertEqual(chiffres(self.tableaux(projet=self.abidjan.id)["projet"])["Projets"], 1)
        Financement.objects.create(programme=self.programme, projet=self.korhogo, montant_prevu=1_000_000, date_debut=AUJ,
                                   bailleur=Bailleur.objects.create(nom="UE", type="agence"))
        par_bailleur = self.tableaux(bailleur=self.bailleur.id)["projet"]
        self.assertEqual([l[0] for l in par_bailleur["lignes"]], [self.korhogo.code])
        self.assertEqual(chiffres(par_bailleur)["Financement acquis"], 3_000_000)  # la convention de l'UE n'y entre pas
        self.assertEqual(par_bailleur["lignes"][0][5], 3_000_000)
        self.assertEqual(chiffres(self.tableaux(entite=self.bouake.id)["projet"])["Projets"], 1)
        # le filtre entité ne touche pas un tableau qui n'a pas de lien avec les entités
        self.assertNotIn("entité", self.tableaux(entite=self.bouake.id)["gouvernance"]["filtres"])

    def test_cloisonnement_par_entite(self):
        Affectation.objects.create(compte=self.comptes["responsable"], entite=self.bouake)
        self.connecter("responsable")
        self.assertEqual([l[0] for l in self.tableaux()["projet"]["lignes"]], [self.korhogo.code])
        self.assertEqual(self.client.get(f"{API}tableaux/", {"entite": self.siege.id}).status_code, 400)
        self.assertEqual(self.client.get(f"{API}tableaux/", {"projet": self.abidjan.id}).status_code, 400)
        options = self.client.get(f"{API}options/").data
        self.assertEqual([p["id"] for p in options["projets"]], [self.korhogo.id])

    def test_risques_rh_et_inclusion_suivent_le_perimetre_du_compte(self):
        for role in ("finances", "merl"):
            Affectation.objects.create(compte=self.comptes[role], entite=self.bouake)
        for projet in (self.abidjan, self.korhogo):
            Incident.objects.create(date=AUJ, titre=f"Vol {projet.code}", projet=projet)
        self.feuille_de_temps()
        self.connecter("finances")
        t = self.tableaux()
        self.assertEqual(chiffres(t["risques"])["Incidents du trimestre"], 1)
        self.assertEqual([l[0] for l in t["rh"]["lignes"]], [self.korhogo.code, "Hors projet (toute l'organisation)"])
        self.connecter("merl")
        self.assertEqual(set(self.tableaux()), {"impact"})  # les inscriptions ne se rattachent à aucun projet
        self.assertEqual(self.client.get(f"{API}tableaux/inclusion/excel/").status_code, 403)

    def test_rh_avec_une_entite_garde_le_hors_projet_a_part(self):
        self.feuille_de_temps()
        self.assertEqual(chiffres(self.tableaux()["rh"])["Part hors projet"], 20.0)
        rh = self.tableaux(entite=self.bouake.id)["rh"]
        self.assertEqual(rh["lignes"][-1][:2], ["Hors projet (toute l'organisation)", 20.0])
        # ni 0 %, ni le hors projet de toute l'organisation rapporté aux seules heures de l'entité
        self.assertEqual((chiffres(rh)["Heures imputées"], chiffres(rh)["Part hors projet"]), (30.0, None))

    def test_projet_hors_de_l_entite_choisie(self):
        r = self.client.get(f"{API}tableaux/", {"entite": self.bouake.id, "projet": self.abidjan.id})
        self.assertEqual(r.status_code, 400)
        self.assertIn("ne relève pas de l'entité Bouaké", r.data["detail"])
        options = self.client.get(f"{API}options/").data  # de quoi faire suivre la liste des projets à l'écran
        siege = next(e for e in options["entites"] if e["id"] == self.siege.id)
        self.assertEqual(set(siege["sous_entites"]), {self.siege.id, self.bouake.id})
        self.assertEqual(next(p for p in options["projets"] if p["id"] == self.korhogo.id)["entite"], self.bouake.id)

    def test_strategie_et_ptba_reprennent_la_mab(self):
        from apps.planification.calculs import generer_ptba
        from apps.planification.tests import action, plan_demo
        plan = plan_demo()
        generer_ptba(plan, 2026)
        self.abidjan.actions.add(action("Action A"))
        t = self.tableaux(du="2026-01-01", au="2026-12-31")
        self.assertEqual(chiffres(t["strategie"])["Budget du plan"], 32_000_000)
        self.assertEqual(t["strategie"]["lien"], f"/planification/{plan.id}")
        self.assertIn("Action sans indicateur : Action D", t["strategie"]["alertes"])
        self.assertEqual((chiffres(t["ptba"])["Budget du PTBA"], chiffres(t["ptba"])["Actions"]), (20_000_000, 4))
        ligne_a = next(l for l in t["ptba"]["lignes"] if l[0] == "Action A")
        self.assertEqual((ligne_a[3], ligne_a[4]), (40, "0 / 1"))  # exécution physique du projet rattaché, indicateur non atteint

    def test_filtres_invalides(self):
        self.assertEqual(self.client.get(f"{API}tableaux/", {"du": "2026-06-01", "au": "2026-01-01"}).status_code, 400)
        self.assertEqual(self.client.get(f"{API}tableaux/", {"au": "31/12/2026"}).status_code, 400)
        self.assertEqual(self.client.get(f"{API}tableaux/", {"bailleur": "abc"}).status_code, 400)
        for extreme in ({"du": "0001-01-01"}, {"au": "9999-12-31"}):
            self.assertEqual(self.client.get(f"{API}tableaux/", extreme).status_code, 400, extreme)

    def test_alerte_de_caisse_dans_le_tableau_finances(self):
        self.connecter("finances")
        self.assertTrue(any("réapprovisionnez" in a for a in self.tableaux()["finances"]["alertes"]))

    def test_exports_excel_et_csv(self):
        Projet.objects.filter(pk=self.korhogo.pk).update(intitule="Bouaké\x07 emploi")  # caractère de contrôle collé
        r = self.client.get(f"{API}tableaux/projet/excel/")
        self.assertEqual(r.status_code, 200)
        feuille = load_workbook(io.BytesIO(r.content)).active
        valeurs = [c.value for rang in feuille.iter_rows() for c in rang]
        self.assertIn("'=1+1", valeurs)  # un intitulé qui ressemble à une formule reste du texte
        self.assertIn("Bouaké emploi", valeurs)
        self.assertIn("Projets", valeurs)
        r = self.client.get(f"{API}tableaux/projet/csv/")
        texte = r.content.decode("utf-8")
        self.assertTrue(texte.startswith("﻿Projet"))
        self.assertIn("Avancement moyen;40,0;", texte)  # virgule décimale, lue comme un nombre par Excel en français
        self.connecter("merl")
        self.assertEqual(self.client.get(f"{API}tableaux/finances/excel/").status_code, 403)
        self.assertEqual(self.client.get(f"{API}tableaux/inconnu/excel/").status_code, 404)

    def test_rapport_mensuel_projet(self):
        url = f"{API}rapports/mensuel-projet/"
        self.assertEqual(self.client.get(url, {"annee": 2026, "mois": 12}).status_code, 400)  # projet exigé
        self.assertEqual(self.client.get(url, {"annee": 2026, "mois": 13, "projet": self.abidjan.id}).status_code, 400)
        r = self.client.get(url, {"annee": 2026, "mois": 12, "projet": self.abidjan.id})
        self.assertEqual(r.status_code, 200, r.data)
        self.assertEqual((r.data["periode"], r.data["echeance"]), ("décembre 2026", date(2027, 1, 10)))  # J+10
        titres = [s["titre"] for s in r.data["sections"]]
        self.assertEqual(titres[:2], ["Projet", "Activités du projet"])
        self.assertEqual(r.data["sections"][1]["lignes"][0][0], "Formation")
        self.assertTrue(all(s["a_completer"] for s in r.data["sections"][2:]))  # parties à rédiger

    def test_rapport_dit_quels_chiffres_sont_ceux_du_jour(self):
        r = self.client.get(f"{API}rapports/budgetaire-mensuel/", {"annee": 2026, "mois": 1})
        self.assertEqual(r.status_code, 200, r.data)
        self.assertIn(f"sont ceux du {AUJ:%d/%m/%Y}", r.data["avertissement"])
        self.assertIn("trésorerie", r.data["avertissement"])

    def test_rapports_reserves_aux_roles_de_toutes_leurs_parties(self):
        self.assertEqual({r["code"] for r in regles.rapports_visibles(self.comptes["finances"])},
                         {"budgetaire-mensuel", "budgetaire-trimestriel"})
        self.connecter("responsable")
        self.assertEqual(self.client.get(f"{API}rapports/ag/", {"annee": 2026}).status_code, 403)
        self.connecter("direction")
        r = self.client.get(f"{API}rapports/ag/", {"annee": 2026})
        self.assertEqual(r.status_code, 200, r.data)
        etats = next(s for s in r.data["sections"] if s["titre"] == "États financiers")
        self.assertTrue(etats["a_completer"])  # aucun exercice comptable : la section reste à compléter
        r = self.client.get(f"{API}rapports/trimestriel-ca/", {"annee": 2026, "trimestre": 2})
        self.assertEqual((r.status_code, r.data["periode"]), (200, "2e trimestre 2026"))

    def test_page_publique_ne_compte_que_les_inscriptions_validees(self):
        cohorte = Cohorte.objects.create(programme=self.programme, nom="C1", date_debut=AUJ)
        for i, (genre, statut, localite) in enumerate((("femme", "validee", "Bouaké"), ("homme", "validee", "Korhogo"),
                                                      ("femme", "en_attente", "Man"))):
            b = Beneficiaire.objects.create(nom=f"N{i}", prenom="P", genre=genre, telephone=f"07{i}", localite=localite)
            Inscription.objects.create(beneficiaire=b, cohorte=cohorte, statut=statut)
        public = APIClient()
        public.credentials(HTTP_AUTHORIZATION="Bearer jeton-perime")  # un jeton périmé ne ferme pas la page
        r = public.get(f"{API}impact/")
        self.assertEqual(r.status_code, 200)
        valeurs = chiffres(r.data)
        self.assertEqual((valeurs["Personnes accompagnées"], valeurs["Part de femmes"], valeurs["Localités touchées"]),
                         (2, 50.0, 2))
        self.assertEqual(regles.PAR_CODE["impact"][3], ("direction", "merl"))
        from .views import ImpactPublicView
        self.assertEqual(ImpactPublicView.throttle_scope, "impact_public")

    def test_emplois_et_entreprises_comptes_une_fois_par_personne(self):
        b = Beneficiaire.objects.create(nom="N", prenom="P", genre="femme", telephone="070")
        for projet, reponse, emplois in ((self.abidjan, HIER, 3), (self.korhogo, AUJ, 2)):  # suivie sur deux projets
            suivi = Suivi.objects.create(projet=projet, beneficiaire=b, date_sortie=AUJ)
            Enquete.objects.create(suivi=suivi, vague=12, date_prevue=AUJ, date_reponse=reponse, statut=Enquete.Statut.REPONDUE,
                                   emploi=Enquete.Emploi.SALARIE, entreprise_active=True, emplois_crees=emplois)
        public = chiffres(APIClient().get(f"{API}impact/").data)
        self.assertEqual((public["Personnes en emploi après l'accompagnement"], public["Entreprises actives"],
                          public["Emplois créés"]), (1, 1, 2))  # sa dernière enquête répondue
        impact = chiffres(self.tableaux()["impact"])
        self.assertEqual((impact["Bénéficiaires suivis"], impact["Emplois créés"]), (1, 2))
