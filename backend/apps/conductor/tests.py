from datetime import date

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import SimpleTestCase, TestCase
from rest_framework.test import APIClient

from apps.users.models import Utilisateur

from . import indicateurs as I
from . import lecture as L
from .models import Doublon, JeuneLeader, JeunePair

REF = date(2026, 11, 11)  # date du relevé de référence du cahier des charges


# ─── Jeux de données à la main (mêmes clés que donnees.charger) ───────────────

def jp(**champs):
    return {**dict(
        id=1, id_jp="A|2000-01-01", nom="A", genre="F", date_naissance=date(2000, 1, 1), telephone="",
        email="", consentement=True, pdh=False, deplace=False, refugie=False, rural=False, nb_enfants=0,
        jeune_leader="Awa Koné", classe="Class 1", cohorte=3, pct_presence=0.9,
        statut_conductor="Terminé", motif_abandon="", date_enregistrement=date(2026, 10, 6),
    ), **champs}


def jl(**champs):
    return {**dict(
        id=1, nom="Awa Koné", email="awa@example.org", genre="F", pdh=False, statut="Déployé", cohorte="",
        nb_jp=None, modules_faits=9, modules_total=14, date_enregistrement=None, code_conduite=True,
        protection_enfant=True, contrat_jl=True, organisation_hote="ONG A", nb_en_cours=None,
        nb_non_commences=None, activite="Actif", double_auth=None, derniere_connexion=None,
        derniere_utilisation=date(2026, 11, 10), pages_vues=None,
    ), **champs}


def doublon(**champs):
    return {**dict(
        groupe="G1", probabilite=0.99, nom="A", date_naissance=None, email="a@example.org", telephone="",
        jeune_leader="Awa Koné", organisation="ONG A", cohorte="3", pct_presence=0.9,
        type_correspondance="Name + DOB", autre_partenaire=False, traite=False,
    ), **champs}


def donnees(**champs):
    cohorte_3 = dict(
        round="Round 3", cohorte=3, date_debut=date(2026, 10, 5), date_fin=date(2026, 11, 17), cible_jp=750,
        cible_femmes=0.7, cible_pdh=None, seuil_presence=0.7, seuil_inactivite_jours=30,
        cible_achevement_jp=None, cible_deploiement_jl=None)
    return {**dict(round="Round 3", date_ref=REF, cibles=[cohorte_3], jps=[], nb_tests=0, jls=[],
                   anomalies=[], doublons=[], presence_jl=[], seances={}), **champs}


def round_exemple(**champs):
    """5 JP enregistrés dont 4 inscrits (1 terminé, 1 en cours, 1 non démarré, 1 abandon), 3 JL dont 2 déployés."""
    return donnees(
        jps=[
            jp(id=1, id_jp="A", email="a@example.org"),
            jp(id=2, id_jp="B", nom="B", genre="M", pct_presence=0.5, statut_conductor="En cours"),
            jp(id=3, id_jp="C", nom="C", pct_presence=None, statut_conductor="Inscrit"),
            jp(id=4, id_jp="D", nom="D", pct_presence=0.2, motif_abandon="Economic Priorities or Employment"),
            jp(id=5, id_jp="E", nom="E", classe="", pct_presence=None, jeune_leader="Inconnu"),
            jp(id=6, id_jp="A", cohorte=2),  # même JP dans une autre cohorte
        ],
        jls=[
            jl(),
            jl(id=2, nom="Ruth Kognannou", email="ruth@example.org", modules_faits=2,
               activite="Gone quiet", derniere_utilisation=date(2026, 10, 5), organisation_hote="ONG B"),
            jl(id=3, nom="Koffi", email="koffi@example.org", genre="M", statut="Enregistré",
               modules_faits=None, modules_total=None, activite="", derniere_utilisation=None),
        ],
        **champs)


def kpi(resultat, code):
    return next(k for k in resultat["kpi"] if k["code"] == code)


# ─── Lecture des valeurs brutes de Conductor ──────────────────────────────────

