from datetime import date
from decimal import Decimal

from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from apps.beneficiaires.models import Beneficiaire
from apps.financements.models import Bailleur, Financement
from apps.mesure_impact.models import Suivi
from apps.notifications.models import Notification
from apps.programmes.models import Programme
from apps.projets.models import Projet, Tranche
from apps.users.models import Utilisateur

from .models import Affectation, Entite

API = "/api/entites/"
AUJ = date.today()
ACTE = {"acte_reference": "AG-2026-04", "acte_date": "2026-03-15"}


@override_settings(PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"])
class EntitesTests(TestCase):

    def setUp(self):
        self.comptes = {n: Utilisateur.objects.create(username=n, role=r) for n, r in
                        (("direction", "direction"), ("raf", "finances"), ("chef_bouake", "responsable"),
                         ("agent_bouake", "merl"), ("agent_siege", "merl"), ("agent_terrain", "terrain"))}
        self.client = APIClient()
        self.connecter("direction")
        self.siege = Entite.objects.create(nom="Siège Abidjan", type="siege", ville="Abidjan")
        self.bouake = Entite.objects.create(nom="Bouaké", type="regionale", parent=self.siege, **ACTE)
        self.programme = Programme.objects.create(nom="Insertion", type="insertion", date_debut=AUJ)

    def connecter(self, nom):
        self.client.force_authenticate(self.comptes[nom])

    def projet(self, entite, budget=10_000_000, intitule="Projet"):
        return Projet.objects.create(programme=self.programme, intitule=intitule, date_debut=AUJ, budget=budget, entite=entite)

    def installer(self, **donnees):
        return self.client.post(API, {"type": "regionale", "parent": self.siege.id, **ACTE, **donnees}, format="json")

    def test_installation_depuis_un_modele_et_nomination(self):
        Entite.objects.filter(pk=self.bouake.pk).update(devise="GHS", taux_fcfa=Decimal("50"), seuil_caisse=2_000, seuil_validation=10_000)
        r = self.installer(nom="Korhogo", modele=self.bouake.id, seuil_caisse=3_000, responsable=self.comptes["chef_bouake"].id)
        self.assertEqual(r.status_code, 201, r.data)
        self.assertEqual((r.data["devise"], Decimal(r.data["taux_fcfa"]), r.data["seuil_caisse"], r.data["seuil_validation"]),
                         ("GHS", Decimal(50), 3_000, 10_000))  # le seuil saisi l'emporte sur le modèle
        self.assertEqual((r.data["seuil_caisse_fcfa"], r.data["date_nomination"]), (150_000, AUJ.isoformat()))
        self.assertEqual(r.data["equipe"][0]["nom"], "chef_bouake")  # le responsable nommé rejoint l'équipe
        self.assertTrue(Notification.objects.filter(destinataire=self.comptes["chef_bouake"], titre__contains="Korhogo").exists())

    def test_controles_de_l_arborescence(self):
        self.assertIn("acte_reference", self.installer(nom="San Pedro", acte_reference="").data)  # art. 23 : acte exigé
        self.assertIn("parent", self.installer(nom="San Pedro", parent=None).data)
        self.assertIn("type", self.client.post(API, {"nom": "Autre siège", "type": "siege"}, format="json").data)
        antenne = self.client.post(API, {"nom": "Antenne Katiola", "type": "antenne", "parent": self.bouake.id}, format="json")
        self.assertEqual(antenne.status_code, 201)  # une antenne n'exige pas d'acte
        self.assertIn("parent", self.installer(nom="Sous-antenne", type="antenne", parent=antenne.data["id"]).data)
        sous = Entite.objects.create(nom="Sous-représentation", type="regionale", parent=self.bouake, **ACTE)
        r = self.client.patch(f"{API}{self.bouake.id}/", {"parent": sous.id}, format="json")
        self.assertIn("ni à l'une de ses sous-entités", r.data["parent"][0])  # rattachement circulaire refusé
        self.assertIn("type", self.client.patch(f"{API}{self.bouake.id}/", {"type": "antenne"}, format="json").data)

    def test_devise_et_taux(self):
        r = self.installer(nom="Ghana", type="pays", pays="Ghana", devise="ghs", taux_fcfa="48.5")
        self.assertEqual((r.data["devise"], r.data["taux_fcfa"]), ("GHS", "48.5000"))
        r = self.client.patch(f"{API}{r.data['id']}/", {"devise": "XOF", "taux_fcfa": "3"}, format="json")
        self.assertEqual(r.data["taux_fcfa"], "1.0000")  # le FCFA vaut toujours 1
        self.assertIn("devise", self.installer(nom="Erreur", devise="F1").data)
        self.assertIn("taux_fcfa", self.installer(nom="Erreur", devise="EUR", taux_fcfa="0").data)

    def test_taux_exige_quand_la_devise_change(self):
        url = f"{API}{self.bouake.id}/"

        def refus(r):
            return r.status_code, list(r.data)

        self.assertEqual(refus(self.client.patch(url, {"devise": "GHS"}, format="json")), (400, ["taux_fcfa"]))  # XOF → GHS
        self.assertEqual(self.client.patch(url, {"devise": "GHS", "taux_fcfa": "48"}, format="json").status_code, 200)
        self.assertEqual(self.client.patch(url, {"devise": "ghs"}, format="json").status_code, 200)  # même devise
        self.assertEqual(refus(self.client.patch(url, {"devise": "EUR"}, format="json")), (400, ["taux_fcfa"]))  # GHS → EUR
        self.assertEqual(refus(self.installer(nom="Ghana", devise="GHS")), (400, ["taux_fcfa"]))
        self.assertEqual(self.installer(nom="Korhogo", modele=self.bouake.id).data["devise"], "GHS")  # devise et taux du modèle
        self.bouake.refresh_from_db()
        self.assertEqual((self.bouake.devise, self.bouake.taux_fcfa), ("GHS", Decimal(48)))

    def test_seule_la_direction_ecrit(self):
        self.connecter("raf")
        self.assertEqual(self.installer(nom="Korhogo").status_code, 403)
        self.assertEqual(self.client.post(f"{API}{self.bouake.id}/affecter/", {"compte": self.comptes["raf"].id}).status_code, 403)
        self.assertEqual(self.client.get(API).status_code, 200)

    def test_lecture_reservee_aux_roles_du_portefeuille(self):
        self.connecter("agent_terrain")  # comme /api/projets/ : pas de caisse ni de comptes bancaires pour le terrain
        for url in (API, f"{API}{self.bouake.id}/", API + "projets/", API + "comparatif/"):
            self.assertEqual(self.client.get(url).status_code, 403, url)

    def test_equipe_et_responsable(self):
        chef, agent = self.comptes["chef_bouake"], self.comptes["agent_bouake"]
        self.client.patch(f"{API}{self.bouake.id}/", {"responsable": chef.id}, format="json")
        korhogo = Entite.objects.create(nom="Korhogo", type="regionale", parent=self.siege, **ACTE)
        r = self.client.patch(f"{API}{korhogo.id}/", {"responsable": chef.id}, format="json")
        self.assertIn("déjà responsable de Bouaké", r.data["responsable"][0])
        self.assertEqual(self.client.post(f"{API}{korhogo.id}/affecter/", {"compte": chef.id}).status_code, 400)
        self.assertEqual(self.client.post(f"{API}{self.bouake.id}/retirer/", {"compte": chef.id}).status_code, 400)
        self.client.post(f"{API}{self.bouake.id}/affecter/", {"compte": agent.id})
        r = self.client.post(f"{API}{korhogo.id}/affecter/", {"compte": agent.id})
        self.assertEqual([m["nom"] for m in r.data["equipe"]], ["agent_bouake"])  # un compte, une seule entité
        self.assertEqual(Affectation.objects.get(compte=agent).entite, korhogo)
        r = self.client.post(f"{API}{korhogo.id}/retirer/", {"compte": agent.id})
        self.assertEqual(r.data["equipe"], [])
        self.assertEqual(self.client.post(f"{API}{korhogo.id}/retirer/", {"compte": agent.id}).status_code, 400)  # absent
        for action in ("affecter", "retirer"):
            self.assertEqual(self.client.post(f"{API}{korhogo.id}/{action}/", {"compte": "abc"}).status_code, 400, action)

    def test_suppression_refusee_tant_que_l_equipe_n_est_pas_vide(self):
        korhogo = Entite.objects.create(nom="Korhogo", type="regionale", parent=self.siege, **ACTE)
        Affectation.objects.create(compte=self.comptes["agent_bouake"], entite=korhogo)
        r = self.client.delete(f"{API}{korhogo.id}/")
        self.assertEqual(r.status_code, 400)
        self.assertIn("équipe", r.data["detail"])
        self.assertTrue(Affectation.objects.filter(entite=korhogo).exists())  # les membres restent cloisonnés
        self.client.post(f"{API}{korhogo.id}/retirer/", {"compte": self.comptes["agent_bouake"].id})
        self.assertEqual(self.client.delete(f"{API}{korhogo.id}/").status_code, 204)

    def test_seule_la_direction_change_l_entite_d_un_projet(self):
        projet = self.projet(self.bouake)
        Affectation.objects.create(compte=self.comptes["chef_bouake"], entite=self.bouake)
        url = f"/api/projets/{projet.id}/"
        self.connecter("chef_bouake")
        for entite in (self.siege.id, None):  # ni vers une autre entité, ni détaché
            self.assertEqual(self.client.patch(url, {"entite": entite}, format="json").status_code, 400, entite)
        self.assertEqual(self.client.patch(url, {"intitule": "Renommé", "entite": self.bouake.id}, format="json").status_code, 200)
        nouveau = {"programme": self.programme.id, "intitule": "Nouveau", "date_debut": AUJ.isoformat()}
        r = self.client.post("/api/projets/", nouveau, format="json")
        self.assertEqual((r.status_code, r.data["entite"]), (201, self.bouake.id))  # rattaché d'office à son entité
        self.assertEqual(self.client.post("/api/projets/", {**nouveau, "entite": self.siege.id}, format="json").status_code, 400)
        self.connecter("raf")  # finances sans affectation : voit tout, mais ne rattache pas
        self.assertEqual(self.client.patch(url, {"entite": None}, format="json").status_code, 400)
        self.connecter("direction")
        self.assertEqual(self.client.patch(url, {"entite": self.siege.id}, format="json").data["entite"], self.siege.id)

    def test_activites_taches_et_tranches_cloisonnees(self):
        ici, ailleurs = self.projet(self.bouake), self.projet(self.siege)
        for nom in ("chef_bouake", "raf"):
            Affectation.objects.create(compte=self.comptes[nom], entite=self.bouake)
        activite = ailleurs.activites.create(libelle="Atelier du siège")
        tache = activite.taches.create(libelle="Préparer")
        convention = Financement.objects.create(programme=self.programme, projet=ailleurs, montant_prevu=1_000, date_debut=AUJ,
                                                bailleur=Bailleur.objects.create(nom="GIZ", type="agence"))
        tranche = Tranche.objects.create(financement=convention, libelle="Avance", date_prevue=AUJ, montant_prevu=1_000)
        p = "/api/projets/"
        self.connecter("chef_bouake")
        for url in (f"{p}activites/{activite.id}/", f"{p}taches/{tache.id}/"):
            self.assertEqual(self.client.get(url).status_code, 404, url)
            self.assertEqual(self.client.patch(url, {"avancement": 50}, format="json").status_code, 404, url)
        self.assertEqual(self.client.post(f"{p}activites/{activite.id}/cloturer/", {}, format="json").status_code, 404)
        self.assertEqual(self.client.post(p + "activites/", {"projet": ailleurs.id, "libelle": "Intrus"}).status_code, 400)
        self.assertEqual(self.client.post(p + "taches/", {"activite": activite.id, "libelle": "Intruse"}).status_code, 400)
        propre = self.client.post(p + "activites/", {"projet": ici.id, "libelle": "Atelier de Bouaké"})
        self.assertEqual(propre.status_code, 201)
        self.assertEqual(self.client.patch(f"{p}activites/{propre.data['id']}/", {"projet": ailleurs.id}, format="json").status_code, 400)
        self.connecter("raf")
        self.assertEqual(self.client.get(f"{p}tranches/{tranche.id}/").status_code, 404)
        corps = {"financement": convention.id, "libelle": "Solde", "date_prevue": AUJ.isoformat(), "montant_prevu": 500}
        self.assertEqual(self.client.post(p + "tranches/", corps).status_code, 400)
        self.connecter("direction")
        self.assertEqual(self.client.get(f"{p}tranches/{tranche.id}/").status_code, 200)
        self.assertEqual((ailleurs.activites.count(), tache.activite.taches.count()), (1, 1))

    def test_rattachement_et_filtre_des_projets(self):
        projet = self.projet(None)
        r = self.client.patch(f"/api/projets/{projet.id}/", {"entite": self.bouake.id}, format="json")
        self.assertEqual((r.status_code, r.data["entite"]), (200, self.bouake.id))
        self.projet(self.siege, intitule="Projet du siège")
        self.projet(None, intitule="Projet libre")
        self.assertEqual([p["id"] for p in self.client.get(API + "projets/", {"entite": self.bouake.id}).data["results"]], [projet.id])
        self.assertEqual(self.client.get(API + "projets/", {"entite": "aucune"}).data["count"], 1)
        self.assertEqual(self.client.get(API + "projets/", {"entite": "x"}).status_code, 400)
        self.assertEqual(self.client.delete(f"{API}{self.bouake.id}/").status_code, 400)  # projet rattaché

    def test_cloisonnement(self):
        antenne = Entite.objects.create(nom="Antenne Katiola", type="antenne", parent=self.bouake)
        Affectation.objects.create(compte=self.comptes["agent_bouake"], entite=self.bouake)
        Affectation.objects.create(compte=self.comptes["agent_siege"], entite=self.siege)
        a, b, c = self.projet(self.bouake), self.projet(antenne), self.projet(self.siege)
        self.connecter("agent_bouake")
        self.assertEqual({p["id"] for p in self.client.get(API + "projets/").data["results"]}, {a.id, b.id})
        self.assertEqual({e["nom"] for e in self.client.get(API).data["results"]}, {"Bouaké", "Antenne Katiola"})
        self.assertEqual(self.client.get(f"{API}{self.siege.id}/").status_code, 404)
        self.assertEqual(self.client.get(API + "projets/", {"entite": self.siege.id}).data["count"], 0)
        Affectation.objects.create(compte=self.comptes["chef_bouake"], entite=self.bouake)
        self.connecter("chef_bouake")  # le portefeuille /api/projets/ est réservé aux rôles de pilotage
        self.assertEqual({p["id"] for p in self.client.get("/api/projets/").data["results"]}, {a.id, b.id})
        self.assertEqual(self.client.get(f"/api/projets/{c.id}/").status_code, 404)
        for nom in ("agent_siege", "raf", "direction"):  # siège, compte non affecté, Direction : tout
            self.connecter(nom)
            self.assertEqual(self.client.get(API + "projets/").data["count"], 3, nom)
        self.assertEqual(c.entite, self.siege)

    def test_comparatif_et_consolidation(self):
        Entite.objects.filter(pk=self.bouake.pk).update(devise="EUR", taux_fcfa=Decimal("655.957"))
        p1, p2 = self.projet(self.bouake, 6_559_570), self.projet(self.bouake, 3_279_785)
        self.projet(self.siege, 20_000_000)
        self.projet(None, 1_000_000)
        Affectation.objects.create(compte=self.comptes["agent_bouake"], entite=self.bouake)
        awa = Beneficiaire.objects.create(nom="Koné", prenom="Awa", genre="femme", telephone="0700000000")
        ali = Beneficiaire.objects.create(nom="Traoré", prenom="Ali", genre="homme", telephone="0700000001")
        for projet, beneficiaire in ((p1, awa), (p2, awa), (p2, ali)):
            Suivi.objects.create(projet=projet, beneficiaire=beneficiaire, date_sortie=AUJ)
        r = self.client.get(API + "comparatif/").data
        bouake = next(l for l in r["lignes"] if l["nom"] == "Bouaké")
        self.assertEqual((bouake["projets"], bouake["budget_fcfa"], bouake["budget_local"], bouake["beneficiaires"], bouake["equipe"]),
                         (2, 9_839_355, 15_000, 2, 1))
        self.assertEqual(r["lignes"][-1]["nom"], "Projets non rattachés")
        self.assertEqual(r["total"], {"projets": 4, "budget_fcfa": 30_839_355, "beneficiaires": 2, "equipe": 1})
        self.connecter("agent_bouake")
        r = self.client.get(API + "comparatif/").data
        self.assertEqual(([l["nom"] for l in r["lignes"]], r["total"]["budget_fcfa"]), (["Bouaké"], 9_839_355))

    def test_comptes_reserves_a_la_direction(self):
        Affectation.objects.create(compte=self.comptes["agent_bouake"], entite=self.bouake)
        comptes = {c["nom"]: c["entite"] for c in self.client.get(API + "comptes/").data}
        self.assertEqual((comptes["agent_bouake"], comptes["raf"]), ("Bouaké", None))
        self.connecter("chef_bouake")
        self.assertEqual(self.client.get(API + "comptes/").status_code, 403)
