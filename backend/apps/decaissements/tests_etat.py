from datetime import date

from apps.projets.models import Projet

from .models import LigneBesoin, Paiement, Requisition
from .tests_fiches import API, FicheBase


class EtatJustificationsTests(FicheBase):
    """État de justification (CDC §14) : une ligne par fiche, puis par bénéficiaire et par projet."""

    def demande_payee(self, projet, demandeur, montant, jour):
        requisition = Requisition.objects.create(projet=projet, demandeur=demandeur, objet=f"Demande {montant}")
        LigneBesoin.objects.create(requisition=requisition, designation="Prestation", quantite=1,
                                   prix_unitaire=montant, premier_mois=date(2026, 11, 1), nb_mois=1)
        Paiement.objects.create(requisition=requisition, mode="virement", reference=f"VIR-{montant}", montant=montant,
                                prepare_par=self.finance, date_execution=jour)
        requisition.statut = Requisition.Statut.PAYEE
        requisition.save(update_fields=["statut"])
        return requisition

    def deuxieme_fiche(self):
        autre_projet = Projet.objects.create(programme=self.projet.programme, intitule="Deuxième projet",
                                             date_debut=date(2026, 1, 1))
        demande = self.demande_payee(autre_projet, self.autre, 50_000, date(2026, 11, 12))
        fiche = self.clients["autre"].post(f"{API}requisitions/{demande.id}/fiche/", {}, format="json").data
        self.clients["autre"].post(f"{API}fiches/{fiche['id']}/lignes/",
                                   {"designation": "Achat", "quantite": 1, "cout_unitaire": 50_000}, format="json")
        return autre_projet, fiche

    def etat(self, qui="finance", **params):
        reponse = self.clients[qui].get(f"{API}etats/justifications/", params)
        self.assertEqual(reponse.status_code, 200, reponse.data)
        return reponse.data

    def test_totaux_et_regroupements_par_beneficiaire_et_projet(self):
        fiche = self.ajouter_ligne(self.creer_fiche(), 60_000)
        fiche = self.retour(fiche, 15_000)
        self.clients["finance"].post(f"{API}retours/{fiche['retours'][0]['id']}/confirmer/")
        autre_projet, _ = self.deuxieme_fiche()

        etat = self.etat()
        self.assertEqual(etat["totaux"]["nb_fiches"], 2)
        self.assertEqual(etat["totaux"]["decaisse_initial"], 150_000)
        self.assertEqual(etat["totaux"]["decaisse"], 150_000)
        self.assertEqual(etat["totaux"]["depenses_justifiees"], 110_000)
        self.assertEqual(etat["totaux"]["retours_confirmes"], 15_000)
        self.assertEqual(etat["totaux"]["reliquat"], 25_000)

        self.assertEqual([(l["reference"], l["decaisse_initial"], l["decaisse_complements"]) for l in etat["lignes"]],
                         [("FD-2026-001", 100_000, 0), ("FD-2026-002", 50_000, 0)])
        self.assertEqual([(g["nom"], g["nb_fiches"], g["reliquat"]) for g in etat["par_beneficiaire"]],
                         [("autre", 1, 0), ("demandeur", 1, 25_000)])
        self.assertEqual([(g["code"], g["nb_fiches"], g["decaisse"]) for g in etat["par_projet"]],
                         [(self.projet.code, 1, 100_000), (autre_projet.code, 1, 50_000)])

    def test_complements_payes_comptes_dans_le_decaisse(self):
        fiche = self.creer_fiche()
        for montant, paye in [(30_000, True), (5_000, False)]:
            reponse = self.clients["demandeur"].post(f"{API}fiches/{fiche['id']}/complements/", {
                "montant": montant, "justification": "Dépassement"}, format="json")
            complement = reponse.data["complements"][-1]
            if paye:
                Paiement.objects.create(requisition_id=complement["requisition"], mode="virement",
                                        reference=f"VIR-{montant}", montant=montant, prepare_par=self.finance,
                                        date_execution=date(2026, 11, 20))

        etat = self.etat()
        ligne = etat["lignes"][0]
        self.assertEqual((ligne["decaisse_initial"], ligne["decaisse_complements"], ligne["decaisse"]),
                         (100_000, 30_000, 130_000))
        self.assertEqual(etat["totaux"]["decaisse_complements"], 30_000)
        self.assertEqual(etat["par_projet"][0]["decaisse_complements"], 30_000)

    def test_filtres_par_projet_beneficiaire_et_periode(self):
        self.creer_fiche()
        autre_projet, fiche = self.deuxieme_fiche()

        self.assertEqual([l["reference"] for l in self.etat(projet=autre_projet.id)["lignes"]], [fiche["reference"]])
        self.assertEqual([l["reference"] for l in self.etat(beneficiaire=self.autre.id)["lignes"]], [fiche["reference"]])
        # Le premier paiement date du 10/11/2026, le second du 12/11/2026
        self.assertEqual([l["reference"] for l in self.etat(du="2026-11-11", au="2026-11-30")["lignes"]],
                         [fiche["reference"]])
        self.assertEqual(self.etat(du="2026-11-11")["filtres"]["du"], "2026-11-11")

    def test_etat_reserve_a_la_direction_et_aux_finances(self):
        self.creer_fiche()
        self.assertEqual(self.clients["demandeur"].get(f"{API}etats/justifications/").status_code, 403)
        self.assertEqual(self.clients["direction"].get(f"{API}etats/justifications/").status_code, 200)
