from datetime import date

from django.test import TestCase
from rest_framework.test import APIClient

from apps.comptabilite.models import Compte, CompteTresorerie, Ecriture, Exercice, Journal, Schema
from apps.programmes.models import Programme
from apps.projets.models import Projet
from apps.users.models import Utilisateur

from .models import FicheDepense, LigneBesoin, LigneBudgetaire, Paiement, Requisition

API = "/api/decaissements/"


class FicheBase(TestCase):
    """Un décaissement payé de 100 000 FCFA, prêt à être justifié."""

    def setUp(self):
        programme = Programme.objects.create(nom="Going Beyond", type="incubation", date_debut=date(2026, 1, 1))
        self.projet = Projet.objects.create(programme=programme, intitule="Going Beyond", date_debut=date(2026, 1, 1))
        self.ligne = LigneBudgetaire.objects.create(projet=self.projet, code="1.1", libelle="Formations", montant_prevu=1_000_000)
        self.demandeur = Utilisateur.objects.create_user("demandeur", password="x", role="terrain")
        self.autre = Utilisateur.objects.create_user("autre", password="x", role="terrain")
        self.finance = Utilisateur.objects.create_user("finance", password="x", role="finances")
        self.direction = Utilisateur.objects.create_user("direction", password="x", role="direction")
        self.clients = {nom: self.client_pour(utilisateur) for nom, utilisateur in [
            ("demandeur", self.demandeur), ("autre", self.autre), ("finance", self.finance), ("direction", self.direction)]}

        self.requisition = Requisition.objects.create(projet=self.projet, demandeur=self.demandeur, objet="Atelier d'orientation")
        LigneBesoin.objects.create(requisition=self.requisition, designation="Location de salle", quantite=1,
                                   prix_unitaire=100_000, premier_mois=date(2026, 11, 1), nb_mois=1)
        Paiement.objects.create(requisition=self.requisition, mode="virement", reference="VIR-2026-01", montant=100_000,
                                prepare_par=self.finance, date_execution=date(2026, 11, 10))
        self.requisition.statut = Requisition.Statut.PAYEE
        self.requisition.save(update_fields=["statut"])

        # Comptabilité du retour de monnaie : exercice ouvert, journal OD et contrepartie paramétrée par le RAF
        self.exercice = Exercice.objects.create(code="2026", debut=date(2026, 1, 1), fin=date(2026, 12, 31))
        self.journal = Journal.objects.get(code="OD")  # posé par la migration des journaux
        self.compte_banque = Compte.objects.create(numero="521", intitule="Banque", classe=5, imputable=True)
        self.compte_contrepartie = Compte.objects.create(numero="4718", intitule="Avances à justifier", classe=4, imputable=True)
        Schema.objects.create(evenement=Schema.Evenement.RETOUR_MONNAIE, journal=self.journal,
                              compte_credit=self.compte_contrepartie, modifie_par=self.finance)
        self.tresorerie = CompteTresorerie.objects.create(libelle="Banque principale", type="banque", compte=self.compte_banque)

    @staticmethod
    def client_pour(utilisateur):
        api = APIClient()
        api.force_authenticate(utilisateur)
        return api

    def creer_fiche(self, qui="demandeur", **donnees):
        reponse = self.clients[qui].post(f"{API}requisitions/{self.requisition.id}/fiche/", donnees, format="json")
        self.assertEqual(reponse.status_code, 201, reponse.data)
        return reponse.data

    def ajouter_ligne(self, fiche, montant, **donnees):
        reponse = self.clients["demandeur"].post(f"{API}fiches/{fiche['id']}/lignes/", {
            "designation": "Achat de matériel", "quantite": 1, "cout_unitaire": montant, **donnees}, format="json")
        self.assertEqual(reponse.status_code, 201, reponse.data)
        return reponse.data

    def agir(self, fiche, action, qui="finance", **donnees):
        return self.clients[qui].post(f"{API}fiches/{fiche['id']}/{action}/", donnees, format="json")

    def retour(self, fiche, montant, qui="demandeur", **donnees):
        reponse = self.clients[qui].post(f"{API}fiches/{fiche['id']}/retours/", {
            "montant": montant, "mode": "virement", "compte_tresorerie": self.tresorerie.id,
            "reference": "VIR-RET-01", "date": "2026-11-25", **donnees}, format="json")
        self.assertEqual(reponse.status_code, 201, reponse.data)
        return reponse.data

    def fiche_soumise(self, montant=100_000):
        fiche = self.creer_fiche()
        fiche = self.ajouter_ligne(fiche, montant)
        self.assertEqual(self.agir(fiche, "soumettre", qui="demandeur").status_code, 200)
        return self.agir(fiche, "verifier").data


