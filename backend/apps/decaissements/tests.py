from datetime import date

from django.test import SimpleTestCase, TestCase
from rest_framework.test import APIClient

from apps.programmes.models import Programme
from apps.projets.models import Projet
from apps.users.models import Utilisateur

from . import regles
from .models import LigneBesoin, LigneBudgetaire, Paiement, Requisition

API = "/api/decaissements/"


class CalculsTests(SimpleTestCase):

    def test_echeancier_sur_plusieurs_mois_et_changement_d_annee(self):
        besoins = [
            LigneBesoin(designation="Salle", quantite=1, prix_unitaire=50_000, premier_mois=date(2026, 11, 1), nb_mois=3),
            LigneBesoin(designation="Pauses", quantite=20, prix_unitaire=2_500, premier_mois=date(2026, 12, 1), nb_mois=1),
        ]
        self.assertEqual(regles.echeancier(besoins), {"2026-11": 50_000, "2026-12": 100_000, "2027-01": 50_000})
        self.assertEqual(regles.montant_total(besoins), 200_000)

    def test_approbation_renforcee_au_dela_de_50_000(self):
        self.assertEqual([regles.approbations_requises(m) for m in (50_000, 50_001)], [1, 2])

    def test_montant_en_lettres(self):
        attendus = {
            905_000: "Neuf cent cinq mille francs CFA", 1: "Un franc CFA", 71: "Soixante et onze francs CFA",
            80: "Quatre-vingts francs CFA", 80_000: "Quatre-vingt mille francs CFA", 200_000: "Deux cent mille francs CFA",
            1_080: "Mille quatre-vingts francs CFA", 21_300: "Vingt et un mille trois cents francs CFA",
            99: "Quatre-vingt-dix-neuf francs CFA", 1_000_000: "Un million de francs CFA",
            2_350_017: "Deux millions trois cent cinquante mille dix-sept francs CFA",
        }
        self.assertEqual({n: regles.montant_en_lettres(n) for n in attendus}, attendus)


class CircuitBase(TestCase):

    def setUp(self):
        programme = Programme.objects.create(nom="Going Beyond", type="incubation", date_debut=date(2026, 1, 1))
        self.projet = Projet.objects.create(programme=programme, intitule="Going Beyond", date_debut=date(2026, 1, 1))
        self.ligne_1 = LigneBudgetaire.objects.create(projet=self.projet, code="1.1", libelle="Formations", montant_prevu=100_000)
        self.ligne_2 = LigneBudgetaire.objects.create(projet=self.projet, code="1.2", libelle="Logistique", montant_prevu=500_000)
        self.clients = {nom: self.client_pour(nom, role) for nom, role in [
            ("demandeur", "terrain"), ("autre", "terrain"), ("finance", "finances"), ("de", "direction"), ("pca", "direction")]}

    @staticmethod
    def client_pour(nom, role):
        api = APIClient()
        api.force_authenticate(Utilisateur.objects.create_user(nom, password="x", role=role))
        return api

    def demande(self, prix_unitaire=30_000, nb_mois=4):
        reponse = self.clients["demandeur"].post(API + "requisitions/", {
            "projet": self.projet.id, "objet": "Ateliers d'orientation", "besoins": [
                {"designation": "Location de salle", "quantite": 1, "prix_unitaire": prix_unitaire,
                 "premier_mois": "2026-12-15", "nb_mois": nb_mois}]}, format="json")
        self.assertEqual(reponse.status_code, 201, reponse.data)
        return reponse.data

    def agir(self, qui, requisition, action, **donnees):
        return self.clients[qui].post(f"{API}requisitions/{requisition['id']}/{action}/", donnees, format="json")

    def fournisseur(self, nom, **champs):
        return self.clients["finance"].post(API + "fournisseurs/", {"nom": nom, **champs}, format="json").data["id"]

    def offre(self, req, fournisseur, montant):
        return self.clients["finance"].post(f"{API}requisitions/{req['id']}/offres/",
                                            {"fournisseur": fournisseur, "montant": montant}, format="json")

    def consulter(self, req, montant):
        """Mise en concurrence en gré à gré : une offre, aussitôt retenue."""
        offres = self.offre(req, self.fournisseur(f"Fournisseur {req['id']}"), montant).data["offres"]
        return self.agir("finance", req, "retenir", offre=offres[0]["id"]).data

    def approuver(self, req):
        """La Direction approuve ; une deuxième personne seulement si l'approbation renforcée l'exige."""
        reponse = self.agir("de", req, "approuver")
        return reponse.data if reponse.data["statut"] == "approuvee" else self.agir("pca", req, "approuver").data


