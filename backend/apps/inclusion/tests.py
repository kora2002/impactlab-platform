from datetime import date
from types import SimpleNamespace as Objet

from django.test import SimpleTestCase, TestCase
from rest_framework.test import APIClient

from apps.beneficiaires.models import Beneficiaire
from apps.inscriptions.models import Inscription
from apps.programmes.models import Cohorte, Programme
from apps.users.models import Utilisateur

from . import calculs
from .models import CibleInclusion, CritereVulnerabilite, ProfilInclusion
from .views import inscriptions_completes

AUJOURD_HUI = date(2026, 12, 4)
SANS_DIFFICULTE = dict.fromkeys(calculs.DOMAINES, 1)


def personne(prenom, genre, naissance=None):
    return Beneficiaire.objects.create(nom="Test", prenom=prenom, genre=genre, date_naissance=naissance)


def profil(beneficiaire, consentement=True, criteres=(), **reponses):
    p = ProfilInclusion.objects.create(beneficiaire=beneficiaire, consentement=consentement,
                                       **{**SANS_DIFFICULTE, **reponses} if consentement else {})
    p.criteres.set(CritereVulnerabilite.objects.filter(code__in=criteres))
    return p


def demo():
    """Cohorte IGBS-1 (début 01/03/2026) : 3 validées, 1 en attente, 1 rejetée ; cohorte IGBS-2 : Awa, inscrite deux fois.

    Awa (F, 1996, handicap, vulnérable), Fatou (F, 1985, sans difficulté), Yao (M, 2000, sans consentement),
    Mariam (F, en attente, sans profil ni date de naissance), Ruth (F, rejetée).
    """
    igbs = Programme.objects.create(nom="IGBS", type="insertion", date_debut=date(2026, 1, 1))
    c1 = Cohorte.objects.create(programme=igbs, nom="IGBS-1", date_debut=date(2026, 3, 1))
    c2 = Cohorte.objects.create(programme=igbs, nom="IGBS-2", date_debut=date(2026, 9, 1))
    awa, fatou, yao = personne("Awa", "femme", date(1996, 5, 2)), personne("Fatou", "femme", date(1985, 1, 1)), personne("Yao", "homme", date(2000, 7, 7))
    mariam, ruth = personne("Mariam", "femme"), personne("Ruth", "femme", date(2001, 1, 1))
    profil(awa, mobilite=3, criteres=["rural", "neet"])
    profil(fatou)
    profil(yao, consentement=False)
    for b, statut in [(awa, "validee"), (fatou, "validee"), (yao, "validee"), (mariam, "en_attente"), (ruth, "rejetee")]:
        Inscription.objects.create(beneficiaire=b, cohorte=c1, statut=statut)
    Inscription.objects.create(beneficiaire=awa, cohorte=c2, statut="validee")
    return igbs, c1, c2


class ReglesTests(SimpleTestCase):

    def reponses(self, **valeurs):
        return Objet(consentement=True, **{**SANS_DIFFICULTE, **valeurs})

    def test_situation_de_handicap_selon_le_washington_group(self):
        self.assertFalse(calculs.handicap(self.reponses(vue=2)))
        self.assertTrue(calculs.handicap(self.reponses(ouie=3)))
        self.assertTrue(calculs.handicap(self.reponses(vue=None, communication=4)))   # incomplet mais 4 : oui
        self.assertIsNone(calculs.handicap(self.reponses(vue=None)))                  # incomplet sans 3 ni 4
        self.assertIsNone(calculs.handicap(Objet(consentement=False, **SANS_DIFFICULTE)))
        self.assertIsNone(calculs.handicap(None))

    def test_ages_et_tranches(self):
        self.assertEqual(calculs.age(date(2008, 12, 5), AUJOURD_HUI), 17)
        self.assertEqual(calculs.age(date(2008, 12, 4), AUJOURD_HUI), 18)
        self.assertEqual([calculs.tranche_age(a) for a in (17, 18, 24, 25, 35, 36, None)],
                         ["moins_18", "18_24", "18_24", "25_35", "25_35", "plus_35", "inconnu"])