class LectureTests(SimpleTestCase):

    def test_taux(self):
        self.assertAlmostEqual(L.taux("92.86 %"), 0.9286)
        self.assertAlmostEqual(L.taux("0,9286"), 0.9286)
        self.assertAlmostEqual(L.taux("99%"), 0.99)
        self.assertEqual(L.taux(0.5), 0.5)
        self.assertIsNone(L.taux("—"))

    def test_dates(self):
        self.assertEqual(L.date_("Nov 11, 2026"), date(2026, 11, 11))
        self.assertEqual(L.date_("Jun 12, 2026 (151 days ago)"), date(2026, 6, 12))
        self.assertEqual(L.date_("02/05/1994"), date(1994, 5, 2))
        self.assertEqual(L.date_("11/11/2026 12:13"), date(2026, 11, 11))
        self.assertEqual(L.date_("2026-11-05"), date(2026, 11, 5))
        self.assertIsNone(L.date_("31/02/2026"))
        self.assertIsNone(L.date_(""))

    def test_valeurs_composees(self):
        self.assertEqual(L.fraction("9 / 14"), (9, 14))
        self.assertEqual(L.cohorte("Cohorte : 2"), 2)
        self.assertIsNone(L.cohorte("N/A"))
        self.assertEqual(L.texte(2250707000000.0), "2250707000000")
        self.assertIs(L.oui_non("Oui"), True)
        self.assertIs(L.oui_non("Non"), False)
        self.assertIsNone(L.oui_non(""))

    def test_traductions(self):
        self.assertEqual(L.statut_jl("Deployed"), "Déployé")
        self.assertEqual(L.statut_jl("Dropout"), "Abandonné")
        self.assertEqual(L.statut_jp("En cours (<70 %)"), "En cours")
        self.assertEqual(L.genre("Female"), "F")
        self.assertEqual(L.type_anomalie("No attendance logged"), "Présence non saisie")
        self.assertEqual(L.type_anomalie("More than 3 modules"), "Plus de 3 modules")

    def test_cle_ignore_accents_casse_et_apostrophes(self):
        self.assertEqual(L.cle("Jeanne D’arc Adou"), L.cle("JEANNE D'ARC ADOU"))
        self.assertEqual(L.cle("Date_naissance"), L.cle("date de naissance".replace(" de ", " ")))

    def test_lire_csv_point_virgule_avec_bom(self):
        contenu = "﻿Nom;Date_naissance;Pct_presence\nAwa Koné;02/05/1994;92.86 %\n\n".encode("utf-8")
        lignes = L.lire_fichier(SimpleUploadedFile("JP.csv", contenu))
        self.assertEqual(lignes, [{"nom": "Awa Koné", "datenaissance": "02/05/1994", "pctpresence": "92.86 %"}])


# ─── Règles de calcul ─────────────────────────────────────────────────────────

class ReglesTests(SimpleTestCase):

    def test_age_et_tranche(self):
        self.assertEqual(I.age(date(1994, 5, 2), REF), 32)
        self.assertEqual(I.age(date(1994, 11, 12), REF), 31)  # anniversaire le lendemain du relevé
        self.assertEqual([I.tranche_age(a) for a in (17, 18, 24, 25, 29, 30, 35, 36, None)],
                         ["Hors tranche", "18-24", "18-24", "25-29", "25-29", "30-35", "30-35", "Hors tranche", ""])

    def test_statut_calcule(self):
        self.assertEqual(I.statut_calc(jp(pct_presence=0.7)), "Terminé")
        self.assertEqual(I.statut_calc(jp(pct_presence=0.69)), "En cours")
        self.assertEqual(I.statut_calc(jp(pct_presence=None)), "Non démarré")
        self.assertEqual(I.statut_calc(jp(pct_presence=0.9, motif_abandon="Santé")), "Abandon")
        self.assertEqual(I.statut_calc(jp(pct_presence=0.9, statut_conductor="Abandonné")), "Abandon")

    def test_prorata(self):
        cohorte_3 = (date(2026, 10, 5), date(2026, 11, 17))
        self.assertEqual(I.prorata(750, *cohorte_3, REF), 645)                # 37 jours sur 43
        self.assertEqual(I.prorata(750, *cohorte_3, date(2026, 10, 1)), 0)    # pas commencée
        self.assertEqual(I.prorata(750, *cohorte_3, date(2026, 12, 1)), 750)  # terminée

    def test_couleurs(self):
        self.assertEqual([I.couleur(v, 100) for v in (100, 85, 84)], ["vert", "orange", "rouge"])
        self.assertEqual(I.couleur(50, None), "")  # cible « à fixer » : pas de couleur
        self.assertEqual([I.couleur_zero(n) for n in (0, 5, 6)], ["vert", "orange", "rouge"])


