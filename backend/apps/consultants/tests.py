from datetime import date, timedelta
from decimal import Decimal

from django.test import TestCase
from rest_framework.test import APIClient

from apps.decaissements.models import Requisition
from apps.programmes.models import Programme
from apps.projets.models import Projet
from apps.users.models import Utilisateur

from . import calculs
from .models import Intervenant, Livrable, Mission

API = "/api/consultants/"
J = date
DEMAIN = date.today() + timedelta(days=1)


class ConsultantsTests(TestCase):
    """Mission de 1 000 000 FCFA suivie par le compte « focal » ; taux de retenue par défaut : 7,5 %."""

    def setUp(self):
        programme = Programme.objects.create(nom="Going Beyond", type="incubation", date_debut=J(2026, 1, 1))
        self.projet = Projet.objects.create(programme=programme, intitule="Projet A", date_debut=J(2026, 1, 1))
        self.autre = Projet.objects.create(programme=programme, intitule="Projet B", date_debut=J(2026, 1, 1))
        self.comptes = {n: Utilisateur.objects.create(username=n, role=r) for n, r in
                        (("direction", "direction"), ("finances", "finances"), ("focal", "responsable"),
                         ("collegue", "responsable"), ("merl", "merl"), ("terrain", "terrain"))}
        self.cabinet = Intervenant.objects.create(nom="Cabinet Conseil", cnps_validite=DEMAIN)
        self.mission = Mission.objects.create(intervenant=self.cabinet, intitule="Étude de base", projet=self.projet,
                                              point_focal=self.comptes["focal"], debut=J(2026, 3, 1), honoraires=1_000_000)
        self.client = APIClient()
        self.connecter("direction")

    def connecter(self, nom):
        self.client.force_authenticate(self.comptes[nom])

    def livrable(self, montant=400_000, echeance=J(2026, 4, 1), statut="attendu", **autres):
        return Livrable.objects.create(mission=self.mission, libelle="Rapport", echeance=echeance, montant=montant, statut=statut, **autres)

    def action(self, livrable, action, **donnees):
        return self.client.post(f"{API}livrables/{livrable.id}/{action}/", donnees, format="json")

    def requisition(self, projet=None, statut="approuvee"):
        return Requisition.objects.create(projet=projet or self.projet, demandeur=self.comptes["focal"], objet="Honoraires", statut=statut)

    def test_plafond_des_livrables(self):
        self.livrable(600_000)
        r = self.client.post(f"{API}livrables/", {"mission": self.mission.id, "libelle": "Final", "echeance": "2026-05-01",
                                                   "montant": 400_001}, format="json")
        self.assertEqual(r.status_code, 400)
        r = self.client.post(f"{API}livrables/", {"mission": self.mission.id, "libelle": "Final", "echeance": "2026-05-01",
                                                   "montant": 400_000}, format="json")
        self.assertEqual(r.status_code, 201)
        r = self.client.patch(f"{API}livrables/{r.data['id']}/", {"montant": 400_001}, format="json")
        self.assertEqual(r.status_code, 400)
        r = self.client.patch(f"{API}missions/{self.mission.id}/", {"honoraires": 999_999}, format="json")
        self.assertEqual(r.status_code, 400)
        self.assertEqual(self.client.patch(f"{API}missions/{self.mission.id}/", {"honoraires": 1_000_000}, format="json").status_code, 200)

    def test_circuit_remise_rejet_validation(self):
        l = self.livrable()
        self.assertEqual(self.action(l, "valider").status_code, 400)  # pas encore remis
        self.assertEqual(self.action(l, "remettre").data["statut"], "remis")
        self.connecter("collegue")  # responsable, mais pas point focal de la mission
        self.assertEqual(self.action(l, "valider").status_code, 403)
        self.connecter("focal")
        self.assertEqual(self.action(l, "rejeter").status_code, 400)  # motif obligatoire
        r = self.action(l, "rejeter", motif="Données manquantes")
        self.assertEqual((r.data["statut"], r.data["motif"]), ("rejete", "Données manquantes"))
        self.assertEqual(self.action(l, "remettre").data["statut"], "remis")
        r = self.action(l, "valider")
        self.assertEqual((r.data["statut"], r.data["motif"], r.data["valide_par"], r.data["retenue"]), ("valide", "", self.comptes["focal"].id, 30_000))
        self.assertEqual(self.client.patch(f"{API}livrables/{l.id}/", {"libelle": "Autre"}, format="json").status_code, 400)
        self.assertEqual(self.client.delete(f"{API}livrables/{l.id}/").status_code, 400)
        self.connecter("direction")
        l2 = self.livrable(100_000, statut="remis")
        self.assertEqual(self.action(l2, "valider").status_code, 200)  # la Direction valide aussi

    def test_retards_et_note_moyenne(self):
        hier = date.today() - timedelta(days=1)
        retard, rejete, remis, futur = (self.livrable(1, hier), self.livrable(1, hier, "rejete"),
                                        self.livrable(1, hier, "remis"), self.livrable(1, DEMAIN))
        self.assertEqual([calculs.en_retard(l) for l in (retard, rejete, remis, futur)], [True, True, False, False])
        echeances = self.client.get(f"{API}echeances/").data
        self.assertEqual([e["id"] for e in echeances][:2], [retard.id, rejete.id])
        self.assertIsNone(calculs.note_moyenne(self.cabinet))
        for note in (4, 5, None):
            Mission.objects.create(intervenant=self.cabinet, intitule="Autre", debut=J(2026, 1, 1), note=note)
        self.assertEqual(calculs.note_moyenne(self.cabinet), 4.5)
        self.assertEqual(self.client.get(f"{API}intervenants/").data[0]["note_moyenne"], 4.5)

    def test_liens_de_fichiers_absolus(self):
        self.cabinet.cv.name = "consultants/cv/cv.pdf"
        self.cabinet.save()
        self.livrable(fichier="consultants/livrables/rapport.pdf")
        fiche = self.client.get(f"{API}intervenants/{self.cabinet.id}/").data
        self.assertTrue(fiche["cv"].startswith("http://testserver/"))
        livrables = self.client.get(f"{API}missions/{self.mission.id}/").data["livrables"]
        self.assertTrue(livrables[0]["fichier"].startswith("http://testserver/"))

    def test_retenue_au_taux_fige(self):
        l = self.livrable(333_333, statut="remis")
        self.action(l, "valider")
        self.connecter("finances")
        self.assertEqual(self.client.put(f"{API}reglage/", {"taux_retenue": "10"}, format="json").status_code, 200)
        l.refresh_from_db()
        self.assertEqual((l.taux_retenue, calculs.retenue(l)), (Decimal("7.50"), 25_000))  # 24 999,975 arrondi au franc
        self.connecter("direction")
        l2 = self.livrable(100_000, statut="remis")
        self.assertEqual(self.action(l2, "valider").data["retenue"], 10_000)

    def test_lien_avec_une_requisition_controle(self):
        l = self.livrable(400_000, statut="remis")
        req = self.requisition()
        self.connecter("finances")
        r = self.action(l, "lier", requisition=req.id)
        self.assertIn("validé", r.data["detail"])
        self.connecter("focal")
        self.action(l, "valider")
        self.assertEqual(self.action(l, "lier", requisition=req.id).status_code, 403)  # réservé à la Direction et aux Finances
        self.connecter("finances")
        self.assertIn("autre projet", self.action(l, "lier", requisition=self.requisition(self.autre).id).data["detail"])
        self.assertIn("rejetée", self.action(l, "lier", requisition=self.requisition(statut="rejetee").id).data["detail"])
        self.cabinet.cnps_validite = date.today() - timedelta(days=1)
        self.cabinet.save()
        self.assertIn("CNPS", self.action(l, "lier", requisition=req.id).data["detail"])
        r = self.client.patch(f"{API}intervenants/{self.cabinet.id}/cnps/", {"cnps_validite": DEMAIN.isoformat()}, format="json")
        self.assertTrue(r.data["cnps_valide"])
        self.assertEqual(self.action(l, "lier", requisition=req.id).data["requisition_reference"], req.reference)
        self.assertIsNone(self.action(l, "lier", requisition=None).data["requisition"])

    def test_tableau_des_honoraires(self):
        req = self.requisition(statut="payee")
        self.livrable(400_000, statut="valide", taux_retenue=Decimal("7.50"), requisition=req)
        self.livrable(200_000, statut="valide", taux_retenue=Decimal("7.50"))
        self.livrable(100_000, statut="remis")
        Mission.objects.create(intervenant=self.cabinet, intitule="Annulée", debut=J(2026, 1, 1), honoraires=50_000, statut="annulee")
        t = self.client.get(f"{API}honoraires/").data
        self.assertEqual(len(t["lignes"]), 1)
        self.assertEqual(t["totaux"], {"honoraires": 1_000_000, "valide": 600_000, "retenue": 45_000, "net": 555_000,
                                       "paye": 370_000, "reste": 185_000})

    def test_suppressions_refusees(self):
        self.assertEqual(self.client.delete(f"{API}intervenants/{self.cabinet.id}/").status_code, 400)
        self.livrable(statut="remis")
        self.assertEqual(self.client.delete(f"{API}missions/{self.mission.id}/").status_code, 400)
        vide = Mission.objects.create(intervenant=self.cabinet, intitule="Vide", debut=J(2026, 1, 1))
        self.assertEqual(self.client.delete(f"{API}missions/{vide.id}/").status_code, 204)

    def test_droits(self):
        nouveau = {"nom": "Awa Coach", "statut": "coach", "cnps_validite": "2030-01-01"}
        self.connecter("terrain")
        self.assertEqual(self.client.get(f"{API}intervenants/").status_code, 403)
        self.connecter("merl")
        self.assertEqual(self.client.get(f"{API}honoraires/").status_code, 200)
        self.assertEqual(self.client.post(f"{API}intervenants/", nouveau, format="json").status_code, 403)
        self.connecter("finances")
        self.assertEqual(self.client.post(f"{API}intervenants/", nouveau, format="json").status_code, 403)
        self.connecter("focal")
        r = self.client.post(f"{API}intervenants/", nouveau, format="json")
        self.assertEqual((r.status_code, r.data["cnps_validite"]), (201, None))  # la CNPS ne passe que par la Direction ou les Finances
        self.assertEqual(self.client.patch(f"{API}intervenants/{r.data['id']}/cnps/", {"cnps_validite": "2030-01-01"}, format="json").status_code, 403)
        self.assertEqual(self.client.put(f"{API}reglage/", {"taux_retenue": "5"}, format="json").status_code, 403)
        self.assertCountEqual([c["id"] for c in self.client.get(f"{API}points-focaux/").data],
                              [self.comptes[n].id for n in ("direction", "focal", "collegue")])
