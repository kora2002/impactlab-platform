from datetime import date
from decimal import Decimal

from django.test import TestCase
from rest_framework.test import APIClient

from apps.benevoles.models import Affectation, Benevole, Pointage
from apps.beneficiaires.models import Beneficiaire
from apps.comptabilite.models import Compte, Ecriture, Exercice, Journal, LigneEcriture, Ventilation
from apps.dons.models import Don, Donateur
from apps.inscriptions.models import Inscription, Progression
from apps.programmes.models import Cohorte, Etape, Programme
from apps.projets.models import Projet
from apps.risques.calculs import ajouter_mois
from apps.users.models import Utilisateur

from . import calculs
from .models import Enquete, Resultat, Suivi, ValeurReference

API = "/api/mesure-impact/"
AUJ = date.today()
SORTIE = ajouter_mois(AUJ, -30)       # vagues 0, 12 et 24 échues, 36 à venir


class MesureImpactTests(TestCase):

    def setUp(self):
        self.comptes = {r: Utilisateur.objects.create(username=r, role=r) for r in ("direction", "merl", "responsable", "finances", "terrain")}
        self.client = APIClient()
        self.connecter("merl")
        self.programme = Programme.objects.create(nom="Going Beyond", type="incubation", date_debut=date(2023, 1, 1))
        self.projet = Projet.objects.create(programme=self.programme, intitule="Jeunes entrepreneurs", date_debut=date(2023, 1, 1),
                                            date_fin=ajouter_mois(SORTIE, 2), budget=5_000_000)
        self.cohorte = Cohorte.objects.create(programme=self.programme, nom="Cohorte 1", date_debut=date(2023, 1, 1), date_fin=SORTIE)
        etape = Etape.objects.create(programme=self.programme, nom="Formation", ordre=1)
        self.awa, self.yao, self.ali, self.kone = (
            Beneficiaire.objects.create(nom=n, prenom=p, genre=g, telephone="0700000000")
            for n, p, g in (("Kouassi", "Awa", "femme"), ("Yao", "Koffi", "homme"), ("Traoré", "Ali", "homme"), ("Koné", "Mariam", "femme")))
        for b, statut in ((self.awa, "validee"), (self.yao, "validee"), (self.ali, "rejetee"), (self.kone, "en_attente")):
            inscription = Inscription.objects.create(beneficiaire=b, cohorte=self.cohorte, statut=statut)
            if b == self.awa:
                Progression.objects.create(inscription=inscription, etape=etape, date_sortie=ajouter_mois(SORTIE, -1), statut="termine")

    def connecter(self, role):
        self.client.force_authenticate(self.comptes[role])

    def programmer(self, cohorte=None, projet=None):
        return self.client.post(f"{API}projets/{(projet or self.projet).id}/programmer/", {"cohorte": (cohorte or self.cohorte).id}, format="json")

    def enquete(self, beneficiaire, vague):
        return Enquete.objects.get(suivi__beneficiaire=beneficiaire, suivi__projet=self.projet, vague=vague)

    def repondre(self, beneficiaire, vague, **grille):
        e = self.enquete(beneficiaire, vague)
        statut = grille.pop("statut", "repondue")
        Enquete.objects.filter(pk=e.pk).update(statut=statut, date_reponse=AUJ, **grille)

    def remplir(self):
        """Awa : sans emploi → salariée → entrepreneuse ; Koffi : sans emploi puis injoignable ; Ali (comparaison) : trouve un emploi."""
        self.programmer()
        self.repondre(self.awa, 0, emploi="sans_emploi", revenu_mensuel=0)
        self.repondre(self.awa, 12, emploi="salarie", revenu_mensuel=100_000)
        self.repondre(self.awa, 24, emploi="auto_emploi", revenu_mensuel=150_000, entreprise_active=True, emplois_crees=2,
                      financements_leves=500_000)
        self.repondre(self.yao, 0, emploi="sans_emploi", revenu_mensuel=20_000)
        self.repondre(self.yao, 12, emploi="sans_emploi", revenu_mensuel=20_000)
        self.repondre(self.yao, 24, statut="injoignable")
        self.repondre(self.ali, 0, emploi="sans_emploi", revenu_mensuel=10_000)
        self.repondre(self.ali, 12, emploi="salarie", revenu_mensuel=60_000)

    def test_programmation(self):
        r = self.programmer()
        self.assertEqual(r.data, {"suivis": 2, "comparaison": 1, "deja_suivis": 0, "sans_date": 0})
        self.assertEqual(Suivi.objects.get(beneficiaire=self.ali).groupe, "comparaison")
        awa = Suivi.objects.get(beneficiaire=self.awa)
        self.assertEqual(awa.date_sortie, ajouter_mois(SORTIE, -1))                                  # dernière sortie d'étape
        self.assertEqual(Suivi.objects.get(beneficiaire=self.yao).date_sortie, SORTIE)               # fin de la cohorte
        self.assertEqual([e.date_prevue for e in awa.enquetes.all()], [ajouter_mois(awa.date_sortie, m) for m in (0, 12, 24, 36)])
        self.assertEqual(self.programmer().data["deja_suivis"], 3)
        # Sans fin de cohorte ni de projet : pas de date de sortie
        projet = Projet.objects.create(programme=self.programme, intitule="Sans fin", date_debut=date(2024, 1, 1))
        cohorte = Cohorte.objects.create(programme=self.programme, nom="Ouverte", date_debut=date(2024, 1, 1))
        Inscription.objects.create(beneficiaire=self.kone, cohorte=cohorte, statut="validee")
        self.assertEqual(self.programmer(cohorte, projet).data["sans_date"], 1)
        autre = Cohorte.objects.create(programme=Programme.objects.create(nom="Autre", type="education", date_debut=AUJ),
                                       nom="Autre", date_debut=AUJ)
        self.assertEqual(self.programmer(autre).status_code, 400)

    def test_saisie_etats_relances_et_recalage(self):
        self.programmer()
        e12 = self.enquete(self.yao, 12)
        self.assertEqual(self.client.patch(f"{API}enquetes/{e12.id}/", {"statut": "repondue"}, format="json").status_code, 400)
        r = self.client.patch(f"{API}enquetes/{e12.id}/", {"statut": "repondue", "emploi": "salarie", "revenu_mensuel": 90_000}, format="json")
        self.assertEqual((r.status_code, r.data["date_reponse"], r.data["auteur"], r.data["etat"]),
                         (200, AUJ.isoformat(), self.comptes["merl"].id, "repondue"))
        r = self.client.patch(f"{API}enquetes/{e12.id}/", {"statut": "injoignable"}, format="json")
        self.assertEqual((r.data["emploi"], r.data["revenu_mensuel"]), ("", None))
        e24, e36 = self.enquete(self.yao, 24), self.enquete(self.yao, 36)
        self.assertEqual((calculs.etat(e24, AUJ), calculs.etat(e36, AUJ)), ("a_relancer", "a_venir"))
        r = self.client.post(f"{API}enquetes/{e24.id}/relancer/")
        self.assertEqual((r.data["relances"], r.data["derniere_relance"]), (1, AUJ.isoformat()))
        self.assertEqual(self.client.post(f"{API}enquetes/{e12.id}/relancer/").status_code, 400)
        a_relancer = self.client.get(f"{API}enquetes/", {"etat": "a_relancer", "projet": self.projet.id}).data
        self.assertEqual(len(a_relancer), 8)   # 3 bénéficiaires × 3 vagues échues, moins Koffi à 12 mois (injoignable)
        # Nouvelle date de sortie : l'enquête injoignable reste où elle était
        suivi = e12.suivi
        nouvelle = ajouter_mois(SORTIE, -6)
        self.client.patch(f"{API}suivis/{suivi.id}/", {"date_sortie": nouvelle.isoformat()}, format="json")
        self.assertEqual(self.enquete(self.yao, 24).date_prevue, ajouter_mois(nouvelle, 24))
        self.assertEqual(self.enquete(self.yao, 12).date_prevue, ajouter_mois(SORTIE, 12))

    def test_taux_courbes_et_difference_de_differences(self):
        self.remplir()
        data = self.client.get(f"{API}projets/{self.projet.id}/").data
        self.assertEqual(data["effectifs"], {"suivi": 2, "comparaison": 1})
        self.assertEqual([(t["echues"], t["repondues"], t["taux_reponse"], t["attrition"]) for t in data["taux"]],
                         [(3, 3, 100, 0), (3, 3, 100, 0), (3, 1, 33, 67), (0, 0, None, None)])
        ensemble = {p["vague"]: p for p in data["courbes"]["ensemble"]}
        self.assertEqual((ensemble[0]["effectif"], ensemble[0]["taux_emploi"], ensemble[0]["revenu_moyen"]), (2, 0, 10_000))
        self.assertEqual((ensemble[12]["taux_emploi"], ensemble[12]["revenu_moyen"]), (50, 60_000))
        self.assertEqual((ensemble[24]["effectif"], ensemble[24]["taux_entreprises_actives"], ensemble[24]["emplois_crees"]), (1, 100, 2))
        self.assertIsNone(ensemble[36]["taux_emploi"])
        par_sexe = self.client.get(f"{API}projets/{self.projet.id}/", {"critere": "sexe"}).data["courbes"]
        self.assertEqual((par_sexe["femme"][1]["taux_emploi"], par_sexe["homme"][1]["taux_emploi"]), (100, 0))
        self.assertEqual(set(self.client.get(f"{API}projets/{self.projet.id}/", {"critere": "handicap"}).data["courbes"]), {"inconnu"})
        did = {d["vague"]: d for d in data["difference_de_differences"]}
        self.assertEqual((did[12]["revenu"], did[12]["emploi"]), (0, -50))   # suivi +50 000 et +50 pts ; comparaison +50 000 et +100 pts
        self.assertEqual((did[24]["paires_suivi"], did[24]["paires_comparaison"], did[24]["revenu"]), (1, 0, None))
        self.assertEqual(data["quantites"], {"beneficiaires": 2, "emploi": 1, "entreprises": 1, "entreprises_3_ans": 0,
                                             "emplois": 2, "financements_leves": 500_000})

    def couts(self):
        exercice = Exercice.objects.get_or_create(code=str(AUJ.year), defaults={"debut": date(AUJ.year, 1, 1), "fin": date(AUJ.year, 12, 31)})[0]
        journal = Journal.objects.get_or_create(code="OD", defaults={"libelle": "Opérations diverses"})[0]
        charge = Compte.objects.get_or_create(numero="605999", defaults={"intitule": "Fournitures", "classe": 6, "imputable": True})[0]
        for statut, debit, credit in (("validee", 1_000_000, 0), ("validee", 0, 100_000), ("brouillard", 500_000, 0)):
            ecriture = Ecriture.objects.create(journal=journal, exercice=exercice, date=AUJ, piece="P", libelle="Achat",
                                               statut=statut, auteur=self.comptes["finances"])
            ligne = LigneEcriture.objects.create(ecriture=ecriture, compte=charge, debit=debit, credit=credit)
            Ventilation.objects.create(ligne_ecriture=ligne, projet=self.projet, montant=debit or credit)
        donateur = Donateur.objects.create(nom="Entreprise Test")
        for statut in ("valide", "a_verifier"):
            Don.objects.create(donateur=donateur, date=AUJ, forme="nature", type_nature="bien", montant=200_000, projet=self.projet,
                               statut=statut, auteur=self.comptes["finances"])
        benevole = Benevole.objects.create(nom="Bénévole")
        affectation = Affectation.objects.create(benevole=benevole, projet=self.projet, debut=AUJ)
        Pointage.objects.create(benevole=benevole, affectation=affectation, date=AUJ, heures=Decimal("3.5"), taux=2_000)

    def test_cout_complet_carte_et_sroi(self):
        self.remplir()
        self.couts()
        self.connecter("direction")
        valeur = ValeurReference.objects.create(libelle="Emploi créé", unite="par emploi et par an", valeur=1_000_000,
                                                source="Étude salariale 2025", date_source=date(2025, 6, 1))
        proposition = {"projet": self.projet.id, "libelle": "Emplois créés", "source": "emplois", "valeur": valeur.id}
        self.assertEqual(self.client.post(f"{API}resultats/", proposition, format="json").status_code, 400)  # pas encore validée
        self.client.post(f"{API}valeurs/{valeur.id}/valider/")
        self.assertEqual(self.client.post(f"{API}resultats/", {**proposition, "source": "saisie"}, format="json").status_code, 400)
        self.assertEqual(self.client.post(f"{API}resultats/", proposition, format="json").status_code, 201)
        self.client.put(f"{API}parametres/{self.projet.id}/", {"aubaine": "20", "attribution": "25", "degressivite": "10",
                                                               "actualisation": "5", "duree": 2, "hypotheses": "Test"}, format="json")
        data = self.client.get(f"{API}projets/{self.projet.id}/").data
        self.assertEqual(data["cout"], {"directs": 900_000, "structure": 90_000, "dons_nature": 200_000, "benevolat": 7_000,
                                        "nature": 207_000, "total": 1_197_000})
        self.assertEqual(data["ratios"]["par_beneficiaire"], 598_500)
        self.assertEqual(data["ratios"]["par_emploi_cree"], 598_500)
        self.assertIsNone(data["ratios"]["par_entreprise_active_3_ans"])
        # net = 2 × 0,8 × 0,75 = 1,2 ; VA = 1,2 M / 1,05 + 1,2 M × 0,9 / 1,05² = 2 122 449
        self.assertEqual((data["carte"][0]["brute"], data["carte"][0]["nette"], data["carte"][0]["va"]), (2, 1.2, 2_122_449))
        bas, central, haut = data["scenarios"]
        self.assertEqual(central, {"scenario": "central", "va": 2_122_449, "roi": 0.77, "sroi": 1.77, "van": 925_449, "levier": 0.42})
        self.assertEqual((bas["va"], bas["sroi"], haut["va"]), (1_697_959, 1.42, 2_546_939))
        comparaison = self.client.get(f"{API}projets/").data
        self.assertEqual((comparaison["projets"][0]["sroi"], comparaison["projets"][0]["emplois_par_million"]), (1.77, 1.67))
        self.assertEqual((comparaison["programmes"][0]["nom"], comparaison["axes"][0]["nom"]), ("Going Beyond", "Sans axe"))
        rapport = self.client.get(f"{API}rapport/", {"annee": SORTIE.year}).data
        self.assertEqual(rapport["annee"], SORTIE.year)
        self.assertEqual(self.client.get(f"{API}rapport/", {"annee": "abc"}).status_code, 400)

    def test_valeurs_de_reference(self):
        r = self.client.post(f"{API}valeurs/", {"libelle": "Revenu additionnel", "unite": "par personne et par an",
                                                "valeur": 600_000, "source": "INS", "date_source": "2025-01-01"}, format="json")
        self.assertEqual((r.status_code, r.data["validee"]), (201, False))
        pk = r.data["id"]
        self.assertEqual(self.client.post(f"{API}valeurs/{pk}/valider/").status_code, 403)
        self.connecter("direction")
        self.assertTrue(self.client.post(f"{API}valeurs/{pk}/valider/").data["validee"])
        self.connecter("merl")
        self.assertTrue(self.client.patch(f"{API}valeurs/{pk}/", {"libelle": "Revenu gagné"}, format="json").data["validee"])
        self.assertFalse(self.client.patch(f"{API}valeurs/{pk}/", {"valeur": 700_000}, format="json").data["validee"])
        ValeurReference.objects.filter(pk=pk).update(validee=True)
        Resultat.objects.create(projet=self.projet, libelle="Revenu", quantite=3, valeur_id=pk)
        self.assertEqual(self.client.delete(f"{API}valeurs/{pk}/").status_code, 400)

    def test_droits(self):
        self.connecter("terrain")
        self.assertEqual(self.client.get(f"{API}projets/").status_code, 403)
        self.connecter("finances")
        self.assertEqual(self.client.get(f"{API}projets/{self.projet.id}/").status_code, 200)
        self.assertEqual(self.programmer().status_code, 403)
        self.assertEqual(self.client.put(f"{API}reglage/", {"taux_structure": "12"}, format="json").data["taux_structure"], "12.00")
        self.assertEqual(self.client.post(f"{API}valeurs/", {}, format="json").status_code, 400)
        self.connecter("responsable")
        self.assertEqual(self.client.put(f"{API}reglage/", {"taux_structure": "15"}, format="json").status_code, 403)
        self.assertEqual(self.client.post(f"{API}valeurs/", {}, format="json").status_code, 403)
        self.assertEqual(self.programmer().status_code, 200)