class SyntheseTests(SimpleTestCase):

    def setUp(self):
        self.resultat = I.synthese(round_exemple())

    def test_enregistres_inscrits_et_statuts(self):
        jps = self.resultat["jp"]
        self.assertEqual(jps["enregistres"]["total"], 5)  # le JP présent dans deux cohortes compte une fois
        self.assertEqual(jps["inscrits"]["total"], 4)
        self.assertEqual((jps["termines"]["total"], jps["en_cours"], jps["non_demarres"], jps["abandons"]),
                         (1, 1, 1, 1))

    def test_indicateurs_jp(self):
        self.assertAlmostEqual(kpi(self.resultat, "JP1")["valeur"], 5 / 750)
        self.assertEqual(kpi(self.resultat, "JP1")["couleur"], "rouge")
        self.assertAlmostEqual(kpi(self.resultat, "JP3")["valeur"], 0.25)
        self.assertEqual(kpi(self.resultat, "JP3")["couleur"], "")  # cible à fixer
        self.assertAlmostEqual(kpi(self.resultat, "JP6")["valeur"], 0.25)
        self.assertAlmostEqual(kpi(self.resultat, "JP7")["valeur"], 0.8)
        self.assertEqual(kpi(self.resultat, "JP7")["couleur"], "vert")

    def test_indicateurs_jl(self):
        self.assertAlmostEqual(kpi(self.resultat, "JL1")["valeur"], 2 / 3)
        self.assertAlmostEqual(kpi(self.resultat, "JL2")["valeur"], 1.0)
        self.assertAlmostEqual(kpi(self.resultat, "JL3")["valeur"], (9 / 14 + 2 / 14) / 2)
        self.assertAlmostEqual(kpi(self.resultat, "JL4")["valeur"], 0.5)  # Ruth est inactive
        self.assertEqual(kpi(self.resultat, "ORG1")["valeur"], "2 JL / 2 OH")

    def test_cohorte(self):
        cohorte_3 = next(c for c in self.resultat["cohortes"] if c["cohorte"] == 3)
        self.assertEqual((cohorte_3["traites"], cohorte_3["attendu"], cohorte_3["ecart"]), (5, 645, -640))

    def test_releve_ne_contient_que_des_nombres(self):
        self.assertTrue(all(isinstance(v, (int, float)) for v in self.resultat["releve"].values()))
        self.assertEqual(self.resultat["releve"]["JP_ENREGISTRES"], 5)


