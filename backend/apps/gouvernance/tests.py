from datetime import date, timedelta

from django.test import SimpleTestCase, TestCase
from rest_framework.test import APIClient

from apps.users.models import Utilisateur

from . import regles
from .models import Mandat, Organe

API = "/api/gouvernance/"


def organe(**champs):
    """Organe non enregistré, pour tester les règles sans base."""
    return Organe(code="X", nom="X", **champs)


def client(role="direction"):
    api = APIClient()
    api.force_authenticate(Utilisateur.objects.create_user(role, password="x", role=role))
    return api


class ReglesTests(SimpleTestCase):

    def test_quorum_des_deux_tiers(self):
        ag = organe(quorum_numerateur=2, quorum_denominateur=3, quorum_strict=False)
        self.assertEqual([regles.voix_requises(ag, membres) for membres in (20, 21, 30)], [14, 14, 20])

    def test_quorum_a_la_majorite_des_membres(self):
        ca = organe(quorum_numerateur=1, quorum_denominateur=2, quorum_strict=True)
        self.assertEqual([regles.voix_requises(ca, membres) for membres in (20, 21, 6)], [11, 11, 4])

    def test_majorite_des_voix_exprimees(self):
        ca = organe(majorite="exprimes")
        self.assertEqual(regles.resultat_vote(ca, 3, 2, 5, 10), ("adoptee", False))
        self.assertEqual(regles.resultat_vote(ca, 2, 2, 0, 4), ("rejetee", False))  # égalité, pas de voix prépondérante
        self.assertEqual(regles.resultat_vote(ca, 0, 0, 0, 4), ("non_votee", False))

    def test_voix_preponderante_du_president(self):
        ca = organe(majorite="exprimes", voix_preponderante=True)
        self.assertEqual(regles.resultat_vote(ca, 2, 2, 1, 5, "pour"), ("adoptee", True))
        self.assertEqual(regles.resultat_vote(ca, 2, 2, 1, 5, "contre"), ("rejetee", True))
        self.assertEqual(regles.resultat_vote(ca, 2, 2, 1, 5, "abstention"), ("rejetee", False))
        self.assertEqual(regles.resultat_vote(ca, 3, 2, 0, 5, "contre"), ("adoptee", False))  # pas d'égalité

    def test_majorite_des_voix_presentes_ou_representees(self):
        ag = organe(majorite="presents")
        self.assertEqual(regles.resultat_vote(ag, 8, 2, 10, 20), ("rejetee", False))  # 8 voix sur 20
        self.assertEqual(regles.resultat_vote(ag, 11, 2, 7, 20), ("adoptee", False))

    def test_alerte_d_echeance_a_6_3_et_1_mois(self):
        jour = date(2027, 1, 1)
        self.assertEqual(
            [regles.alerte_echeance(jour + timedelta(days=n), jour) for n in (-1, 30, 91, 183, 184)],
            ["Échu", "Moins d'un mois", "Moins de 3 mois", "Moins de 6 mois", ""])
        self.assertEqual(regles.alerte_echeance(None, jour), "")