class CompositionTests(TestCase):

    def setUp(self):
        self.igbs, self.c1, self.c2 = demo()

    def test_criteres_crees_par_la_migration(self):
        self.assertEqual(CritereVulnerabilite.objects.count(), 6)

    def test_composition_des_validees_et_des_candidatures(self):
        inscriptions = [i for i in inscriptions_completes() if i.cohorte_id == self.c1.id]
        validees = calculs.composition([i for i in inscriptions if i.statut == "validee"], self.c1.date_debut)
        candidatures = calculs.composition([i for i in inscriptions if i.statut in calculs.CANDIDATURES], self.c1.date_debut)
        self.assertEqual((validees["total"], validees["femmes"], validees["handicap"], validees["vulnerables"]), (3, 2, 1, 1))
        # Yao n'a pas consenti : sa situation n'est pas renseignée ; Awa (29 ans) et Yao (25 ans) sont jeunes, pas Fatou (41 ans)
        self.assertEqual((validees["handicap_inconnu"], validees["jeunes"], validees["age_inconnu"]), (1, 2, 0))
        self.assertEqual((candidatures["total"], candidatures["femmes"], candidatures["handicap_inconnu"], candidatures["age_inconnu"]),
                         (4, 3, 2, 1))  # Mariam en attente : sans profil ni date de naissance ; Ruth rejetée : exclue

    def test_alertes_sur_les_cibles(self):
        CibleInclusion.objects.create(cohorte=self.c1, part_femmes=60, part_handicap=20, part_jeunes=70)
        etat = calculs.etat_cohorte(self.c1, [i for i in inscriptions_completes() if i.cohorte_id == self.c1.id])
        alertes = {a["indicateur"]: a for a in etat["alertes"]}
        # femmes : 2/3 validées (67 %) et 3/4 candidates (75 %) ; handicap : 1/3 et 1/4 ; jeunes : 2/3 et 2/4
        self.assertEqual(set(alertes), {"jeunes"})
        self.assertEqual((alertes["jeunes"]["part_validees"], alertes["jeunes"]["part_candidatures"]), (2 / 3, 0.5))

    def test_tableau_de_bord_compte_chaque_personne_une_fois(self):
        tableau = calculs.tableau_de_bord(inscriptions_completes(), AUJOURD_HUI)
        self.assertEqual(tableau["total"], 4)   # Awa inscrite deux fois, Ruth rejetée
        self.assertEqual(tableau["sexe"], {"femme": 3, "homme": 1})
        self.assertEqual(tableau["handicap"], {"oui": 1, "non": 1, "non_renseigne": 2})
        self.assertEqual(tableau["vulnerabilite"], {"oui": 1, "non": 1, "non_renseigne": 2})
        self.assertEqual(tableau["ages"], {"moins_18": 0, "18_24": 0, "25_35": 2, "plus_35": 1, "inconnu": 1})
        self.assertEqual({c["code"]: c["nombre"] for c in tableau["criteres"] if c["nombre"]}, {"rural": 1, "neet": 1})


class ApiTests(TestCase):

    def setUp(self):
        self.igbs, self.c1, _ = demo()
        self.client = APIClient()
        self.connecter("merl")

    def connecter(self, role):
        compte, _ = Utilisateur.objects.get_or_create(username=role, defaults={"role": role})
        self.client.force_authenticate(compte)

    def test_droits_par_role(self):
        self.connecter("responsable")
        self.assertEqual(self.client.get("/api/inclusion/profils/").status_code, 403)
        self.assertEqual(self.client.get("/api/inclusion/cohortes/").status_code, 200)
        self.assertEqual(self.client.put(f"/api/inclusion/cibles/{self.c1.pk}/", {"part_femmes": 50}).status_code, 200)
        self.assertEqual(self.client.post("/api/inclusion/criteres/", {"code": "x", "libelle": "X"}).status_code, 403)
        self.connecter("finances")
        self.assertEqual(self.client.get("/api/inclusion/cohortes/").status_code, 403)
        self.connecter("merl")
        self.assertEqual(self.client.get("/api/inclusion/profils/").status_code, 200)
        self.connecter("direction")
        self.assertEqual(self.client.post("/api/inclusion/criteres/", {"code": "x", "libelle": "X"}).status_code, 201)

    def test_consentement_obligatoire_puis_effacement_au_retrait(self):
        mariam = Beneficiaire.objects.get(prenom="Mariam")
        url = f"/api/inclusion/profils/{mariam.pk}/"
        vierge = self.client.get(url)  # Mariam n'a pas encore de profil
        self.assertEqual((vierge.status_code, vierge.data["consentement"], vierge.data["criteres"]), (200, False, []))
        neet = CritereVulnerabilite.objects.get(code="neet").pk
        self.assertEqual(self.client.put(url, {"consentement": False, "vue": 2}, format="json").status_code, 400)
        enregistre = self.client.put(url, {"consentement": True, "date_consentement": "2026-12-01", "vue": 2,
                                           "mobilite": 4, "criteres": [neet]}, format="json")
        self.assertEqual((enregistre.status_code, enregistre.data["handicap"], enregistre.data["vulnerable"]), (200, True, True))
        self.assertEqual(self.client.get(url).data["beneficiaire"]["prenom"], "Mariam")  # profil existant : la personne reste lisible
        retire = self.client.put(url, {"consentement": False}, format="json").data
        self.assertEqual((retire["vue"], retire["mobilite"], retire["criteres"], retire["handicap"]), (None, None, [], None))

    def test_cible_hors_bornes_et_cohortes(self):
        self.assertEqual(self.client.put(f"/api/inclusion/cibles/{self.c1.pk}/", {"part_femmes": 120}).status_code, 400)
        self.client.put(f"/api/inclusion/cibles/{self.c1.pk}/", {"part_femmes": 80})
        ligne = next(c for c in self.client.get("/api/inclusion/cohortes/").data if c["id"] == self.c1.pk)
        self.assertEqual((ligne["cible"]["part_femmes"], [a["indicateur"] for a in ligne["alertes"]]), (80, ["femmes"]))
        self.assertEqual(ligne["validees"]["total"], 3)

    def test_liste_des_profils_et_tableau_filtre(self):
        profils = {p["prenom"]: p for p in self.client.get("/api/inclusion/profils/").data}
        self.assertEqual((profils["Awa"]["handicap"], profils["Mariam"]["consentement"]), (True, None))
        filtre = self.client.get("/api/inclusion/tableau-de-bord/", {"cohorte": self.c1.pk}).data
        self.assertEqual(filtre["total"], 4)
