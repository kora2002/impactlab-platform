from datetime import date, timedelta

from django.contrib.auth.hashers import check_password
from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import SimpleTestCase, TestCase, override_settings
from rest_framework.test import APIClient

from apps.consultants.models import Intervenant, Livrable, Mission
from apps.decaissements.tests import CircuitBase
from apps.gouvernance.models import Organe
from apps.notifications.models import Notification
from apps.users.models import Utilisateur

from . import regles
from .models import Alerte, Declaration, Habilitation, Piece

API = "/api/ethique/"


def fichier(nom="preuve.pdf", taille=10):
    return SimpleUploadedFile(nom, b"x" * taille)


@override_settings(PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"])  # hachage rapide, tests seulement
class Base(TestCase):
    """Comptes : direction, référent et comité habilités, un agent de terrain ; un client par compte."""

    def setUp(self):
        cache.clear()  # les limites d'envoi du canal public comptent dans le cache
        self.comptes = {n: Utilisateur.objects.create_user(n, password="x", role=r, first_name=n.capitalize()) for n, r in
                        (("direction", "direction"), ("referent", "merl"), ("comite", "finances"), ("terrain", "terrain"))}
        Habilitation.objects.create(compte=self.comptes["referent"], qualite="referent")
        Habilitation.objects.create(compte=self.comptes["comite"], qualite="comite")
        self.clients = {}
        for nom, compte in self.comptes.items():
            self.clients[nom] = APIClient()
            self.clients[nom].force_authenticate(compte)
        self.public = APIClient()

    def tearDown(self):
        for piece in Piece.objects.all():
            piece.fichier.delete(save=False)

    def signaler(self, **champs):
        donnees = {"categorie": "fraude", "faits": "Des factures gonflées pour l'atelier de mars.", "anonyme": True, **champs}
        return self.public.post(API + "signalements/", donnees, format="multipart")


class JoursOuvresTests(SimpleTestCase):

    def test_jours_ouvres_sans_le_week_end(self):
        vendredi = date(2026, 12, 4)
        self.assertEqual(regles.jours_ouvres(vendredi, 3), date(2026, 12, 9))
        self.assertEqual(regles.jours_ouvres(vendredi, 10), date(2026, 12, 18))
        self.assertEqual(regles.normaliser(" abcd-efgh jkmn "), "ABCDEFGHJKMN")


class SignalementPublicTests(Base):

    def test_signalement_anonyme_suivi_et_message(self):
        reponse = self.signaler(nom="Ne doit pas rester", fichiers=[fichier(), fichier("photo.jpg")])
        self.assertEqual(reponse.status_code, 201, reponse.data)
        numero, code = reponse.data["numero"], reponse.data["code"]
        self.assertRegex(numero, rf"^AL-{date.today().year}-001$")
        alerte = Alerte.objects.get(numero=numero)
        self.assertEqual((alerte.nom, alerte.pieces.count()), ("", 2))
        self.assertNotIn(code, alerte.code_hache)
        self.assertTrue(check_password(regles.normaliser(code), alerte.code_hache))
        # Les habilités sont prévenus, sans le contenu
        self.assertEqual(set(Notification.objects.values_list("destinataire__username", flat=True)), {"referent", "comite"})

        # Suivi : le code se saisit sans tirets ni majuscules ; un code ou un numéro faux donne la même réponse
        suivi = self.public.post(API + "signalements/suivi/", {"numero": numero.lower(), "code": code.replace("-", "").lower()})
        self.assertEqual((suivi.status_code, suivi.data["statut"]), (200, "Reçue"))
        faux = [self.public.post(API + "signalements/suivi/", corps) for corps in
                ({"numero": numero, "code": "AAAA-BBBB-CCCC"}, {"numero": "AL-1999-001", "code": code})]
        self.assertEqual({(r.status_code, r.data["detail"]) for r in faux}, {(404, "Numéro de suivi ou code secret incorrect.")})

        # Un jeton périmé n'empêche pas le lanceur d'écrire
        self.public.credentials(HTTP_AUTHORIZATION="Bearer perime")
        message = self.public.post(API + "signalements/message/", {"numero": numero, "code": code, "texte": "Autre élément."})
        self.assertEqual(message.status_code, 200, message.data)
        self.assertEqual([m["de_lanceur"] for m in message.data["messages"]], [True])
        self.assertEqual(self.public.post(API + "signalements/message/", {"numero": numero, "code": code}).status_code, 400)

    def test_controles_du_formulaire_public(self):
        self.assertIn("nom", self.signaler(anonyme=False).data)
        nomme = self.signaler(anonyme=False, nom="Awa K.", contact="07 00 00 00")
        self.assertEqual(Alerte.objects.get(numero=nomme.data["numero"]).contact, "07 00 00 00")
        cache.clear()  # les dépôts refusés comptent aussi dans la limite horaire
        self.assertEqual(self.signaler(fichiers=[fichier(f"p{i}.pdf") for i in range(6)]).status_code, 400)
        self.assertEqual(self.signaler(fichiers=[fichier("outil.exe")]).status_code, 400)
        self.assertEqual(self.signaler(fichiers=[fichier(taille=10 * 1024 * 1024 + 1)]).status_code, 400)
        self.assertEqual(self.signaler(faits="").status_code, 400)

    def test_cinq_signalements_par_heure(self):
        codes = [self.signaler().status_code for _ in range(6)]
        self.assertEqual(codes, [201] * 5 + [429])


class AlerteTests(Base):

    def setUp(self):
        super().setUp()
        reponse = self.signaler(fichiers=[fichier()])
        self.numero, self.code = reponse.data["numero"], reponse.data["code"]
        self.alerte = Alerte.objects.get(numero=self.numero)
        self.url = f"{API}alertes/{self.alerte.id}/"

    def agir(self, action, qui="referent", **donnees):
        return self.clients[qui].post(f"{self.url}{action}/", donnees, format="json")

    def test_droits_recusation_et_journal(self):
        self.assertEqual(self.clients["direction"].get(API + "alertes/").status_code, 403)
        self.assertEqual(self.clients["terrain"].get(self.url).status_code, 403)
        self.assertEqual(len(self.clients["comite"].get(API + "alertes/").data["results"]), 1)

        # Le référent désigne le membre du comité comme mis en cause : il perd l'accès au dossier et à ses pièces
        modif = self.clients["referent"].patch(self.url, {"mis_en_cause": [self.comptes["comite"].id],
                                                          "mesures_conservatoires": "Suspension de la délégation de signature."}, format="json")
        self.assertEqual(modif.status_code, 200, modif.data)
        piece = self.alerte.pieces.get()
        self.assertEqual(self.clients["comite"].get(API + "alertes/").data["results"], [])
        self.assertEqual(self.clients["comite"].get(self.url).status_code, 404)
        self.assertEqual(self.clients["comite"].get(f"{API}pieces/{piece.id}/").status_code, 404)
        telechargement = self.clients["referent"].get(f"{API}pieces/{piece.id}/")
        self.assertEqual((telechargement.status_code, b"".join(telechargement.streaming_content)), (200, b"x" * 10))
        telechargement.close()

        # Un nouvel élément du lanceur ne prévient plus le mis en cause
        Notification.objects.all().delete()
        self.public.post(API + "signalements/message/", {"numero": self.numero, "code": self.code, "texte": "Complément."})
        self.assertEqual(list(Notification.objects.values_list("destinataire__username", flat=True)), ["referent"])

        # Journal : la consultation répétée n'est notée qu'une fois
        self.clients["referent"].get(self.url)
        actions = list(self.alerte.acces.values_list("compte__username", "action"))
        self.assertEqual(actions.count(("referent", regles.CONSULTATION)), 1)
        self.assertIn(("referent", "Modification : mesures conservatoires, personnes mises en cause"), actions)
        self.assertIn(("referent", "Ouverture de la pièce : preuve.pdf"), actions)

    def test_circuit_et_delais(self):
        Alerte.objects.filter(pk=self.alerte.pk).update(date_reception=date.today() - timedelta(days=30))
        fiche = self.clients["referent"].get(self.url).data
        self.assertEqual((fiche["echeance"]["libelle"], fiche["retard"]), ("Accusé de réception", True))

        self.assertEqual(self.agir("statuer", recevable=True).status_code, 400)  # accusé d'abord
        self.assertEqual(self.agir("accuser").data["statut"], "accusee")
        suivi = self.public.post(API + "signalements/suivi/", {"numero": self.numero, "code": self.code}).data
        self.assertEqual((suivi["statut"], [m["de_lanceur"] for m in suivi["messages"]]), ("Réception accusée", [False]))

        self.assertEqual(self.agir("statuer", recevable=False).status_code, 400)  # irrecevable sans motif
        self.assertEqual(self.agir("statuer", recevable=True).data["statut"], "enquete")
        audition = self.clients["referent"].post(f"{self.url}auditions/", {"date": "2026-12-01", "personne": "Témoin A",
                                                                          "qualite": "temoin", "compte_rendu": "Confirme les faits."})
        self.assertEqual(len(audition.data["auditions"]), 1)

        self.assertEqual(self.agir("conclure", conclusions="Faits établis.", sanction="Avertissement").status_code, 400)
        self.assertEqual(self.agir("conclure", conclusions="Faits établis.", niveau=7).status_code, 400)
        conclue = self.agir("conclure", conclusions="Faits établis.", niveau="3", sanction="Mise à pied")
        self.assertEqual((conclue.data["statut"], conclue.data["niveau"]), ("conclue", 3))

        # La décision attend la réponse du mis en cause ou la fin de son délai de 10 jours ouvrés
        self.assertEqual(self.agir("decider", decision="Mise à pied de 8 jours.").status_code, 400)
        decidee = self.agir("decider", decision="Mise à pied de 8 jours.", reponse="Conteste le montant.")
        self.assertEqual(decidee.data["statut"], "decidee")

        self.assertEqual(self.agir("clore").status_code, 400)  # délai de recours en cours
        self.assertEqual(self.agir("recours", recours="Recours devant le CA.").status_code, 200)
        self.assertEqual(self.agir("recours", recours="Second recours.").status_code, 400)
        self.assertEqual(self.agir("clore").status_code, 400)  # issue du recours exigée
        close = self.agir("clore", issue="Décision confirmée par le CA.")
        self.assertEqual((close.data["statut"], close.data["date_cloture"]), ("close", date.today().isoformat()))
        self.assertEqual(self.public.post(API + "signalements/message/", {"numero": self.numero, "code": self.code,
                                                                          "texte": "Encore."}).status_code, 400)

        stats = self.clients["direction"].get(API + "statistiques/", {"annee": (date.today() - timedelta(days=30)).year}).data
        self.assertEqual((stats["total"], stats["delai_traitement"]), (1, 30.0))
        self.assertEqual(next(n["nombre"] for n in stats["niveaux"] if n["cle"] == 3), 1)
        self.assertNotIn(self.numero, str(stats))
        self.assertEqual(self.clients["terrain"].get(API + "statistiques/").status_code, 403)

    def test_irrecevable(self):
        self.agir("accuser")
        close = self.agir("statuer", recevable=False, motif="Faits sans lien avec IMPACT'LAB.")
        self.assertEqual((close.data["statut"], close.data["recevable"]), ("close", False))


class ConflitsTests(Base):

    def declarer(self, qui="terrain", **corps):
        return self.clients[qui].post(API + "declarations/", corps, format="json")

    def test_declarations(self):
        self.assertEqual(self.declarer(type="annuelle").status_code, 400)  # ni « aucun » ni intérêts
        self.assertEqual(self.declarer(type="annuelle", aucun=True).status_code, 201)
        self.assertEqual(self.declarer(type="annuelle", interets="Gérant d'une SARL").status_code, 400)  # déjà faite
        self.assertEqual(self.declarer(type="ponctuelle", interets="Mon cousin").status_code, 400)  # sans objet
        cabinet = Intervenant.objects.create(nom="Cabinet Conseil")
        self.assertEqual(self.declarer(type="ponctuelle", intervenant=cabinet.id).status_code, 400)  # sans nature du lien
        self.assertEqual(self.declarer(type="ponctuelle", intervenant=cabinet.id, interets="Mon cousin").status_code, 201)
        self.declarer("direction", type="annuelle", aucun=True)
        mien = self.clients["terrain"].get(API + "declarations/").data["results"]
        self.assertEqual({d["declarant"] for d in mien}, {"Terrain"})
        self.assertEqual(len(self.clients["referent"].get(API + "declarations/").data["results"]), 3)
        # Le déclarant ne lève pas lui-même son exclusion
        ponctuelle = next(d for d in mien if d["type"] == "ponctuelle")
        self.assertEqual(self.clients["terrain"].delete(f"{API}declarations/{ponctuelle['id']}/").status_code, 403)
        self.assertEqual(self.clients["direction"].delete(f"{API}declarations/{ponctuelle['id']}/").status_code, 204)

    def test_le_mandataire_en_conflit_ne_vote_pas(self):
        gouvernance = "/api/gouvernance/"
        ca = Organe.objects.get(code="CA")
        for nom in ("Président", "Bamba", "Coulibaly", "Diallo", "Ehui", "Fofana"):
            ca.mandats.create(personne=nom, fonction="Administrateur", est_president=nom == "Président", date_debut=date(2026, 1, 15))
        direction = self.clients["direction"]
        reunion = direction.post(gouvernance + "reunions/", {"organe": ca.pk, "date": "2027-03-12", "lieu": "Siège"}).data
        participations = {p["personne"]: p["id"] for p in direction.get(f"{gouvernance}reunions/{reunion['id']}/").data["participations"]}
        for nom in ("Président", "Bamba", "Coulibaly", "Diallo"):
            direction.patch(f"{gouvernance}participations/{participations[nom]}/", {"presence": "present"})
        resolution = direction.post(gouvernance + "resolutions/", {"reunion": reunion["id"], "type": "budget", "libelle": "Marché d'impression"}).data
        bamba = ca.mandats.get(personne="Bamba")

        self.assertEqual(self.declarer(type="ponctuelle", mandat=bamba.id, resolution=resolution["id"], interets="Gérant").status_code, 400)
        autre_objet = {"intervenant": Intervenant.objects.create(nom="Cabinet").id}
        self.assertEqual(self.declarer("referent", type="ponctuelle", mandat=bamba.id, interets="x", **autre_objet).status_code, 400)
        self.assertEqual(self.declarer("referent", type="ponctuelle", mandat=bamba.id, resolution=resolution["id"],
                                       interets="Gérant de l'imprimerie candidate").status_code, 201)

        def voter(nom, choix):
            return direction.post(f"{gouvernance}resolutions/{resolution['id']}/votes/", {"participation": participations[nom], "choix": choix})

        refus = voter("Bamba", "pour")
        self.assertEqual(refus.status_code, 400)
        self.assertIn("conflit d'intérêts", refus.data["detail"])
        self.assertEqual(voter("Coulibaly", "pour").status_code, 200)
        self.assertEqual(voter("Bamba", "").status_code, 200)  # retirer un vote reste possible

    def test_le_point_focal_en_conflit_ne_valide_pas_le_livrable(self):
        focal = self.comptes["referent"]
        cabinet = Intervenant.objects.create(nom="Cabinet Conseil")
        mission = Mission.objects.create(intervenant=cabinet, intitule="Étude", point_focal=focal, debut=date(2026, 3, 1), honoraires=1_000_000)
        livrable = Livrable.objects.create(mission=mission, libelle="Rapport", echeance=date(2026, 4, 1), montant=400_000, statut="remis")
        self.declarer("referent", type="ponctuelle", intervenant=cabinet.id, interets="Ancien associé")
        url = f"/api/consultants/livrables/{livrable.id}/valider/"
        refus = self.clients["referent"].post(url)
        self.assertEqual(refus.status_code, 403)
        self.assertIn("conflit d'intérêts", refus.data["detail"])
        self.assertEqual(self.clients["direction"].post(url).status_code, 200)


class ConflitFournisseurTests(CircuitBase):

    def test_le_compte_en_conflit_n_agit_pas_sur_la_commande(self):
        req = self.demande(nb_mois=1)  # 30 000 FCFA, gré à gré
        self.agir("demandeur", req, "soumettre")
        verifiee = self.agir("finance", req, "verifier", imputations=[{"ligne": self.ligne_2.id, "montant": 30_000}])
        self.assertEqual(verifiee.status_code, 200, verifiee.data)
        fournisseur = self.fournisseur("Imprimerie du Plateau")
        offre = self.offre(req, fournisseur, 30_000).data["offres"][0]["id"]
        declaration = Declaration.objects.create(type="ponctuelle", compte=Utilisateur.objects.get(username="finance"), annee=2026,
                                                 interets="Le gérant est mon frère", fournisseur_id=fournisseur)
        refus = self.agir("finance", req, "retenir", offre=offre)
        self.assertEqual(refus.status_code, 400)
        self.assertIn("conflit d'intérêts", str(refus.data))
        declaration.delete()
        self.assertEqual(self.agir("finance", req, "retenir", offre=offre).status_code, 200)

        Declaration.objects.create(type="ponctuelle", compte=Utilisateur.objects.get(username="de"), annee=2026,
                                   interets="Actionnaire", fournisseur_id=fournisseur)
        self.assertEqual(self.agir("de", req, "approuver").status_code, 400)
        self.assertEqual(self.agir("pca", req, "approuver").status_code, 200)


class CampagneTests(Base):

    def test_signatures_formations_et_campagne(self):
        terrain = self.clients["terrain"]
        self.assertEqual(terrain.post(API + "signatures/", {"document": "code"}).status_code, 400)  # pas encore déposé
        self.assertEqual(terrain.put(API + "reglage/", {"code": fichier("code.pdf")}, format="multipart").status_code, 403)
        documents = self.clients["direction"].put(API + "reglage/", {"code": fichier("code.pdf"), "peas": fichier("peas.pdf")}, format="multipart")
        self.assertTrue(documents.data["code"])
        self.assertEqual(terrain.post(API + "signatures/", {"document": "code"}).status_code, 201)
        self.assertEqual(terrain.post(API + "signatures/", {"document": "code"}).status_code, 400)
        self.assertEqual(terrain.post(API + "signatures/", {"document": "charte"}).status_code, 400)
        moi = terrain.get(API + "moi/").data
        self.assertEqual((list(moi["signatures"]), moi["declaration_annuelle"], moi["habilitation"]), (["code"], False, None))

        formation = {"compte": self.comptes["terrain"].id, "theme": "peas", "intitule": "Sensibilisation PEAS", "date": date.today().isoformat()}
        self.assertEqual(terrain.post(API + "formations/", formation).status_code, 403)
        self.assertEqual(self.clients["referent"].post(API + "formations/", formation).status_code, 201)
        terrain.post(API + "declarations/", {"type": "annuelle", "aucun": True}, format="json")

        self.assertEqual(terrain.get(API + "campagne/").status_code, 403)
        campagne = self.clients["direction"].get(API + "campagne/").data
        self.assertEqual(campagne["comptes"], 4)
        self.assertEqual(campagne["taux"], {"code": 25, "peas": 0, "declaration": 25, "formation_peas": 25})
        ligne = next(ligne for ligne in campagne["lignes"] if ligne["nom"] == "Terrain")
        self.assertEqual((bool(ligne["code"]), ligne["declaration"], ligne["formation_peas"]), (True, True, True))

        # Les documents restent hors du test : on efface les fichiers déposés
        reglage = regles.reglage()
        reglage.code_ethique.delete(save=False)
        reglage.politique_peas.delete(save=False)