class CreationEtLignesTests(FicheBase):
    """T13 : fiche liée au décaissement initial, plusieurs dépenses totalisées."""

    def test_t13_fiche_rattachee_au_paiement_et_lignes_totalisees(self):
        fiche = self.creer_fiche(service="Programmes", periode="Novembre 2026", lieu="Abidjan")
        self.assertTrue(fiche["reference"].startswith("FD-"))
        self.assertEqual(fiche["requisition"]["id"], self.requisition.id)
        self.assertEqual(fiche["paiement"]["montant"], 100_000)
        self.assertEqual(fiche["paiement"]["reference"], "VIR-2026-01")
        self.assertEqual(fiche["beneficiaire"], "demandeur")
        self.assertEqual(fiche["resume"], {"decaisse": 100_000, "depenses_justifiees": 0, "solde_non_utilise": 100_000,
                                           "retours_confirmes": 0, "retours_en_attente": 0, "reliquat": 100_000,
                                           "reste_a_declarer": 100_000})

        self.ajouter_ligne(fiche, 4_500, designation="Ramettes", justificatif="Reçu 41")
        fiche = self.ajouter_ligne(fiche, 30_000, designation="Transport")
        fiche = self.ajouter_ligne(fiche, 25_500, designation="Restauration")
        self.assertEqual([ligne["montant"] for ligne in fiche["lignes"]], [4_500, 30_000, 25_500])
        self.assertEqual(fiche["resume"]["depenses_justifiees"], 60_000)
        self.assertEqual(fiche["resume"]["solde_non_utilise"], 40_000)

        liste = self.clients["demandeur"].get(f"{API}fiches/").data
        self.assertEqual([(f["reference"], f["depenses_justifiees"]) for f in liste], [(fiche["reference"], 60_000)])

    def test_une_seule_fiche_par_demande_et_pas_avant_le_paiement(self):
        self.creer_fiche()
        self.assertEqual(self.clients["demandeur"].post(
            f"{API}requisitions/{self.requisition.id}/fiche/", {}, format="json").status_code, 400)

        en_attente = Requisition.objects.create(projet=self.projet, demandeur=self.demandeur, objet="Non payée")
        reponse = self.clients["demandeur"].post(f"{API}requisitions/{en_attente.id}/fiche/", {}, format="json")
        self.assertEqual(reponse.status_code, 400)
        self.assertIn("après l'exécution du paiement", str(reponse.data))

    def test_fiche_invisible_pour_un_autre_agent(self):
        fiche = self.creer_fiche()
        self.assertEqual(self.clients["autre"].get(f"{API}fiches/{fiche['id']}/").status_code, 404)
        self.assertEqual(self.clients["autre"].post(f"{API}fiches/{fiche['id']}/lignes/", {
            "designation": "X", "cout_unitaire": 1}, format="json").status_code, 404)