class CircuitTests(CircuitBase):

    def test_circuit_complet_avec_approbation_renforcee(self):
        req = self.demande()  # 30 000 × 4 mois = 120 000 FCFA
        self.assertRegex(req["reference"], r"^REQ-\d{4}-001$")
        self.assertEqual(req["echeancier"], {"2026-12": 30_000, "2027-01": 30_000, "2027-02": 30_000, "2027-03": 30_000})
        self.assertEqual(self.agir("demandeur", req, "soumettre").data["statut"], "soumise")

        # Le demandeur ne vérifie pas sa propre demande, et la somme des imputations doit tomber juste
        self.assertEqual(self.agir("demandeur", req, "verifier", imputations=[]).status_code, 400)
        mauvais = self.agir("finance", req, "verifier", imputations=[{"ligne": self.ligne_2.id, "montant": 100_000}])
        self.assertEqual(mauvais.status_code, 400)

        # 120 000 sur deux lignes, dont 100 000 sur la ligne 1.1 qui en prévoit 100 000 : pas de dérogation
        verifiee = self.agir("finance", req, "verifier", imputations=[
            {"ligne": self.ligne_1.id, "montant": 100_000}, {"ligne": self.ligne_2.id, "montant": 20_000}])
        self.assertEqual(verifiee.data["statut"], "verifiee", verifiee.data)
        self.assertEqual(verifiee.data["imputations"][0]["situation"]["disponible"], 0)

        # La Direction n'approuve qu'une fois la mise en concurrence faite, sur le montant de l'offre retenue
        self.assertEqual(self.agir("de", req, "approuver").status_code, 400)
        self.assertEqual(self.consulter(req, 120_000)["statut"], "offre_retenue")

        # Plus de 50 000 FCFA : deux personnes de la Direction, chacune une seule fois
        self.assertEqual(self.agir("de", req, "approuver").data["statut"], "offre_retenue")
        self.assertEqual(self.agir("de", req, "approuver").status_code, 400)
        approuvee = self.agir("pca", req, "approuver").data
        self.assertEqual(approuvee["statut"], "approuvee")
        self.assertEqual(approuvee["approbations"], {"requises": 2, "obtenues": 2})
        self.assertEqual([d["etape"] for d in approuvee["decisions"]],
                         ["Soumission", "Vérification finance", "Mise en concurrence", "Approbation", "Approbation"])
        # Approuvée sans bon de commande : le budget est réservé, l'engagement viendra avec le bon (lot D2)
        self.assertEqual((regles.situation(self.ligne_1)["reserve"], regles.situation(self.ligne_1)["engage"]), (100_000, 0))

    def test_depassement_exige_une_derogation_motivee(self):
        req = self.demande()
        self.agir("demandeur", req, "soumettre")
        trop = [{"ligne": self.ligne_1.id, "montant": 120_000}]
        self.assertIn("1.1", str(self.agir("finance", req, "verifier", imputations=trop).data))
        reponse = self.agir("finance", req, "verifier", imputations=trop, commentaire="Révision budgétaire en cours")
        self.assertEqual(reponse.data["statut"], "verifiee")
        self.assertTrue(reponse.data["decisions"][-1]["derogation"])

    def test_renvoi_puis_rejet_avec_motif(self):
        req = self.demande(prix_unitaire=10_000, nb_mois=1)
        self.agir("demandeur", req, "soumettre")
        self.assertEqual(self.agir("finance", req, "renvoyer").status_code, 400)  # motif obligatoire
        self.assertEqual(self.agir("finance", req, "renvoyer", commentaire="Préciser le lieu").data["statut"], "brouillon")
        modifie = self.clients["demandeur"].patch(f"{API}requisitions/{req['id']}/", {"objet": "Atelier à Yopougon"}, format="json")
        self.assertEqual(modifie.data["objet"], "Atelier à Yopougon")
        self.agir("demandeur", req, "soumettre")
        self.agir("finance", req, "verifier", imputations=[{"ligne": self.ligne_2.id, "montant": 10_000}])
        self.consulter(req, 10_000)
        self.assertEqual(self.agir("de", req, "rejeter", commentaire="Hors priorités").data["statut"], "rejetee")
        self.assertEqual(regles.situation(self.ligne_2)["reserve"], 0)

    def test_chacun_voit_ses_demandes_et_ne_modifie_que_son_brouillon(self):
        req = self.demande()
        self.assertEqual(len(self.clients["autre"].get(API + "requisitions/").data["results"]), 0)
        self.assertEqual(len(self.clients["finance"].get(API + "requisitions/").data["results"]), 1)
        self.agir("demandeur", req, "soumettre")
        refus = self.clients["demandeur"].patch(f"{API}requisitions/{req['id']}/", {"objet": "Autre"}, format="json")
        self.assertEqual(refus.status_code, 400)
        self.assertEqual(Requisition.objects.get().objet, "Ateliers d'orientation")

    def test_lignes_budgetaires_reservees_aux_finances_et_a_la_direction(self):
        nouvelle = {"projet": self.projet.id, "code": "2.1", "libelle": "Communication", "montant_prevu": 80_000}
        self.assertEqual(self.clients["demandeur"].post(API + "lignes/", nouvelle, format="json").status_code, 403)
        self.assertEqual(self.clients["finance"].post(API + "lignes/", nouvelle, format="json").status_code, 201)


