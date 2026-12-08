import io
import zipfile
from datetime import date, datetime, timedelta, timezone as tz
from unittest.mock import patch

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import SimpleTestCase, TestCase, override_settings
from rest_framework.test import APIClient

from apps.comptabilite.models import Mission
from apps.decaissements.models import LigneBudgetaire
from apps.notifications.models import Notification
from apps.programmes.models import Programme
from apps.projets.models import Projet
from apps.users.models import Utilisateur

from . import regles
from .models import Archive, Bareme, Courrier, FraisMission, Ressource, Reservation, Rubrique, Version
from .serializers import ReservationSerializer

API = "/api/logistique/"
AUJOURDHUI = date.today()


def fichier(nom="note.txt", contenu=b"Compte rendu de la mission de suivi a Korhogo"):
    return SimpleUploadedFile(nom, contenu)


def docx(texte):
    """Un .docx minimal dont le mot est coupé entre deux segments, comme Word le fait souvent."""
    tampon = io.BytesIO()
    with zipfile.ZipFile(tampon, "w") as z:
        moitie = len(texte) // 2
        z.writestr("word/document.xml", f"<w:document><w:body><w:p><w:r><w:t>{texte[:moitie]}</w:t></w:r>"
                                        f"<w:r><w:t>{texte[moitie:]}</w:t></w:r></w:p></w:body></w:document>")
    return SimpleUploadedFile("convention.docx", tampon.getvalue())


class FraisTests(SimpleTestCase):

    def test_frais_au_bareme_depart_et_retour_inclus(self):
        detail = regles.frais(date(2026, 6, 2), date(2026, 6, 4), 15_000, 25_000, transport=20_000, autres_frais=5_000)
        self.assertEqual((detail["jours"], detail["nuits"], detail["indemnites"], detail["hebergement"]), (3, 2, 45_000, 50_000))
        self.assertEqual(detail["total"], 120_000)
        self.assertEqual(regles.frais(date(2026, 6, 2), date(2026, 6, 2), 15_000, 25_000)["total"], 15_000)  # aller-retour dans la journée