class ComplementTests(FicheBase):
    """T14 et T15 : compléments rattachés à la fiche et cumul des décaissements."""

    def test_t14_complement_reprend_la_fiche_et_suit_le_circuit(self):
        fiche = self.creer_fiche()
        reponse = self.clients["demandeur"].post(f"{API}fiches/{fiche['id']}/complements/", {
            "montant": 20_000, "justification": "Le transport a coûté plus cher que prévu."}, format="json")
        self.assertEqual(reponse.status_code, 201, reponse.data)
        complement = reponse.data["complements"][0]
        self.assertEqual(complement["montant"], 20_000)
        self.assertEqual(complement["statut"], "brouillon")
        self.assertIn(fiche["reference"], complement["objet"] + complement["justification"])

        demande = Requisition.objects.get(pk=complement["requisition"])
        self.assertEqual(demande.projet_id, self.projet.id)
        self.assertEqual(demande.demandeur, self.demandeur)
        self.assertIn(fiche["reference"], demande.justification)

        # Circuit habituel : soumission par le bénéficiaire, puis vérification finance
        self.assertEqual(self.clients["demandeur"].post(
            f"{API}requisitions/{demande.id}/soumettre/").status_code, 200)
        verifiee = self.clients["finance"].post(f"{API}requisitions/{demande.id}/verifier/", {
            "imputations": [{"ligne": self.ligne.id, "montant": 20_000}]}, format="json")
        self.assertEqual(verifiee.status_code, 200, verifiee.data)
        self.assertEqual(verifiee.data["statut"], "verifiee")

    def test_t15_complements_successifs_et_cumul_decaisse(self):
        fiche = self.creer_fiche()
        for montant in (10_000, 15_000):
            reponse = self.clients["demandeur"].post(f"{API}fiches/{fiche['id']}/complements/", {
                "montant": montant, "justification": "Dépense supplémentaire"}, format="json")
            self.assertEqual(reponse.status_code, 201, reponse.data)
            complement = reponse.data["complements"][-1]
            Paiement.objects.create(requisition_id=complement["requisition"], mode="virement", reference=f"VIR-{montant}",
                                    montant=montant, prepare_par=self.finance, date_execution=date(2026, 11, 20))

        fiche = self.clients["demandeur"].get(f"{API}fiches/{fiche['id']}/").data
        self.assertEqual(len(fiche["complements"]), 2)
        self.assertEqual([c["montant"] for c in fiche["complements"]], [10_000, 15_000])
        self.assertEqual(fiche["resume"]["decaisse"], 125_000)

    def test_complement_refuse_sur_fiche_cloturee(self):
        fiche = self.ajouter_ligne(self.creer_fiche(), 100_000)
        self.agir(fiche, "soumettre", qui="demandeur")
        self.agir(fiche, "verifier")
        self.assertEqual(self.agir(fiche, "cloturer").status_code, 200)
        reponse = self.clients["demandeur"].post(f"{API}fiches/{fiche['id']}/complements/", {
            "montant": 5_000, "justification": "Trop tard"}, format="json")
        self.assertEqual(reponse.status_code, 400)


class RetourMonnaieTests(FicheBase):
    """T16 et T17 : retour partiel en attente, puis confirmation et crédit du compte."""

    def test_t16_retour_partiel_laisse_le_reliquat_visible(self):
        fiche = self.ajouter_ligne(self.creer_fiche(), 60_000)
        fiche = self.retour(fiche, 15_000)
        retour = fiche["retours"][0]
        self.assertEqual(retour["statut"], "declare")
        self.assertEqual(retour["montant"], 15_000)
        self.assertEqual(retour["mode"], "virement")
        self.assertEqual(fiche["resume"]["solde_non_utilise"], 40_000)
        self.assertEqual(fiche["resume"]["retours_confirmes"], 0)
        self.assertEqual(fiche["resume"]["retours_en_attente"], 15_000)
        self.assertEqual(fiche["resume"]["reliquat"], 40_000)
        self.assertEqual(fiche["resume"]["reste_a_declarer"], 25_000)

    def test_retour_superieur_au_reliquat_refuse(self):
        fiche = self.ajouter_ligne(self.creer_fiche(), 90_000)
        reponse = self.clients["demandeur"].post(f"{API}fiches/{fiche['id']}/retours/", {
            "montant": 20_000, "mode": "caisse", "compte_tresorerie": self.tresorerie.id, "reference": "REC-1"},
            format="json")
        self.assertEqual(reponse.status_code, 400)
        self.assertIn("reliquat", str(reponse.data))

    def test_t17_confirmation_credite_le_compte_de_tresorerie(self):
        fiche = self.ajouter_ligne(self.creer_fiche(), 60_000)
        fiche = self.retour(fiche, 15_000)
        retour_id = fiche["retours"][0]["id"]

        reponse = self.clients["finance"].post(f"{API}retours/{retour_id}/confirmer/")
        self.assertEqual(reponse.status_code, 200, reponse.data)
        retour = reponse.data["retours"][0]
        self.assertEqual(retour["statut"], "confirme")
        self.assertEqual(retour["confirme_par"], "finance")
        self.assertIsNotNone(retour["ecriture"])
        self.assertEqual(reponse.data["resume"]["retours_confirmes"], 15_000)
        self.assertEqual(reponse.data["resume"]["reliquat"], 25_000)

        ecriture = Ecriture.objects.get(pk=retour["ecriture"])
        self.assertEqual(ecriture.statut, Ecriture.Statut.BROUILLARD)  # proposée, validée par un autre profil
        debit = ecriture.lignes.get(debit__gt=0)
        self.assertEqual((debit.compte, debit.debit), (self.compte_banque, 15_000))
        self.assertEqual(ecriture.lignes.get(credit__gt=0).compte, self.compte_contrepartie)
        self.assertEqual(ecriture.piece, f"{fiche['reference']}-R{retour_id}")

    def test_la_personne_qui_declare_ne_confirme_pas_son_retour(self):
        fiche = self.ajouter_ligne(self.creer_fiche(), 50_000)
        fiche = self.retour(fiche, 10_000)
        reponse = self.clients["demandeur"].post(f"{API}retours/{fiche['retours'][0]['id']}/confirmer/")
        self.assertEqual(reponse.status_code, 400)
        self.assertIn("ne peut pas le confirmer", str(reponse.data))