class AchatBase(CircuitBase):
    """Outils communs aux lots D2 et D3 : une demande vérifiée, prête pour la mise en concurrence."""

    def verifiee(self, prix_unitaire=100_000, nb_mois=3):
        req = self.demande(prix_unitaire=prix_unitaire, nb_mois=nb_mois)
        self.agir("demandeur", req, "soumettre")
        return self.agir("finance", req, "verifier",
                         imputations=[{"ligne": self.ligne_2.id, "montant": prix_unitaire * nb_mois}]).data


class AchatTests(AchatBase):
    """Lot D2 : de la demande approuvée à la facture (manuel VIII)."""

    def test_repartition_au_prorata(self):
        self.assertEqual(regles.repartir([100_000, 20_000], 90_000), [75_000, 15_000])
        self.assertEqual(regles.repartir([1, 1, 1], 100), [34, 33, 33])

    def test_trois_offres_au_dela_de_250_000_et_justification_si_pas_la_moins_chere(self):
        req = self.verifiee()  # 300 000 FCFA
        self.assertEqual(req["offres_requises"], 3)
        a, b, c = (self.fournisseur(nom) for nom in ("Alpha", "Beta", "Gamma"))
        offres = [self.offre(req, f, m).data for f, m in ((a, 280_000), (b, 260_000))][-1]["offres"]
        self.assertEqual(self.agir("finance", req, "retenir", offre=offres[0]["id"]).status_code, 400)  # 2 offres sur 3
        offres = self.offre(req, c, 310_000).data["offres"]
        self.assertEqual(self.offre(req, c, 300_000).status_code, 400)  # une offre par fournisseur
        par_nom = {o["fournisseur_nom"]: o["id"] for o in offres}
        self.assertEqual(self.agir("finance", req, "retenir", offre=par_nom["Gamma"]).status_code, 400)  # dépasse l'approuvé
        self.assertEqual(self.agir("finance", req, "retenir", offre=par_nom["Alpha"]).status_code, 400)  # pas la moins chère
        retenue = self.agir("finance", req, "retenir", offre=par_nom["Alpha"], commentaire="Délai plus court").data
        self.assertEqual([o["fournisseur_nom"] for o in retenue["offres"] if o["retenue"]], ["Alpha"])
        self.assertEqual(retenue["statut"], "offre_retenue")  # la Direction approuve maintenant, sur 280 000

    def test_approbation_sur_le_montant_de_l_offre_retenue(self):
        req = self.verifiee(prix_unitaire=60_000, nb_mois=1)  # estimé à 60 000 : approbation renforcée attendue
        retenue = self.consulter(req, 45_000)                 # mais l'offre retenue ne coûte que 45 000
        self.assertEqual(retenue["approbations"]["requises"], 1)
        self.assertEqual(self.agir("de", req, "approuver").data["statut"], "approuvee")

    def test_fournisseur_sur_liste_noire_refuse(self):
        req = self.verifiee(prix_unitaire=50_000, nb_mois=1)
        exclu = self.fournisseur("Exclu SARL", liste_noire=True, motif="Livraison non conforme")
        self.assertIn("liste noire", str(self.offre(req, exclu, 40_000).data))

    def test_du_bon_de_commande_a_la_facture(self):
        req = self.verifiee()
        ids = [self.fournisseur(nom) for nom in ("Alpha", "Beta", "Gamma")]
        for fournisseur, montant in zip(ids, (240_000, 250_000, 270_000)):
            offres = self.offre(req, fournisseur, montant).data["offres"]
        self.agir("finance", req, "retenir", offre=offres[0]["id"])  # Alpha, la moins chère
        self.assertEqual(self.approuver(req)["statut"], "approuvee")

        # Le bon de commande : la Direction, pas l'équipe finance ; l'engagement passe à 240 000
        self.assertEqual(self.agir("finance", req, "commander").status_code, 400)
        commande = self.agir("de", req, "commander").data
        self.assertEqual(commande["statut"], "commandee")
        self.assertRegex(commande["bon_commande"]["numero"], r"^BC-\d{4}-001$")
        situation = regles.situation(self.ligne_2)
        self.assertEqual((situation["reserve"], situation["engage"], situation["disponible"]), (0, 240_000, 260_000))

        # Réception : au-delà de 250 000 seulement, la commission est exigée ; ici 240 000 suffit sans
        recue = self.agir("demandeur", req, "receptionner", date="2026-12-20", observations="Salle conforme")
        self.assertEqual(recue.data["statut"], "receptionnee", recue.data)

        # Facture : pas plus que le bon de commande
        self.assertEqual(self.agir("finance", req, "facturer", numero="F-889", date="2026-12-21", montant=250_000).status_code, 400)
        facturee = self.agir("finance", req, "facturer", numero="F-889", date="2026-12-21", montant=240_000).data
        self.assertEqual(facturee["statut"], "facturee")
        self.assertEqual(regles.situation(self.ligne_2)["liquide"], 240_000)
        self.assertEqual([d["etape"] for d in facturee["decisions"]][-6:],
                         ["Mise en concurrence", "Approbation", "Approbation", "Bon de commande", "Réception", "Facture"])

    def test_commission_de_reception_au_dela_de_250_000(self):
        req = self.verifiee()
        for nom, montant in (("Alpha", 290_000), ("Beta", 295_000), ("Gamma", 299_000)):
            offres = self.offre(req, self.fournisseur(nom), montant).data["offres"]
        self.agir("finance", req, "retenir", offre=offres[0]["id"])
        self.approuver(req)
        self.agir("de", req, "commander")
        self.assertIn("commission", str(self.agir("demandeur", req, "receptionner").data))
        recue = self.agir("demandeur", req, "receptionner", commission="K. Yao, A. Traoré, M. Bamba")
        self.assertEqual(recue.data["reception"]["commission"], "K. Yao, A. Traoré, M. Bamba")