class SeanceDuCaTests(TestCase):
    """Deuxième scénario de démonstration du cahier des charges (§16.4) : une réunion du CA de bout en bout."""

    def setUp(self):
        self.client = client()
        self.ca = Organe.objects.get(code="CA")  # préchargé par migration
        for nom in ("Président", "Bamba", "Coulibaly", "Diallo", "Ehui", "Fofana"):
            self.ca.mandats.create(personne=nom, fonction="Administrateur", est_president=nom == "Président",
                                   date_debut=date(2026, 1, 15))
        reunion = self.client.post(API + "reunions/", {"organe": self.ca.pk, "date": "2027-03-12", "lieu": "Siège"})
        self.url = f"{API}reunions/{reunion.data['id']}/"
        self.reunion_id = reunion.data["id"]

    def seance(self):
        return self.client.get(self.url).data

    def participation(self, nom):
        return next(p for p in self.seance()["participations"] if p["personne"] == nom)

    def pointer(self, nom, presence, par=None):
        corps = {"presence": presence}
        if par:
            corps["represente_par"] = self.participation(par)["id"]
        return self.client.patch(f"{API}participations/{self.participation(nom)['id']}/", corps).status_code

    def resolution(self, libelle):
        return self.client.post(API + "resolutions/", {"reunion": self.reunion_id, "type": "budget", "libelle": libelle})

    def voter(self, resolution_id, nom, choix):
        return self.client.post(f"{API}resolutions/{resolution_id}/votes/", {
            "participation": self.participation(nom)["id"], "choix": choix}).status_code

    def test_seance_complete(self):
        presences = self.seance()["presences"]
        self.assertEqual((presences["membres"], presences["voix_requises"], presences["quorum_atteint"]), (6, 4, False))

        # Trois présents sur six : la majorité des membres n'est pas atteinte, aucun vote n'est accepté
        for nom in ("Président", "Bamba", "Coulibaly"):
            self.assertEqual(self.pointer(nom, "present"), 200)
        budget = self.resolution("Adoption du budget 2027").data
        self.assertEqual(budget["numero"], "CA-2027-R01")
        self.assertEqual(self.voter(budget["id"], "Bamba", "pour"), 400)

        # Une procuration apporte la quatrième voix ; le plafond de 2 voix par personne bloque la suivante
        self.assertEqual(self.pointer("Diallo", "represente", par="Président"), 200)
        self.assertEqual(self.pointer("Ehui", "represente", par="Président"), 400)
        self.assertEqual(self.pointer("Ehui", "represente", par="Fofana"), 400)  # Fofana n'est pas présent
        self.assertEqual(self.pointer("Ehui", "present"), 200)
        presences = self.seance()["presences"]
        self.assertEqual((presences["presents"], presences["representes"], presences["voix"]), (4, 1, 5))
        self.assertTrue(presences["quorum_atteint"])
        self.assertEqual(self.participation("Président")["pouvoirs_portes"], 1)

        # Égalité 2 pour / 2 contre : la voix du président départage
        for nom, choix in (("Président", "pour"), ("Bamba", "pour"), ("Coulibaly", "contre"),
                           ("Ehui", "contre"), ("Diallo", "abstention")):
            self.assertEqual(self.voter(budget["id"], nom, choix), 200)
        resultat = self.seance()["resolutions"][0]
        self.assertEqual((resultat["pour"], resultat["contre"], resultat["abstention"]), (2, 2, 1))
        self.assertEqual((resultat["statut"], resultat["departage"]), ("adoptee", True))
        self.voter(budget["id"], "Président", "contre")
        self.voter(budget["id"], "Coulibaly", "pour")
        resultat = self.seance()["resolutions"][0]
        self.assertEqual((resultat["statut"], resultat["departage"]), ("rejetee", True))
        self.assertEqual(self.voter(budget["id"], "Fofana", "pour"), 400)  # ni présent ni représenté

        # La décision devient une action de suivi ; la résolution suivante prend le numéro suivant
        action = self.client.post(API + "actions/", {
            "resolution": budget["id"], "libelle": "Diffuser le budget", "responsable": "RAF",
            "echeance": "2020-01-31"}).data
        self.assertTrue(action["en_retard"])
        self.assertEqual(self.resolution("Calendrier 2027").data["numero"], "CA-2027-R02")
        tableau = self.client.get(API + "tableau-de-bord/").data
        self.assertEqual([(a["resolution"], a["libelle"]) for a in tableau["actions_en_retard"]],
                         [("CA-2027-R01", "Diffuser le budget")])
        self.client.patch(f"{API}actions/{action['id']}/", {"statut": "realisee"})
        self.assertEqual(self.client.get(API + "tableau-de-bord/").data["actions_en_retard"], [])

        # Une réunion clôturée ne change plus
        self.assertEqual(self.client.patch(self.url, {"statut": "tenue"}).status_code, 200)
        self.assertEqual(self.pointer("Fofana", "present"), 400)
        self.assertEqual(self.voter(budget["id"], "Bamba", "contre"), 400)
        self.assertEqual(self.resolution("Trop tard").status_code, 400)

    def test_pouvoir_sans_mandataire_present_ne_compte_pas(self):
        self.pointer("Président", "present")
        self.pointer("Diallo", "represente", par="Président")
        self.assertEqual(self.seance()["presences"]["voix"], 2)
        self.pointer("Président", "excuse")
        presences = self.seance()["presences"]
        self.assertEqual((presences["voix"], presences["excuses"]), (0, 1))
        self.assertFalse(self.participation("Diallo")["a_une_voix"])

    def test_la_numerotation_repart_chaque_annee_et_par_organe(self):
        self.resolution("Première de 2027")
        autre = self.client.post(API + "reunions/", {"organe": self.ca.pk, "date": "2028-01-20"}).data
        suivante = self.client.post(API + "resolutions/", {"reunion": autre["id"], "libelle": "Première de 2028"})
        self.assertEqual(suivante.data["numero"], "CA-2028-R01")


class MandatsTests(TestCase):

    def test_echeance_calculee_selon_l_organe(self):
        ca, ag = Organe.objects.get(code="CA"), Organe.objects.get(code="AG")
        self.assertEqual(ca.mandats.create(personne="A", date_debut=date(2027, 3, 1)).date_fin, date(2032, 3, 1))
        self.assertEqual(ca.mandats.create(personne="B", date_debut=date(2028, 2, 29)).date_fin, date(2033, 2, 28))
        self.assertEqual(
            ca.mandats.create(personne="C", date_debut=date(2027, 3, 1), date_fin=date(2029, 1, 1)).date_fin,
            date(2029, 1, 1))  # une échéance saisie est respectée
        self.assertIsNone(ag.mandats.create(personne="D", date_debut=date(2027, 3, 1)).date_fin)  # pas de durée

    def test_tableau_de_bord(self):
        ca = Organe.objects.get(code="CA")
        ca.mandats.create(personne="Bientôt échu", date_debut=date(2027, 3, 1))                # fin le 01/03/2032
        ca.mandats.create(personne="Coopté", date_debut=date(2031, 6, 1), statut="provisoire")
        ca.mandats.create(personne="Parti", date_debut=date(2020, 1, 1), statut=Mandat.Statut.TERMINE)
        tableau = regles.tableau_de_bord(date(2031, 12, 15))
        self.assertEqual([(m["personne"], m["alerte"]) for m in tableau["mandats_a_echeance"]],
                         [("Bientôt échu", "Moins de 3 mois")])
        self.assertEqual([m["personne"] for m in tableau["mandats_a_ratifier"]], ["Coopté"])
        ligne_ca = next(o for o in tableau["organes"] if o["code"] == "CA")
        self.assertEqual((ligne_ca["reunions_attendues"], ligne_ca["reunions_tenues"], ligne_ca["mandats"]), (4, 0, 2))

    def test_organes_statutaires_precharges(self):
        ag = Organe.objects.get(code="AG")
        self.assertEqual((ag.quorum_numerateur, ag.quorum_denominateur, ag.quorum_strict, ag.pouvoirs_max),
                         (2, 3, False, 2))
        self.assertEqual(set(Organe.objects.values_list("code", flat=True)), {"AG", "CA", "BE", "CC"})


class DroitsTests(TestCase):

    def test_reserve_a_la_direction(self):
        self.assertEqual(client("merl").get(API + "organes/").status_code, 403)
        self.assertEqual(client("direction").get(API + "organes/").status_code, 200)