class FichesEtAlertesTests(SimpleTestCase):

    def types(self, d):
        return {(a["type"], a["niveau"], a["libelle"]) for a in I.alertes(d)}

    def test_formation_9_sur_14(self):
        fiche = I.fiche_jl(round_exemple(), 1, [(date(2026, 11, 2), True), (date(2026, 11, 3), False)])
        self.assertAlmostEqual(fiche["formation"]["formation"], 0.643, places=3)
        self.assertEqual(fiche["resultats"]["inscrits"], 5)
        self.assertEqual(fiche["presence_semaine"], [{"semaine": "2026-S45", "taux": 0.5}])
        self.assertEqual(fiche["jps"][0]["nom"], "C")  # triés par présence croissante

    def test_jl_inactif_a_37_jours(self):
        d = round_exemple()
        self.assertIn(("JL inactif", "orange", "Ruth Kognannou"), self.types(d))
        ruth = next(a for a in I.alertes(d) if a["type"] == "JL inactif")
        self.assertEqual(ruth["detail"], "37 jours sans utilisation")
        self.assertNotIn(("JL inactif", "orange", "Awa Koné"), self.types(d))

    def test_alertes_jp_et_cohorte(self):
        types = self.types(round_exemple())
        self.assertIn(("JP jamais venu", "rouge", "C"), types)
        self.assertIn(("JP à risque", "orange", "B"), types)
        self.assertIn(("Cohorte en retard", "rouge", "Cohorte 3"), types)
        self.assertIn(("Formation JL en retard", "orange", "Ruth Kognannou"), types)

    def test_jp_a_risque_seulement_apres_4_seances(self):
        self.assertNotIn(("JP à risque", "orange", "B"), self.types(round_exemple(seances={"B": 3})))
        self.assertIn(("JP à risque", "orange", "B"), self.types(round_exemple(seances={"B": 4})))

    def test_doublon_a_99_pourcent_en_rouge_avec_l_autre_fiche(self):
        d = round_exemple(doublons=[
            doublon(), doublon(nom="A bis", email="abis@example.org", jeune_leader="Ruth Kognannou")])
        self.assertIn(("Doublon potentiel", "rouge", "A"), self.types(d))
        fiche = I.fiche_jp(d, 1)
        self.assertEqual(fiche["alertes"], [{"niveau": "rouge", "libelle": "Doublon potentiel à 99 %"}])
        self.assertEqual([(f["nom"], f["jeune_leader"]) for f in fiche["doublons"]],
                         [("A bis", "Ruth Kognannou")])
        self.assertEqual(I.synthese(d)["doublons"], {"groupes": 1, "fiches": 2})

    def test_doublon_traite_ne_compte_plus(self):
        d = round_exemple(doublons=[doublon(traite=True)])
        self.assertEqual(kpi(I.synthese(d), "DQ1")["valeur"], 0)
        self.assertFalse(any(a["type"] == "Doublon potentiel" for a in I.alertes(d)))

    def test_controles(self):
        d = round_exemple(presence_jl=[
            dict(nom_jl="Awa Koné", cohorte="3", indicateur="Inscrits", sexe="T", valeur=5),
            dict(nom_jl="Awa Koné", cohorte="3", indicateur="Inscrits", sexe="F", valeur=4)])
        resultat = I.controles(d)
        self.assertEqual(resultat["ecarts_conductor"],
                         [{"indicateur": "inscrits", "calcule": 4, "conductor": 5, "ecart": -1}])
        self.assertEqual(resultat["qualite"]["sans_jl"]["nb"], 1)


# ─── Import et API (avec base de données) ─────────────────────────────────────

def csv(nom, texte):
    return SimpleUploadedFile(nom, texte.encode("utf-8"))


JL_CSV = ("Nom;Email;Genre;Statut;Modules_completes\n"
          "Awa Koné;Awa@example.org;F;Deployed;9 / 14\n"
          "Koffi;koffi@example.org;M;Registered;0 / 14\n")
JP_CSV = ("Nom;Genre;Date_naissance;Email;Jeune_Leader;Classe;Cohorte;Pct_presence;Statut_Conductor\n"
          "A;F;02/05/1994;a@example.org;AWA KONE;Class 1;Cohorte : 3;92.86 %;Terminé\n"
          "B;M;01/01/2000;b@exemple.test;Awa Koné;Class 1;3;50 %;En cours\n"  # domaine .test : fiche réelle
          "YP test case;F;01/01/2000;;Awa Koné;Class 1;3;—;Inscrit\n")