class ClotureTests(FicheBase):
    """T18 : clôture bloquée tant que le reliquat n'est pas retourné ou régularisé."""

    def test_t18_cloture_bloquee_puis_derogation_de_la_direction(self):
        fiche = self.ajouter_ligne(self.creer_fiche(), 60_000)
        self.assertEqual(self.agir(fiche, "soumettre", qui="demandeur").status_code, 200)
        verifiee = self.agir(fiche, "verifier")
        self.assertEqual(verifiee.status_code, 200)
        self.assertEqual(verifiee.data["statut"], "a_regulariser")

        bloquee = self.agir(fiche, "cloturer")
        self.assertEqual(bloquee.status_code, 400)
        self.assertIn("Reliquat de 40 000 FCFA non retourné", str(bloquee.data))

        self.assertEqual(self.agir(fiche, "cloturer", derogation=True, motif="Perte documentée").status_code, 400)
        autorisee = self.agir(fiche, "cloturer", qui="direction", derogation=True, motif="Reliquat abandonné par le bénéficiaire")
        self.assertEqual(autorisee.status_code, 200, autorisee.data)
        self.assertEqual(autorisee.data["statut"], "cloturee")
        self.assertTrue(autorisee.data["derogation"])
        self.assertEqual(autorisee.data["motif_derogation"], "Reliquat abandonné par le bénéficiaire")
        self.assertEqual(autorisee.data["cloturee_par"], "direction")

    def test_cloture_apres_retour_confirme_et_sans_derogation(self):
        fiche = self.ajouter_ligne(self.creer_fiche(), 60_000)
        fiche = self.retour(fiche, 40_000)
        self.clients["finance"].post(f"{API}retours/{fiche['retours'][0]['id']}/confirmer/")
        self.agir(fiche, "soumettre", qui="demandeur")
        verifiee = self.agir(fiche, "verifier")
        self.assertEqual(verifiee.data["statut"], "en_verification")
        self.assertEqual(verifiee.data["resume"]["reliquat"], 0)
        cloturee = self.agir(fiche, "cloturer")
        self.assertEqual(cloturee.status_code, 200, cloturee.data)
        self.assertEqual(cloturee.data["statut"], "cloturee")
        self.assertFalse(cloturee.data["derogation"])

    def test_retour_declare_non_confirme_bloque_la_cloture(self):
        fiche = self.ajouter_ligne(self.creer_fiche(), 60_000)
        fiche = self.retour(fiche, 40_000)
        self.agir(fiche, "soumettre", qui="demandeur")
        verifiee = self.agir(fiche, "verifier")
        self.assertEqual(verifiee.data["statut"], "a_regulariser")  # retour encore en attente
        self.assertEqual(self.agir(fiche, "cloturer").status_code, 400)

    def test_soumission_exige_une_ligne_et_une_fiche_non_cloturee(self):
        fiche = self.creer_fiche()
        self.assertEqual(self.agir(fiche, "soumettre", qui="demandeur").status_code, 400)
        self.ajouter_ligne(fiche, 10_000)
        self.assertEqual(self.agir(fiche, "soumettre", qui="demandeur").status_code, 200)
        self.assertEqual(FicheDepense.objects.get(pk=fiche["id"]).statut, FicheDepense.Statut.SOUMISE)