class PaiementTests(AchatBase):
    """Lot D3 : paiement, signatures et caisse (manuel VI.4, statuts art. 26)."""

    def facturee(self, prix_unitaire=100_000, nb_mois=3):
        req = self.verifiee(prix_unitaire=prix_unitaire, nb_mois=nb_mois)
        noms = ("Alpha", "Beta", "Gamma") if prix_unitaire * nb_mois > 250_000 else ("Alpha",)
        for i, nom in enumerate(noms):
            offres = self.offre(req, self.fournisseur(nom), prix_unitaire * nb_mois - 1_000 * (len(noms) - i)).data["offres"]
        self.agir("finance", req, "retenir", offre=offres[0]["id"])
        self.approuver(req)
        self.agir("de", req, "commander")
        self.agir("demandeur", req, "receptionner", commission="Commission")
        facture = self.agir("finance", req, "facturer", numero="F-1", date="2026-12-01",
                            montant=Requisition.objects.get(pk=req["id"]).bon_commande.montant).data
        self.assertEqual(facture["statut"], "facturee", facture)
        return facture

    def approvisionner(self, montant, libelle="Retrait bancaire"):
        return self.clients["finance"].post(API + "caisse/", {"montant": montant, "libelle": libelle}, format="json")

    def test_especes_avec_visa_prealable_et_sortie_de_caisse(self):
        req = self.facturee(prix_unitaire=50_000, nb_mois=2)  # 99 000 FCFA facturés
        self.assertIn("caisse", str(self.agir("finance", req, "preparer_paiement", mode="especes").data))  # caisse vide
        caisse = self.approvisionner(150_000).data
        self.assertEqual(caisse["solde"], 150_000)
        self.assertEqual(self.agir("finance", req, "preparer_paiement", mode="especes").data["paiement"]["requises"], ["direction"])
        self.assertEqual(self.agir("demandeur", req, "signer").status_code, 400)  # le demandeur ne signe pas
        payee = self.agir("de", req, "signer").data
        self.assertEqual(payee["statut"], "payee")
        caisse = self.clients["finance"].get(API + "caisse/").data
        self.assertEqual((caisse["solde"], caisse["mouvements"][0]["sens"]), (51_000, "sortie"))
        self.assertTrue(caisse["alertes"])  # sous le fonds de caisse
        self.assertEqual(regles.situation(self.ligne_2)["paye"], 99_000)

    def test_au_dela_de_250_000_cheque_ou_virement_et_double_signature(self):
        req = self.facturee()  # 299 000 FCFA facturés
        self.assertIn("chèque", str(self.agir("finance", req, "preparer_paiement", mode="especes").data))
        self.assertIn("numéro", str(self.agir("finance", req, "preparer_paiement", mode="virement").data))
        prepare = self.agir("finance", req, "preparer_paiement", mode="virement", reference="VIR-0007").data
        self.assertEqual(prepare["paiement"]["requises"], ["direction", "finances"])
        self.assertEqual(self.agir("de", req, "signer").data["statut"], "facturee")  # une signature sur deux
        self.assertEqual(self.agir("pca", req, "signer").status_code, 400)  # la Direction a déjà signé
        payee = self.agir("finance", req, "signer").data
        self.assertEqual((payee["statut"], len(payee["paiement"]["signatures"])), ("payee", 2))
        self.assertEqual(self.clients["finance"].get(API + "caisse/").data["solde"], 0)  # pas de sortie de caisse

    def test_documents_a_imprimer(self):
        brouillon = self.demande()
        doc = self.clients["demandeur"].get(f"{API}requisitions/{brouillon['id']}/impression/").data
        self.assertEqual((doc["signataires"]["demande"]["nom"], doc["signataires"]["demande"]["fonction"]), ("demandeur", "Équipe terrain"))
        self.assertEqual((doc["signataires"]["verification"], doc["signataires"]["approbation"], doc["approuvee"]), (None, None, False))
        self.assertEqual(self.clients["autre"].get(f"{API}requisitions/{brouillon['id']}/impression/").status_code, 404)

        req = self.facturee(prix_unitaire=50_000, nb_mois=2)  # 100 000 FCFA demandés, approbation renforcée
        self.approvisionner(150_000)
        self.agir("finance", req, "preparer_paiement", mode="especes")
        self.agir("de", req, "signer")
        doc = self.clients["demandeur"].get(f"{API}requisitions/{req['id']}/impression/").data
        numero = int(req["reference"].rsplit("-", 1)[1])
        self.assertRegex(doc["autorisation"], rf"^AD-BE/{numero:05d}/\d{{2}}-\d{{4}}$")
        self.assertEqual((doc["total"], doc["total_lettres"], doc["mode_paiement"], doc["approuvee"]),
                         (100_000, "Cent mille francs CFA", "especes", True))
        signataires = {role: (s or {}).get("nom") for role, s in doc["signataires"].items()}
        self.assertEqual(signataires, {"demande": "demandeur", "verification": "finance", "approbation": "de et pca", "decaissement": "finance"})
        self.assertEqual(doc["signataires"]["approbation"]["fonction"], "Direction")
        self.assertEqual(doc["lignes"][0]["montant"], 100_000)

    def test_approvisionnement_reserve_aux_finances(self):
        self.assertEqual(self.clients["de"].post(API + "caisse/", {"montant": 1000, "libelle": "x"}, format="json").status_code, 403)
        self.assertEqual(self.clients["demandeur"].get(API + "caisse/").status_code, 403)
        self.assertIn("origine", str(self.approvisionner(1000, libelle="").data))