class ImportApiTests(TestCase):

    def setUp(self):
        self.merl = Utilisateur.objects.create_user("merl", password="x", role="merl")
        self.client = APIClient()
        self.client.force_authenticate(self.merl)

    def importer(self, nom, texte, date_ref="2026-11-11"):
        return self.client.post("/api/conductor/import/", {
            "fichier": csv(nom, texte), "round": "Round 3", "date_ref": date_ref}, format="multipart")

    def test_date_de_reference_est_celle_du_dernier_import(self):
        self.importer("JP.csv", JP_CSV)
        self.importer("JP.csv", JP_CSV, date_ref="2026-11-04")  # on rattrape un relevé plus ancien
        self.assertEqual(self.client.get("/api/conductor/synthese/").data["date_ref"], date(2026, 11, 4))
        historique = self.client.get("/api/conductor/historique/").data
        self.assertEqual([ligne["date"] for ligne in historique], [date(2026, 11, 4), date(2026, 11, 11)])

    def test_import_puis_synthese(self):
        self.assertEqual(self.importer("JL.csv", JL_CSV).data["lignes"], 2)
        reponse = self.importer("JP.csv", JP_CSV)
        self.assertEqual((reponse.status_code, reponse.data["lignes"]), (200, 3))

        awa = JeuneLeader.objects.get(email="awa@example.org")
        self.assertEqual((awa.statut, awa.modules_faits, awa.modules_total), ("Déployé", 9, 14))
        a = JeunePair.objects.get(nom="A")
        self.assertEqual((a.id_jp, a.cohorte, a.date_naissance), ("A|1994-05-02", 3, date(1994, 5, 2)))
        self.assertAlmostEqual(a.pct_presence, 0.9286)
        self.assertTrue(JeunePair.objects.get(nom="YP test case").est_test)

        synthese = self.client.get("/api/conductor/synthese/").data
        self.assertEqual(synthese["round"], "Round 3")
        self.assertEqual(synthese["jp"]["enregistres"]["total"], 2)  # la fiche de test est exclue
        self.assertEqual(synthese["controles"]["tests_exclus"], 1)
        classement = self.client.get("/api/conductor/jl/").data
        self.assertEqual([(l["nom"], l["inscrits"], l["termines"]) for l in classement], [("Awa Koné", 2, 1)])
        historique = self.client.get("/api/conductor/historique/").data
        self.assertEqual((len(historique), historique[0]["JP_ENREGISTRES"]), (1, 2))

    def test_fichier_inutilisable_ne_supprime_rien(self):
        self.importer("JP.csv", JP_CSV)
        reponse = self.importer("JP.csv", "Colonne;Autre\n1;2\n")
        self.assertEqual(reponse.status_code, 400)
        self.assertEqual(JeunePair.objects.count(), 3)

    def test_baisse_de_plus_de_2_pourcent_signalee(self):
        self.importer("JP.csv", JP_CSV)
        reponse = self.importer("JP.csv", JP_CSV.rsplit("\n", 2)[0] + "\n")
        self.assertEqual(reponse.data["lignes"], 2)
        self.assertEqual(len(reponse.data["avertissements"]), 1)

    def test_doublon_traite_conserve_au_reimport(self):
        fichier = "Groupe;Probabilite;Nom;Email\nG1;99%;A;a@example.org\n"
        self.importer("Doublons.csv", fichier)
        self.client.post("/api/conductor/doublons/", {"round": "Round 3", "groupe": "G1", "traite": True})
        self.importer("Doublons.csv", fichier)
        self.assertTrue(Doublon.objects.get(groupe="G1").traite)

    def test_droits_par_role(self):
        self.importer("JL.csv", JL_CSV)
        self.importer("JP.csv", JP_CSV)
        awa = JeuneLeader.objects.get(email="awa@example.org")

        self.client.force_authenticate(Utilisateur.objects.create_user("resp", password="x", role="responsable"))
        self.assertEqual(self.importer("JP.csv", JP_CSV).status_code, 403)
        self.assertIsNone(self.client.get(f"/api/conductor/jl/{awa.pk}/").data["identite"]["email"])

        self.client.force_authenticate(Utilisateur.objects.create_user("terrain", password="x", role="terrain"))
        self.assertEqual(self.client.get("/api/conductor/synthese/").status_code, 403)