@override_settings(PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"])  # hachage rapide, tests seulement
class Base(TestCase):
    """Comptes : direction, finances (secrétariat), responsable, deux agents de terrain ; un client par compte."""

    def setUp(self):
        self.comptes = {n: Utilisateur.objects.create_user(n, password="x", role=r, first_name=n.capitalize()) for n, r in
                        (("direction", "direction"), ("finances", "finances"), ("responsable", "responsable"),
                         ("terrain", "terrain"), ("collegue", "terrain"))}
        self.clients = {}
        for nom, compte in self.comptes.items():
            self.clients[nom] = APIClient()
            self.clients[nom].force_authenticate(compte)

    def tearDown(self):
        for version in Version.objects.all():
            version.fichier.delete(save=False)
        for courrier in Courrier.objects.exclude(fichier=""):
            courrier.fichier.delete(save=False)
        for fm in FraisMission.objects.exclude(visa_fichier=""):
            fm.visa_fichier.delete(save=False)

    def post(self, qui, adresse, donnees, format="json"):
        return self.clients[qui].post(API + adresse, donnees, format=format)


class CourrierTests(Base):

    def courrier(self, sens="arrivee", **champs):
        donnees = {"sens": sens, "date": AUJOURDHUI.isoformat(), "correspondant": "Ministère de la Jeunesse",
                   "objet": "Invitation à l'atelier national", **champs}
        reponse = self.post("finances", "courriers/", donnees, format="multipart")
        self.assertEqual(reponse.status_code, 201, reponse.data)
        return reponse.data

    def test_numerotation_chronologique_par_annee_et_par_sens(self):
        annee = AUJOURDHUI.year
        self.assertEqual(self.courrier()["numero"], f"CA-{annee}-001")
        scanne = self.courrier(fichier=fichier("lettre.pdf", b"%PDF"))
        self.assertEqual((scanne["numero"], scanne["fichier_extension"]), (f"CA-{annee}-002", ".pdf"))  # nom du téléchargement
        self.assertEqual(self.courrier("depart")["numero"], f"CD-{annee}-001")
        refus = self.post("terrain", "courriers/", {"sens": "arrivee", "date": AUJOURDHUI.isoformat(), "correspondant": "X", "objet": "Y"})
        self.assertEqual(refus.status_code, 403)
        demain = (AUJOURDHUI + timedelta(days=1)).isoformat()
        self.assertEqual(self.post("finances", "courriers/", {"sens": "arrivee", "date": demain, "correspondant": "X", "objet": "Y"}).status_code, 400)

    def test_imputation_notifie_et_ouvre_le_courrier_au_seul_impute(self):
        c = self.courrier()
        terrain = self.comptes["terrain"]
        self.assertContains(self.post("terrain", f"courriers/{c['id']}/imputer/", {"impute_a": terrain.id}), "", status_code=404)
        reponse = self.post("direction", f"courriers/{c['id']}/imputer/",
                            {"impute_a": terrain.id, "instructions": "Préparer la réponse", "echeance": AUJOURDHUI.isoformat()})
        self.assertEqual(reponse.data["statut"], "impute")
        self.assertTrue(Notification.objects.filter(destinataire=terrain, lien=f"/logistique/courriers/{c['id']}").exists())
        self.assertEqual([x["id"] for x in self.clients["terrain"].get(API + "courriers/").data["results"]], [c["id"]])
        self.assertEqual(self.clients["collegue"].get(API + f"courriers/{c['id']}/").status_code, 404)
        self.assertEqual(self.post("terrain", f"courriers/{c['id']}/traiter/", {}).status_code, 400)  # suite obligatoire
        self.assertEqual(self.post("terrain", f"courriers/{c['id']}/traiter/", {"suite": "Participation confirmée"}).data["statut"], "traite")

    def test_retard_et_depart_en_reponse(self):
        c = self.courrier(date=(AUJOURDHUI - timedelta(days=10)).isoformat())
        self.post("finances", f"courriers/{c['id']}/imputer/",
                  {"impute_a": self.comptes["responsable"].id, "echeance": (AUJOURDHUI - timedelta(days=1)).isoformat()})
        self.assertTrue(self.clients["finances"].get(API + f"courriers/{c['id']}/").data["en_retard"])
        self.assertEqual(self.post("finances", "courriers/", {"sens": "arrivee", "date": AUJOURDHUI.isoformat(), "correspondant": "X",
                                                               "objet": "Y", "en_reponse_a": c["id"]}).status_code, 400)
        depart = self.courrier("depart", en_reponse_a=c["id"])
        arrivee = Courrier.objects.get(pk=c["id"])
        self.assertEqual((arrivee.statut, arrivee.suite), ("traite", f"Réponse envoyée : {depart['numero']}"))
        self.assertFalse(regles.en_retard(arrivee))
        autre, relie = self.courrier(), self.courrier("depart")  # départ relié après coup
        self.assertEqual(self.clients["finances"].patch(API + f"courriers/{relie['id']}/", {"en_reponse_a": autre["id"]}).status_code, 200)
        self.assertEqual(Courrier.objects.get(pk=autre["id"]).suite, f"Réponse envoyée : {relie['numero']}")


class ArchiveTests(Base):

    def setUp(self):
        super().setUp()
        self.rubrique = Rubrique.objects.create(code="2.1", intitule="Conventions de financement", duree=10)

    def deposer(self, qui="finances", acces="interne", fichier_joint=None, **champs):
        donnees = {"rubrique": self.rubrique.id, "titre": "Convention Going Beyond", "date_document": "2026-03-01",
                   "acces": acces, "fichier": fichier_joint or fichier(), **champs}
        reponse = self.post(qui, "archives/", donnees, format="multipart")
        self.assertEqual(reponse.status_code, 201, reponse.data)
        return reponse.data

    def visibles(self, qui):
        return {a["titre"] for a in self.clients[qui].get(API + "archives/").data["results"]}

    def test_acces_par_habilitation(self):
        self.deposer(titre="Interne")
        self.deposer(titre="Restreint", acces="restreint")
        confidentiel = self.deposer(titre="Confidentiel", acces="confidentiel")
        self.deposer("terrain", titre="Note du terrain", acces="confidentiel")
        self.assertEqual(self.visibles("terrain"), {"Interne", "Note du terrain"})
        self.assertEqual(self.visibles("collegue"), {"Interne"})
        self.assertEqual(self.visibles("responsable"), {"Interne", "Restreint"})
        self.assertEqual(len(self.visibles("direction")), 4)
        version = confidentiel["versions"][0]["id"]
        self.assertEqual(self.clients["responsable"].get(API + f"versions/{version}/fichier/").status_code, 404)
        telechargement = self.clients["direction"].get(API + f"versions/{version}/fichier/")
        telechargement.close()  # libère le fichier, sans quoi Windows refuse de l'effacer au nettoyage
        self.assertEqual(telechargement.status_code, 200)
        self.assertEqual(self.clients["collegue"].patch(API + f"archives/{confidentiel['id']}/", {"titre": "Z"}).status_code, 404)

    def test_versions_et_recherche_plein_texte(self):
        archive = self.deposer(mots_cles="bailleur")
        self.assertEqual(self.clients["collegue"].post(API + f"archives/{archive['id']}/versions/", {"fichier": fichier()},
                                                       format="multipart").status_code, 403)
        reponse = self.post("finances", f"archives/{archive['id']}/versions/",
                            {"fichier": docx("Cofinancement Union européenne"), "commentaire": "Signée"}, format="multipart")
        self.assertEqual([v["numero"] for v in reponse.data["versions"]], [2, 1])

        def trouves(q):
            return [a["id"] for a in self.clients["terrain"].get(API + "archives/", {"q": q}).data["results"]]
        self.assertEqual(trouves("cofinancement européenne"), [archive["id"]])  # le texte de la dernière version
        self.assertEqual(trouves("Korhogo"), [])  # le texte de la version remplacée ne compte plus
        self.assertEqual(trouves("bailleur convention"), [archive["id"]])
        self.assertEqual(self.post("finances", "archives/", {"rubrique": self.rubrique.id, "titre": "X", "date_document": "2026-01-01",
                                                              "fichier": fichier("script.exe")}, format="multipart").status_code, 400)

    def test_elimination_apres_la_duree_de_conservation(self):
        recente = self.deposer()
        ancienne = self.deposer(date_document="2010-02-01")
        self.assertEqual(self.clients["finances"].delete(API + f"archives/{ancienne['id']}/").status_code, 403)
        self.assertContains(self.clients["direction"].delete(API + f"archives/{recente['id']}/"), "2036", status_code=400)
        self.assertEqual([a["id"] for a in self.clients["direction"].get(API + "archives/", {"echues": 1}).data], [ancienne["id"]])
        self.assertEqual(self.clients["direction"].delete(API + f"archives/{ancienne['id']}/").status_code, 204)
        self.rubrique.sort_final = "conserver"
        self.rubrique.save()
        self.assertEqual(regles.eliminable(Archive.objects.get(pk=recente["id"]), date(2050, 1, 1)), False)

    def test_duree_de_conservation_bornee_a_200_ans(self):
        rubrique = {"code": "9", "intitule": "Divers"}
        self.assertEqual(self.post("finances", "rubriques/", {**rubrique, "duree": 9999}).status_code, 400)
        self.assertEqual(self.post("finances", "rubriques/", {**rubrique, "duree": 200}).status_code, 201)
        archive = self.deposer()
        Rubrique.objects.filter(pk=self.rubrique.pk).update(duree=9999)  # durée saisie avant la borne : la liste reste lisible
        reponse = self.clients["direction"].get(API + "archives/")
        self.assertEqual(reponse.status_code, 200)
        self.assertEqual((reponse.data["results"][0]["id"], reponse.data["results"][0]["fin_conservation"]), (archive["id"], date.max))

    def test_extraction_utf16_octets_nuls_et_docx_demesure(self):
        utf16 = self.deposer(fichier_joint=fichier("releve.txt", "Relevé de Korhogo".encode("utf-16")))
        self.assertEqual(Archive.objects.get(pk=utf16["id"]).texte, "Relevé de Korhogo")
        nuls = self.deposer(fichier_joint=fichier("export.csv", b"Bouake\x00;Man\x00"))
        self.assertEqual(Archive.objects.get(pk=nuls["id"]).texte, "Bouake;Man")  # PostgreSQL refuse l'octet nul
        tampon = io.BytesIO()
        with zipfile.ZipFile(tampon, "w", zipfile.ZIP_DEFLATED) as z:  # quelques Ko compressés, plus de 20 Mo décompressés
            z.writestr("word/document.xml", b"<w:t>" + b"A" * regles.XML_MAX + b"</w:t>")
        bombe = self.deposer(fichier_joint=SimpleUploadedFile("bombe.docx", tampon.getvalue()))
        self.assertEqual(Archive.objects.get(pk=bombe["id"]).texte, "")  # déposé, mais son texte n'est pas lu


class MissionTests(Base):

    def setUp(self):
        super().setUp()
        programme = Programme.objects.create(nom="Going Beyond", type="incubation", date_debut=date(2026, 1, 1))
        self.projet = Projet.objects.create(programme=programme, intitule="Going Beyond", date_debut=date(2026, 1, 1))
        self.ligne = LigneBudgetaire.objects.create(projet=self.projet, code="3.1", libelle="Missions", montant_prevu=1_000_000)
        self.bareme = Bareme.objects.create(zone="Intérieur du pays", indemnite_jour=15_000, hebergement_nuit=25_000)

    def demander(self, **champs):
        donnees = {"destination": "Korhogo", "objet": "Suivi des jeunes pairs", "debut": "2026-06-02", "fin": "2026-06-04",
                   "projet": self.projet.id, "ligne": self.ligne.id, "bareme": self.bareme.id, "transport": 20_000,
                   "structure_accueil": "Direction régionale de la Jeunesse", **champs}
        return self.post("terrain", "missions/", donnees)

    def test_demande_calcule_l_avance_au_bareme(self):
        reponse = self.demander()
        self.assertEqual(reponse.status_code, 201, reponse.data)
        self.assertEqual((reponse.data["avance"], reponse.data["frais"]["total"], reponse.data["statut"]), (115_000, 115_000, "soumise"))
        self.bareme.indemnite_jour = 50_000
        self.bareme.save()
        self.assertEqual(self.clients["terrain"].get(API + f"missions/{reponse.data['id']}/").data["frais"]["total"], 115_000)
        self.assertEqual(self.demander(avance=80_000).data["avance"], 80_000)
        self.assertContains(self.demander(avance=500_000), "barème", status_code=400)
        self.assertEqual(self.demander(bareme="").status_code, 400)
        self.assertEqual(self.demander(transport=10**20).status_code, 400)  # montant démesuré : refus, pas d'erreur 500
        self.assertEqual(self.demander(autres_frais=9 * 10**18, transport=9 * 10**18).status_code, 400)
        self.assertEqual(self.clients["collegue"].get(API + f"missions/{reponse.data['id']}/").status_code, 404)

    def test_visa_d_accueil_apres_approbation_et_pendant_la_mission(self):
        m = self.demander().data
        visa = {"visa_nom": "M. Coulibaly", "visa_date": "2026-06-03"}
        self.assertContains(self.post("terrain", f"missions/{m['id']}/visa/", visa), "approuvée", status_code=400)
        Mission.objects.filter(pk=m["id"]).update(statut=Mission.Statut.APPROUVEE)
        self.assertContains(self.post("terrain", f"missions/{m['id']}/visa/", {**visa, "visa_date": "2026-06-10"}), "pendant", status_code=400)
        reponse = self.post("terrain", f"missions/{m['id']}/visa/", {**visa, "fichier": fichier("visa.pdf", b"%PDF")}, format="multipart")
        self.assertEqual((reponse.status_code, reponse.data["frais"]["visa_nom"], reponse.data["frais"]["visa_fichier"],
                          reponse.data["frais"]["visa_extension"]), (200, "M. Coulibaly", True, ".pdf"))
        scan = self.clients["direction"].get(API + f"missions/{m['id']}/visa/")
        scan.close()
        self.assertEqual(scan.status_code, 200)


class StockEtBiensTests(Base):

    def test_sortie_limitee_au_solde_avec_bon_et_alerte(self):
        article = self.post("finances", "articles/", {"designation": "Rames de papier A4", "unite": "rame", "seuil": 5}).data
        self.assertEqual(self.post("terrain", "mouvements/", {"article": article["id"], "sens": "entree", "quantite": 3,
                                                               "date": "2026-12-01"}).status_code, 403)
        self.post("finances", "mouvements/", {"article": article["id"], "sens": "entree", "quantite": 12, "date": "2026-12-01"})
        refus = self.post("finances", "mouvements/", {"article": article["id"], "sens": "sortie", "quantite": 13, "date": "2026-12-02"})
        self.assertContains(refus, "12 rame", status_code=400)
        sortie = self.post("finances", "mouvements/", {"article": article["id"], "sens": "sortie", "quantite": 8, "date": "2026-12-02",
                                                       "tiers": "Équipe Conductor"}).data
        self.assertTrue(sortie["numero"].startswith("BS-"))
        fiche = self.clients["responsable"].get(API + f"articles/{article['id']}/").data
        self.assertEqual((fiche["solde"], fiche["alerte"], len(fiche["mouvements"])), (4, True, 2))
        self.assertTrue(Notification.objects.filter(destinataire=self.comptes["direction"], titre__startswith="Stock bas").exists())

    def test_immobilisation_codee_affectee_puis_sortie(self):
        bien = self.post("finances", "immobilisations/", {"designation": "Ordinateur portable", "date_acquisition": "2026-02-10",
                                                          "valeur": 650_000, "affecte_a": self.comptes["terrain"].id}).data
        self.assertTrue(bien["code"].startswith("IM-"))
        self.assertEqual(bien["affecte_a_nom"], "Terrain")
        self.assertEqual(self.clients["terrain"].get(API + "immobilisations/").status_code, 403)
        adresse = API + f"immobilisations/{bien['id']}/"
        self.assertEqual(self.clients["finances"].patch(adresse, {"sortie": "cession"}).status_code, 400)  # date de sortie exigée
        sorti = self.clients["finances"].patch(adresse, {"sortie": "cession", "date_sortie": "2026-12-05"}).data
        self.assertEqual((sorti["sortie_libelle"], sorti["affecte_a"]), ("Cession", None))
        remis = self.clients["finances"].patch(adresse, {"sortie": ""})  # remis en service : la date de sortie tombe avec le motif
        self.assertEqual((remis.status_code, remis.data["sortie"], remis.data["date_sortie"]), (200, "", None))

    def test_reservation_sans_chevauchement(self):
        salle = self.post("finances", "ressources/", {"nom": "Salle du Green Digital Center", "type": "salle"}).data
        creneau = {"ressource": salle["id"], "debut": "2030-01-10T09:00:00Z", "fin": "2030-01-10T12:00:00Z", "objet": "Atelier"}
        premiere = self.post("terrain", "reservations/", creneau)
        self.assertEqual(premiere.status_code, 201, premiere.data)
        self.assertContains(self.post("collegue", "reservations/", {**creneau, "debut": "2030-01-10T11:00:00Z", "fin": "2030-01-10T13:00:00Z"}),
                            "déjà réservé", status_code=400)
        self.assertEqual(self.post("collegue", "reservations/", {**creneau, "debut": "2030-01-10T12:00:00Z", "fin": "2030-01-10T13:00:00Z"}).status_code, 201)
        self.assertEqual(self.clients["collegue"].delete(API + f"reservations/{premiere.data['id']}/").status_code, 403)
        self.assertEqual(self.clients["terrain"].delete(API + f"reservations/{premiere.data['id']}/").status_code, 204)

    def test_reservation_simultanee_recontrolee_dans_la_transaction(self):
        """Une demande concurrente enregistre le même créneau entre la validation et l'écriture : la seconde est refusée.
        SQLite ignore le verrou (select_for_update) ; c'est le contrôle refait à l'écriture que ce test couvre."""
        salle = Ressource.objects.create(nom="Salle de réunion", type="salle")
        valider = ReservationSerializer.is_valid

        def valider_puis_concurrente(serializer, *args, **kwargs):
            valide = valider(serializer, *args, **kwargs)
            Reservation.objects.create(ressource=salle, debut=datetime(2030, 1, 10, 9, tzinfo=tz.utc),
                                       fin=datetime(2030, 1, 10, 12, tzinfo=tz.utc), objet="Demande simultanée",
                                       demandeur=self.comptes["collegue"])
            return valide

        with patch.object(ReservationSerializer, "is_valid", valider_puis_concurrente):
            reponse = self.post("terrain", "reservations/", {"ressource": salle.id, "debut": "2030-01-10T09:00:00Z",
                                                             "fin": "2030-01-10T12:00:00Z", "objet": "Atelier"})
        self.assertContains(reponse, "déjà réservé", status_code=400)
        self.assertEqual(salle.reservations.count(), 1)