class CockpitTests(AchatBase):
    """Vague 1 du design : la file « à traiter » de chacun et le cockpit Finances."""

    def test_chacun_voit_ce_qui_l_attend(self):
        req = self.verifiee(prix_unitaire=60_000, nb_mois=1)
        a_traiter = lambda qui: [(r["reference"], r["action"]) for r in self.clients[qui].get(API + "a-traiter/").data]
        self.assertEqual(a_traiter("finance"), [(req["reference"], "À mettre en concurrence")])
        self.assertEqual(a_traiter("de"), [])
        self.consulter(req, 55_000)
        self.assertEqual(a_traiter("de"), [(req["reference"], "À approuver")])
        self.agir("de", req, "approuver")  # 55 000 : il faut une deuxième personne
        self.assertEqual(a_traiter("de"), [])  # elle a déjà approuvé
        self.assertEqual(a_traiter("pca"), [(req["reference"], "À approuver")])

    def test_cockpit_par_projet(self):
        req = self.verifiee(prix_unitaire=50_000, nb_mois=1)
        self.consulter(req, 45_000)
        self.approuver(req)
        self.agir("de", req, "commander")
        cockpit = self.clients["finance"].get(API + "cockpit/", {"projet": self.projet.id}).data
        self.assertEqual((cockpit["totaux"]["prevu"], cockpit["totaux"]["engage"], cockpit["nb_bons"]), (600_000, 45_000, 1))
        self.assertEqual([l["code"] for l in cockpit["par_ligne"]], ["1.1", "1.2"])
        self.assertEqual(len(cockpit["paye_par_mois"]), 6)
        self.assertIsNone(cockpit["delai_moyen"])  # rien de payé encore
        self.assertEqual(self.clients["demandeur"].get(API + "cockpit/").status_code, 403)

    def test_delai_moyen_ignore_un_paiement_anterieur_a_la_demande(self):
        req = self.verifiee(prix_unitaire=45_000, nb_mois=1)
        self.consulter(req, 45_000)
        self.approuver(req)
        self.agir("de", req, "commander")
        self.agir("demandeur", req, "receptionner", commission="Commission")
        self.agir("finance", req, "facturer", numero="F-1", date="2026-12-01", montant=45_000)
        self.agir("finance", req, "preparer_paiement", mode="virement", reference="VIR-1")
        self.agir("de", req, "signer")
        self.agir("finance", req, "signer")

        cockpit = self.clients["finance"].get(API + "cockpit/").data
        self.assertEqual((cockpit["delai_moyen"], cockpit["nb_payees"], cockpit["delais_incoherents"]),
                         (0.0, 1, 0))  # tout le circuit aujourd'hui

        # Daté avant la demande (import, ancien jeu de démonstration) : hors moyenne, mais signalé.
        Paiement.objects.filter(requisition_id=req["id"]).update(date_execution=date(2020, 1, 1))
        cockpit = self.clients["finance"].get(API + "cockpit/").data
        self.assertIsNone(cockpit["delai_moyen"])
        self.assertEqual((cockpit["nb_payees"], cockpit["delais_incoherents"]), (1, 1))


class RechercheTests(CircuitBase):
    """Vague 3 : la recherche globale ne montre que ce que le profil peut ouvrir."""

    def chercher(self, qui, q):
        return [(r['type'], r['titre']) for r in self.clients[qui].get('/api/dashboard/recherche/', {'q': q}).data]

    def test_chacun_ne_trouve_que_ce_qu_il_peut_ouvrir(self):
        req = self.demande()
        self.fournisseur("Salles Ateliers")
        self.assertIn(('Réquisition', req['reference']), self.chercher("demandeur", "atelier"))
        self.assertNotIn('Réquisition', [t for t, _ in self.chercher("autre", "atelier")])
        self.assertNotIn('Fournisseur', [t for t, _ in self.chercher("autre", "atelier")])
        self.assertNotIn('Projet', [t for t, _ in self.chercher("autre", "going")])
        trouve = self.chercher("finance", "atelier") + self.chercher("finance", "going")
        self.assertIn(('Fournisseur', "Salles Ateliers"), trouve)
        self.assertIn(('Réquisition', req['reference']), trouve)
        self.assertIn(('Projet', "Going Beyond"), trouve)

    def test_terme_trop_court(self):
        self.demande()
        self.assertEqual(self.chercher("finance", "a"), [])
