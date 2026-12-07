from datetime import date, timedelta

from django.test import TestCase
from rest_framework.test import APIClient

from apps.financements.models import Bailleur
from apps.planification.models import Action, AxeStrategique, BudgetAnnuel, ObjectifStrategique, PlanStrategique
from apps.programmes.models import Programme
from apps.propositions.models import LigneBudget, Proposition
from apps.users.models import Utilisateur

from . import calculs
from .models import Opportunite, Piece, Tache

API = "/api/opportunites/"
AUJ = date.today()
J = timedelta


class OpportunitesTests(TestCase):

    def setUp(self):
        self.programme = Programme.objects.create(nom="Going Beyond", type="incubation", date_debut=date(2026, 1, 1))
        self.bailleur = Bailleur.objects.create(nom="Fondation Test", type="fondation")
        self.comptes = {r: Utilisateur.objects.create(username=r, role=r) for r in ("direction", "responsable", "finances", "merl", "terrain")}
        plan = PlanStrategique.objects.create(intitule="Plan 2026-2030", code="PS-26", annee_debut=2026, statut="en_execution")
        objectif = ObjectifStrategique.objects.create(plan=plan, numero=1, libelle="Impact")
        self.axe_emploi = AxeStrategique.objects.create(objectif=objectif, numero=1, libelle="Emploi et insertion des jeunes")
        AxeStrategique.objects.create(objectif=objectif, numero=2, libelle="Gouvernance associative")
        action = Action.objects.create(axe=self.axe_emploi, libelle="Incubation")
        BudgetAnnuel.objects.create(action=action, annee=2026, budget=10_000_000, financement_exterieur=3_000_000, fonds_propres=1_000_000)
        self.client = APIClient()
        self.connecter("responsable")

    def connecter(self, role):
        self.client.force_authenticate(self.comptes[role])

    def creer(self, **autres):
        donnees = {"intitule": "Insertion professionnelle des jeunes femmes", "bailleur": self.bailleur.id,
                   "date_limite": str(AUJ + J(days=30)), **autres}
        r = self.client.post(f"{API}opportunites/", donnees, format="json")
        self.assertEqual(r.status_code, 201, r.data)
        return Opportunite.objects.get(pk=r.data["id"])

    def action(self, o, action, **donnees):
        return self.client.post(f"{API}opportunites/{o.id}/{action}/", donnees, format="json")

    def noter(self, o, note=3):
        for n in o.notes.all():
            self.assertEqual(self.client.patch(f"{API}notes/{n.id}/", {"note": note}, format="json").status_code, 200)

    def decider_go(self, o):
        self.noter(o)
        self.assertEqual(self.action(o, "transmettre").status_code, 200)
        self.connecter("direction")
        r = self.action(o, "go", commentaire="Aligné sur l'axe 1")
        self.assertEqual(r.status_code, 200, r.data)
        o.refresh_from_db()
        return o

    def test_reference_grille_et_axe_propose(self):
        o = self.creer(theme="emploi")
        self.assertEqual(o.reference, f"OPP-{AUJ.year}-001")
        self.assertEqual(o.axe, self.axe_emploi)
        self.assertEqual(o.notes.count(), 7)
        self.assertIsNone(self.creer(intitule="Achat de véhicules").axe)

    def test_score_pondere_et_transmission(self):
        o = self.creer()
        self.assertIn("Notez tous les critères", self.action(o, "transmettre").data["detail"])
        alignement = o.notes.get(libelle="Alignement stratégique")
        alignement.poids = 3
        alignement.save()
        self.noter(o, 3)
        self.client.patch(f"{API}notes/{alignement.id}/", {"note": 5}, format="json")
        fiche = self.client.get(f"{API}opportunites/{o.id}/").data
        self.assertEqual((fiche["score"], fiche["seuil_go"]), (73, 60))  # (15 + 6 × 3) / 45
        self.assertEqual(self.action(o, "transmettre").data["statut"], "de")
        self.assertEqual(self.client.patch(f"{API}notes/{alignement.id}/", {"note": 1}, format="json").status_code, 400)

    def test_decision_reservee_a_la_de_et_no_go_motive(self):
        o = self.creer()
        self.noter(o)
        self.action(o, "transmettre")
        self.assertEqual(self.action(o, "go").status_code, 403)
        self.connecter("direction")
        self.assertIn("motif", self.action(o, "no_go").data["detail"])
        r = self.action(o, "no_go", commentaire="Hors de notre zone")
        self.assertEqual((r.data["statut"], r.data["motif_decision"], r.data["decide_par_nom"]), ("no_go", "Hors de notre zone", "direction"))
        self.assertEqual(self.client.patch(f"{API}opportunites/{o.id}/", {"theme": "x"}, format="json").status_code, 400)

    def test_go_cree_la_proposition_et_le_retroplanning(self):
        o = self.creer(reference_appel="AAP-2026-07", date_questions=str(AUJ + J(days=10)), montant=50_000_000)
        self.noter(o)
        self.action(o, "transmettre")
        self.connecter("direction")
        self.assertIn("programme", self.action(o, "go").data["detail"])
        self.client.patch(f"{API}opportunites/{o.id}/", {"programme": self.programme.id}, format="json")
        r = self.action(o, "go")
        self.assertEqual(r.data["statut"], "go")
        p = Proposition.objects.get(pk=r.data["proposition"])
        self.assertEqual((p.appel, p.type, p.plafond, p.bailleur, p.sections.count()), ("AAP-2026-07", "complete", 50_000_000, self.bailleur, 8))
        echeances = {t["libelle"]: t["echeance"] for t in r.data["taches"]}
        self.assertEqual(len(echeances), 8)
        self.assertEqual(echeances["Analyse du dossier et répartition des rôles"], str(AUJ + J(days=9)))
        self.assertEqual(echeances["Questions de clarification au bailleur"], str(AUJ + J(days=10)))
        self.assertEqual(echeances["Dépôt de l'offre"], str(AUJ + J(days=29)))
        self.assertIn("PROP-", self.action(o, "soumettre").data["detail"])
        # un Go tardif ramène les échéances passées à aujourd'hui
        tardive = Opportunite.objects.create(intitule="Tardive", bailleur=self.bailleur, date_limite=AUJ + J(days=4), programme=self.programme)
        calculs.go(tardive, self.comptes["direction"], AUJ)
        self.assertEqual(min(t.echeance for t in tardive.taches.all()), AUJ)

    def test_l_opportunite_suit_la_proposition(self):
        o = self.creer(programme=self.programme.id)
        o = self.decider_go(o)
        p = o.proposition
        LigneBudget.objects.create(proposition=p, categorie="activites", libelle="Ateliers", activite="Formation", quantite=2, cout_unitaire=1_500_000, cofinance=500_000)
        Proposition.objects.filter(pk=p.pk).update(statut="validee")
        self.client.post(f"/api/propositions/propositions/{p.id}/soumettre/", {}, format="json")
        o.refresh_from_db()
        self.assertEqual((o.statut, o.date_soumission), ("soumise", AUJ))
        r = self.client.post(f"/api/propositions/propositions/{p.id}/retenir/", {}, format="json")
        self.assertEqual(r.status_code, 200, r.data)
        o.refresh_from_db()
        self.assertEqual((o.statut, o.montant_obtenu), ("retenue", 2_500_000))

    def test_suivi_sans_proposition_liee(self):
        o = self.decider_go(self.creer(programme=self.programme.id))
        o.proposition.delete()
        o.refresh_from_db()
        self.assertEqual(self.action(o, "retenir").status_code, 400)
        self.assertEqual(self.action(o, "soumettre").data["statut"], "soumise")
        self.assertIn("montant", self.action(o, "retenir").data["detail"])
        self.assertEqual(self.action(o, "retenir", montant_obtenu=4_000_000).data["montant_obtenu"], 4_000_000)

    def test_alertes_de_depot_taches_et_pieces(self):
        o = Opportunite(intitule="X", bailleur=self.bailleur, date_limite=AUJ)
        textes = lambda jours: [a["texte"] for a in calculs.alertes(o, AUJ - J(days=jours), [])]  # noqa: E731
        self.assertEqual(textes(16), [])
        self.assertEqual(textes(15), ["J-15 : dépôt dans 15 jours"])
        self.assertEqual(textes(7), ["J-7 : dépôt dans 7 jours"])
        self.assertEqual(calculs.alertes(o, AUJ - J(days=1), [])[0], {"niveau": "rouge", "texte": "J-2 : dépôt dans 1 jour"})
        self.assertIn("dépassée", textes(-1)[0])
        o.statut = Opportunite.Statut.GO
        retard = Tache(libelle="Budget", echeance=AUJ - J(days=1))
        self.assertEqual(calculs.alertes(o, AUJ - J(days=20), [retard]), [])
        self.assertEqual(calculs.alertes(o, AUJ, [retard])[1]["texte"], "Tâche en retard : Budget")
        o.statut = Opportunite.Statut.SOUMISE
        self.assertEqual(calculs.alertes(o, AUJ + J(days=3), [retard]), [])
        piece = Piece(libelle="Attestation fiscale", date_validite=AUJ + J(days=20))
        self.assertEqual(calculs.alerte_piece(piece, AUJ)["niveau"], "orange")
        self.assertEqual(calculs.alerte_piece(piece, AUJ + J(days=21))["niveau"], "rouge")
        self.assertIsNone(calculs.alerte_piece(piece, AUJ - J(days=11)))

    def test_pipeline(self):
        autre = Bailleur.objects.create(nom="Agence Test", type="agence")
        base = {"bailleur": self.bailleur, "date_limite": date(2026, 6, 30)}
        Opportunite.objects.create(intitule="A", statut="retenue", montant_sollicite=1_000_000, montant_obtenu=900_000, theme="emploi", **base)
        Opportunite.objects.create(intitule="B", statut="rejetee", montant=3_000_000, theme="emploi", **base)
        Opportunite.objects.create(intitule="C", statut="soumise", montant_sollicite=2_000_000, probabilite=50, bailleur=autre, date_limite=date(2026, 9, 1))
        Opportunite.objects.create(intitule="D", statut="veille", montant=5_000_000, **base)
        Opportunite.objects.create(intitule="E", statut="retenue", montant_obtenu=7_000_000, bailleur=autre, date_limite=date(2025, 6, 1))
        p = calculs.pipeline(2026)
        self.assertEqual((p["nombre"], p["sollicite"], p["en_attente"], p["pondere"], p["obtenu"], p["taux_succes"]),
                         (4, 6_000_000, 2_000_000, 1_000_000, 900_000, 50))
        self.assertEqual(p["par_bailleur"], [{"cle": "Fondation Test", "retenues": 1, "rejetees": 1, "obtenu": 900_000, "taux": 50}])
        self.assertEqual(p["par_theme"][0]["cle"], "emploi")
        self.assertEqual(p["besoin"], {"plan": "Plan 2026-2030", "mab": 6_000_000, "ptba": None})
        self.assertEqual(self.client.get(f"{API}pipeline/?annee=2026").data["obtenu"], 900_000)

    def test_droits(self):
        o = self.creer()
        self.connecter("merl")
        self.assertEqual(self.client.get(f"{API}opportunites/").status_code, 200)
        self.assertEqual(self.client.post(f"{API}opportunites/", {}, format="json").status_code, 403)
        self.assertEqual(self.client.post(f"{API}avis/", {"opportunite": o.id, "avis": "reserve", "commentaire": "Délai court"}, format="json").status_code, 201)
        self.connecter("finances")
        self.assertEqual(self.client.post(f"{API}pieces/", {"type": "attestation_fiscale", "libelle": "Attestation DGI 2026"}, format="json").status_code, 201)
        self.connecter("responsable")
        self.assertEqual(self.client.put(f"{API}reglage/", {"seuil_go": 50}, format="json").status_code, 403)
        self.connecter("terrain")
        self.assertEqual(self.client.get(f"{API}opportunites/").status_code, 403)
