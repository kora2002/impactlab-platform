import hashlib
import hmac
import json
import socket
import urllib.error
from datetime import date
from unittest import mock

from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import DatabaseError
from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from apps.beneficiaires.models import Beneficiaire, MembreStructure, Structure
from apps.benevoles.models import Benevole
from apps.comptabilite.models import Compte, CompteTresorerie, LigneReleve
from apps.dons.models import Don, Donateur
from apps.inscriptions.models import Inscription
from apps.membres.models import Membre, Paiement
from apps.notifications.models import Notification
from apps.notifications.services import par_role
from apps.partenariats.models import Convention, Partenaire
from apps.programmes.models import Cohorte, Programme
from apps.projets.models import Projet
from apps.users.models import Utilisateur

from . import regles
from .models import Abonnement, Application, ComptePortail, Consentement, Envoi, Fusion, Identifiant

API = "/api/portail/"


class Reponse:
    """Réponse HTTP simulée : aucun appel réseau dans les tests."""
    msg = "Réponse simulée"

    def __init__(self, code=200, redirection=""):
        self.code = self.status = code
        self.entetes = {"location": redirection} if redirection else {}

    def info(self):
        return self.entetes

    def read(self, *args):
        return b""

    def close(self):
        pass

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


# DNS simulé : aucune résolution réelle dans les tests ; tout autre nom résout vers une adresse publique
ADRESSES = {"localhost": "127.0.0.1", "169.254.169.254": "169.254.169.254", "interne.exemple.ci": "10.0.0.5"}


def resolution(hote, *args, **kwargs):
    return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", (ADRESSES.get(hote, "93.184.216.34"), 0))]


@override_settings(PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"])  # hachage rapide, tests seulement
@override_settings(PAIEMENT_SIMULE=True)  # confirmation simulée, comme en démonstration
class Base(TestCase):

    def setUp(self):
        cache.clear()  # limite des connexions
        self.reseau = mock.Mock(return_value=Reponse())  # tout appel HTTP ou HTTPS passe par ici
        for cible, simulation in (("socket.getaddrinfo", mock.Mock(side_effect=resolution)),
                                  ("urllib.request.HTTPHandler.http_open", self.reseau),
                                  ("urllib.request.HTTPSHandler.https_open", self.reseau)):
            simule = mock.patch(cible, simulation)
            simule.start()
            self.addCleanup(simule.stop)
        self.comptes = {r: Utilisateur.objects.create_user(r, password="x", role=r) for r in ("direction", "merl", "finances")}
        self.clients = {}
        for role, compte in self.comptes.items():
            self.clients[role] = APIClient()
            self.clients[role].force_authenticate(compte)
        programme = Programme.objects.create(nom="Going Beyond", type="incubation", date_debut=date(2026, 1, 1))
        self.projet = Projet.objects.create(programme=programme, intitule="Projet A", date_debut=date(2026, 1, 1), phase="execution")
        self.autre = Projet.objects.create(programme=programme, intitule="Projet B", date_debut=date(2026, 1, 1))

    def beneficiaire(self, nom, telephone, email="", **champs):
        return Beneficiaire.objects.create(nom=nom, prenom="Test", genre="femme", telephone=telephone, email=email, **champs)

    def compte_portail(self, espace, fiche, identifiant="awa"):
        reponse = self.clients["direction"].post(API + "comptes/", {"espace": espace, "fiche": fiche.pk, "identifiant": identifiant,
                                                                    "mot_de_passe": "Portail-2026!"}, format="json")
        self.assertEqual(reponse.status_code, 201, reponse.data)
        client = APIClient()
        connexion = client.post("/api/users/login/", {"username": identifiant, "password": "Portail-2026!"}, format="json")
        self.assertEqual(connexion.data["utilisateur"]["portail"], espace)
        client.credentials(HTTP_AUTHORIZATION=f"Bearer {connexion.data['access']}")
        return client


class ApplicationsTests(Base):

    def test_cle_hachee_portees_consentement_et_revocation(self):
        consenti, refuse = self.beneficiaire("Kouassi", "0700000001"), self.beneficiaire("Yao", "0700000002")
        Consentement.objects.create(beneficiaire=consenti, accorde=True, source="papier")
        Consentement.objects.create(beneficiaire=refuse, accorde=True, source="papier")
        Consentement.objects.create(beneficiaire=refuse, accorde=False, source="oral")  # retrait : le dernier fait foi
        reponse = self.clients["direction"].post(API + "applications/", {"nom": "Academy", "plateforme": "academy", "portees": ["beneficiaires"]},
                                                 format="json")
        cle = reponse.data["cle"]
        application = Application.objects.get()
        self.assertEqual(application.cle_hachee, hashlib.sha256(cle.encode()).hexdigest())
        self.assertNotIn(cle, json.dumps(self.clients["direction"].get(API + "applications/").data))

        plateforme = APIClient()
        self.assertEqual(plateforme.get(API + "donnees/beneficiaires/").status_code, 401)
        donnees = plateforme.get(API + "donnees/beneficiaires/", HTTP_X_CLE_API=cle)
        self.assertEqual([b["id"] for b in donnees.data["results"]], [consenti.id])
        self.assertEqual(plateforme.get(API + "donnees/membres/", HTTP_X_CLE_API=cle).status_code, 403)  # hors portée
        self.assertEqual(self.clients["merl"].post(API + f"applications/{application.id}/revoquer/").status_code, 403)
        self.clients["direction"].post(API + f"applications/{application.id}/revoquer/")
        self.assertEqual(plateforme.get(API + "donnees/beneficiaires/", HTTP_X_CLE_API=cle).status_code, 401)


class WebhooksTests(Base):

    def test_evenement_signe_en_hmac_et_journal(self):
        reponse = self.clients["direction"].post(API + "abonnements/", {"nom": "Academy", "url": "https://academy.exemple.ci/crochet",
                                                                         "evenements": ["beneficiaire.cree", "don.cree"]}, format="json")
        secret = reponse.data["secret"]
        self.assertNotIn("secret", self.clients["direction"].get(API + "abonnements/").data["results"][0])
        with self.captureOnCommitCallbacks(execute=True):
            beneficiaire = self.beneficiaire("Kouassi", "0700000001")
        requete = self.reseau.call_args.args[0]
        attendue = "sha256=" + hmac.new(secret.encode(), requete.data, hashlib.sha256).hexdigest()
        self.assertEqual(requete.get_header("X-impactlab-signature"), attendue)
        self.assertEqual(json.loads(requete.data)["donnees"], {"id": beneficiaire.id})
        envoi = Envoi.objects.get()
        self.assertEqual((envoi.evenement, envoi.reussi, envoi.code_http), ("beneficiaire.cree", True, 200))

    def test_tester_journalise_l_echec_et_adresse_controlee(self):
        refus = self.clients["direction"].post(API + "abonnements/", {"nom": "X", "url": "ftp://exemple.ci/", "evenements": ["don.cree"]},
                                               format="json")
        self.assertEqual(refus.status_code, 400)
        abonnement = self.clients["direction"].post(API + "abonnements/", {"nom": "Blêblê", "url": "https://bleble.exemple.ci/",
                                                                            "evenements": ["don.cree"]}, format="json").data
        self.reseau.side_effect = urllib.error.URLError("hôte injoignable")
        envoi = self.clients["direction"].post(API + f"abonnements/{abonnement['id']}/tester/").data
        self.assertFalse(envoi["reussi"])
        self.assertIn("injoignable", envoi["erreur"])
        self.assertEqual(self.clients["direction"].get(API + "envois/").data["results"][0]["evenement"], "test")

    def test_un_echec_n_arrete_ni_la_saisie_ni_les_abonnements_suivants(self):
        premier, second = (Abonnement.objects.create(nom=nom, url=f"https://{nom}.exemple.ci/", evenements=["beneficiaire.cree"],
                                                     secret="s", cree_par=self.comptes["direction"]) for nom in ("a", "b"))
        sauver = Envoi.save

        def save(envoi, *args, **kwargs):  # le journal du premier abonnement est en panne
            if envoi.abonnement_id == premier.id:
                raise DatabaseError("journal indisponible")
            return sauver(envoi, *args, **kwargs)

        with self.assertLogs("apps.portail.regles", "ERROR"), mock.patch.object(Envoi, "save", save), \
                self.captureOnCommitCallbacks(execute=True):
            self.beneficiaire("Kouassi", "0700000001")  # aucune exception ne remonte : l'échec est consigné
        self.assertEqual(self.reseau.call_count, 2)
        self.assertEqual(list(Envoi.objects.values_list("abonnement", flat=True)), [second.id])

    def test_adresse_interne_refusee_et_redirection_non_suivie(self):
        for url in ("http://169.254.169.254/latest/meta-data/", "http://localhost:8000/api/", "https://interne.exemple.ci/crochet"):
            reponse = self.clients["direction"].post(API + "abonnements/", {"nom": "X", "url": url, "evenements": ["don.cree"]}, format="json")
            self.assertEqual(reponse.status_code, 400, url)
            self.assertIn("réseau interne", str(reponse.data["url"]))
        abonnement = self.clients["direction"].post(API + "abonnements/", {"nom": "Academy", "url": "https://academy.exemple.ci/",
                                                                            "evenements": ["don.cree"]}, format="json").data
        tester = API + f"abonnements/{abonnement['id']}/tester/"
        with mock.patch.dict(ADRESSES, {"academy.exemple.ci": "192.168.1.20"}):  # le nom résout maintenant vers le réseau interne
            envoi = self.clients["direction"].post(tester).data
        self.assertEqual((envoi["reussi"], self.reseau.call_count), (False, 0))
        self.assertIn("réseau interne", envoi["erreur"])
        self.reseau.return_value = Reponse(302, redirection="http://169.254.169.254/latest/meta-data/")
        envoi = self.clients["direction"].post(tester).data
        self.assertEqual((envoi["reussi"], envoi["code_http"], self.reseau.call_count), (False, 302, 1))  # redirection non suivie


class RegistreTests(Base):

    def test_detection_par_telephone_email_et_identifiant(self):
        a, b = self.beneficiaire("A", "+225 07 00 00 00 01"), self.beneficiaire("B", "0700000001")
        c, d = self.beneficiaire("C", "0500000003", "Awa@Exemple.ci"), self.beneficiaire("D", "0500000004", "awa@exemple.ci ")
        e, f = self.beneficiaire("E", "0100000005"), self.beneficiaire("F", "0100000006")
        self.beneficiaire("Seule", "0100000007")
        Identifiant.objects.create(beneficiaire=e, valeur="CI 0012 345")
        Identifiant.objects.create(beneficiaire=f, valeur="ci0012345")
        groupes = {tuple(x["id"] for x in g["fiches"]): g["criteres"] for g in self.clients["direction"].get(API + "doublons/").data}
        self.assertEqual(groupes, {(a.id, b.id): ["Téléphone"], (c.id, d.id): ["E-mail"], (e.id, f.id): ["Identifiant"]})
        self.assertEqual(self.clients["merl"].get(API + "doublons/").status_code, 403)

    def test_fusion_rattache_complete_et_trace(self):
        principal = self.beneficiaire("Kouassi", "0700000001")
        doublon = self.beneficiaire("Kouassi", "07 00 00 00 01", "awa@exemple.ci", localite="Bouaké")
        commune, propre = Structure.objects.create(nom="Coop", type="association"), Structure.objects.create(nom="Start", type="entreprise")
        MembreStructure.objects.create(beneficiaire=principal, structure=commune)
        MembreStructure.objects.create(beneficiaire=doublon, structure=propre)
        Identifiant.objects.create(beneficiaire=doublon, valeur="CI123")
        corps = {"principal": principal.id, "doublon": doublon.id}
        self.assertEqual(self.clients["merl"].post(API + "fusions/", corps, format="json").status_code, 403)
        self.assertEqual(self.clients["direction"].post(API + "fusions/", {**corps, "doublon": principal.id}, format="json").status_code, 400)
        for mal_forme in ({**corps, "principal": "abc"}, [corps]):  # numéro ou corps mal formé : 400, pas 500
            self.assertEqual(self.clients["direction"].post(API + "fusions/", mal_forme, format="json").status_code, 400, mal_forme)
        self.assertEqual(self.clients["direction"].get(API + "envois/?abonnement=abc").status_code, 400)
        reponse = self.clients["direction"].post(API + "fusions/", corps, format="json")
        self.assertEqual(reponse.status_code, 201, reponse.data)
        principal.refresh_from_db()
        self.assertFalse(Beneficiaire.objects.filter(pk=doublon.id).exists())
        self.assertEqual((principal.email, principal.localite), ("awa@exemple.ci", "Bouaké"))
        self.assertEqual(sorted(principal.structures.values_list("nom", flat=True)), ["Coop", "Start"])
        self.assertEqual(list(principal.identifiants.values_list("valeur", flat=True)), ["CI123"])
        fusion = Fusion.objects.get()
        self.assertEqual((fusion.doublon["id"], fusion.par), (str(doublon.id), self.comptes["direction"]))

    def test_fusion_refusee_quand_une_ligne_du_doublon_heurte_une_unicite(self):
        principal = self.beneficiaire("Kouassi", "0700000001")
        doublon = self.beneficiaire("Kouassi", "0700000001", "awa@exemple.ci")
        cohorte = Cohorte.objects.create(programme=self.projet.programme, nom="Cohorte 2026", date_debut=date(2026, 1, 1))
        Inscription.objects.create(beneficiaire=principal, cohorte=cohorte)  # en attente
        validee = Inscription.objects.create(beneficiaire=doublon, cohorte=cohorte, statut="validee")
        reponse = self.clients["direction"].post(API + "fusions/", {"principal": principal.id, "doublon": doublon.id}, format="json")
        self.assertEqual(reponse.status_code, 400)
        self.assertIn("Cohorte 2026", reponse.data["detail"])  # la ligne en cause est nommée
        principal.refresh_from_db()
        validee.refresh_from_db()
        self.assertEqual((validee.beneficiaire_id, validee.statut, principal.email), (doublon.id, "validee", ""))  # rien n'a changé
        self.assertFalse(Fusion.objects.exists())

    def test_consentement_trace(self):
        b = self.beneficiaire("Kouassi", "0700000001")
        self.clients["direction"].post(API + f"registre/{b.id}/consentement/", {"accorde": True, "source": "papier"}, format="json")
        self.clients["direction"].post(API + f"registre/{b.id}/consentement/", {"accorde": False, "source": "oral"}, format="json")
        fiche = self.clients["direction"].get(API + f"registre/{b.id}/").data
        self.assertFalse(fiche["consentement"])
        self.assertEqual([(c["accorde"], c["source"]) for c in fiche["consentements"]], [(False, "oral"), (True, "papier")])
        self.assertEqual(fiche["consentements"][0]["saisi_par_nom"], "direction")


class PortailTests(Base):

    def test_compte_du_portail_cloisonne(self):
        membre = Membre.objects.create(nom="Kouassi", prenom="Awa", statut="actif", numero="M-001", date_adhesion=date(2025, 1, 10))
        autre = Membre.objects.create(nom="Yao", statut="actif", numero="M-002")
        Paiement.objects.create(membre=membre, annee=2026, montant=10_000, date=date(2026, 2, 1))
        Paiement.objects.create(membre=autre, annee=2026, montant=30_000, date=date(2026, 2, 1))
        client = self.compte_portail("membre", membre)
        espace = client.get(API + "espace/").data
        self.assertEqual((espace["fiche"]["Numéro de membre"], [p["montant"] for p in espace["paiements"]]), ("M-001", [10_000]))
        self.assertEqual(espace["cotisation"]["reste"], 20_000)
        # Rôle « terrain » inscrit sur le compte, mais rien d'autre que son espace n'est ouvert
        for adresse in ("/api/beneficiaires/", "/api/membres/membres/", API + "applications/", "/api/notifications/"):
            self.assertEqual(client.get(adresse).status_code, 403, adresse)
        self.assertFalse(par_role("terrain").filter(compte_portail__isnull=False).exists())  # hors des notifications d'équipe
        self.assertEqual(self.clients["direction"].get(API + "espace/").status_code, 403)
        doublon = self.clients["direction"].post(API + "comptes/", {"espace": "membre", "fiche": membre.pk, "identifiant": "autre",
                                                                    "mot_de_passe": "Portail-2026!"}, format="json")
        self.assertEqual(doublon.status_code, 400)
        compte = ComptePortail.objects.get()
        for corps in ({"actif": "peut-être"}, ["actif"], {}):  # mal formé : 400, et le compte reste ouvert
            self.assertEqual(self.clients["direction"].patch(API + f"comptes/{compte.id}/", corps, format="json").status_code, 400, corps)
        self.assertEqual(client.get(API + "espace/").status_code, 200)
        self.clients["direction"].patch(API + f"comptes/{compte.id}/", {"actif": False}, format="json")
        self.assertEqual(client.get(API + "espace/").status_code, 401)  # compte fermé

    def test_espace_bailleur_limite_a_ses_projets(self):
        partenaire = Partenaire.objects.create(nom="Fondation Alpha", categorie="financier")
        Convention.objects.create(partenaire=partenaire, objet="Appui", projet=self.projet, statut="signee", montant=5_000_000)
        Convention.objects.create(partenaire=partenaire, objet="Brouillon", projet=self.autre)  # brouillon : invisible
        espace = self.compte_portail("partenaire", partenaire).get(API + "espace/").data
        self.assertEqual([p["intitule"] for p in espace["projets"]], ["Projet A"])
        self.assertEqual([c["objet"] for c in espace["conventions"]], ["Appui"])


class PaiementsTests(Base):

    def setUp(self):
        super().setUp()
        compte = Compte.objects.create(numero="521200", intitule="Orange Money", classe=5, imputable=True)
        self.portefeuille = CompteTresorerie.objects.create(libelle="Portefeuille Mobile Money", type="mobile", compte=compte)

    def payer(self, client, montant, **champs):
        return client.post(API + "espace/paiements/", {"operateur": "orange", "telephone": "07 00 00 00 01", "montant": montant, **champs},
                           format="json")

    def test_cotisation_soldee_par_paiement_simule(self):
        membre = Membre.objects.create(nom="Kouassi", statut="actif", numero="M-001", date_adhesion=date(2025, 1, 10))
        client = self.compte_portail("membre", membre)
        self.assertIn("30000 FCFA", self.payer(client, 40_000).data["detail"])  # au-delà du reste dû
        intention = self.payer(client, 30_000)
        self.assertEqual(intention.status_code, 201, intention.data)
        self.assertTrue(intention.data["reference"].startswith("PL-"))
        self.assertEqual(intention.data["statut"], "en_attente")
        with override_settings(PAIEMENT_SIMULE=False):  # production : le titulaire ne se confirme pas lui-même
            self.assertEqual(client.post(API + f"espace/paiements/{intention.data['id']}/simuler/").status_code, 403)
        retour = client.post(API + f"espace/paiements/{intention.data['id']}/simuler/", {"reussi": True}, format="json")
        self.assertEqual(retour.data["statut"], "confirme")
        paiement = Paiement.objects.get(membre=membre)
        self.assertEqual((paiement.montant, paiement.mode, paiement.reference), (30_000, "mobile_money", retour.data["reference_operateur"]))
        self.assertEqual(client.get(API + "espace/").data["cotisation"]["reste"], 0)
        ligne = LigneReleve.objects.get()
        self.assertEqual((ligne.compte_tresorerie, ligne.montant), (self.portefeuille, 30_000))
        self.assertTrue(Notification.objects.filter(destinataire=self.comptes["finances"]).exists())
        self.assertEqual(client.post(API + f"espace/paiements/{intention.data['id']}/simuler/").status_code, 400)  # déjà confirmé
        self.assertEqual(self.payer(client, 100).status_code, 400)  # cotisation soldée
        self.assertEqual(self.clients["finances"].get(API + "paiements/").data["results"][0]["suite"]["releve"], "Portefeuille Mobile Money")

    def test_don_en_ligne_et_controle_ethique(self):
        donateur = Donateur.objects.create(nom="Diallo", prenom="Fatou")
        client = self.compte_portail("donateur", donateur)
        petit = self.payer(client, 50_000, projet=self.projet.id).data
        client.post(API + f"espace/paiements/{petit['id']}/simuler/")
        grand = self.payer(client, 2_000_000).data
        client.post(API + f"espace/paiements/{grand['id']}/simuler/")
        dons = {d.montant: d for d in Don.objects.all()}
        self.assertEqual((dons[50_000].statut, dons[50_000].projet, dons[50_000].recette.montant), ("valide", self.projet, 50_000))
        self.assertEqual((dons[2_000_000].statut, dons[2_000_000].recette), ("a_verifier", None))  # au-dessus du seuil : la Direction contrôle
        self.assertEqual(self.payer(client, 1_000, projet=self.autre.id).status_code, 400)  # projet pas encore lancé
        self.assertEqual(self.payer(client, regles.PLAFOND + 1).status_code, 400)  # plafond d'un paiement
        echec = self.payer(client, 5_000).data
        self.assertEqual(client.post(API + f"espace/paiements/{echec['id']}/simuler/", {"reussi": "non"}, format="json").status_code, 400)
        self.assertEqual(client.post(API + f"espace/paiements/{echec['id']}/simuler/", ["reussi"], format="json").status_code, 400)
        self.assertEqual(client.post(API + f"espace/paiements/{echec['id']}/simuler/", {"reussi": False}, format="json").data["statut"], "echoue")
        self.assertEqual(Don.objects.count(), 2)

    def test_benevole_ne_paie_pas_en_ligne(self):
        client = self.compte_portail("benevole", Benevole.objects.create(nom="Koné"))
        self.assertEqual(self.payer(client, 5_000).status_code, 400)


class ImportExportTests(Base):

    def test_import_csv_avec_doublons_et_rapport(self):
        existant = self.beneficiaire("Existant", "0700000001")
        csv = ("nom;prenom;genre;telephone;email;localite;identifiant;consentement\n"
               "Koné;Aïcha;femme;0500000001;aicha@exemple.ci;Bouaké;CI-77;oui\n"
               "Yao;Paul;homme;+225 07 00 00 00 01;;;;\n"
               "Koné;Aïcha;femme;0100000009;AICHA@exemple.ci;;;\n"
               "Traoré;Moussa;inconnu;0100000010;;;;\n")
        reponse = self.clients["direction"].post(API + "import/beneficiaires/", {"fichier": SimpleUploadedFile("b.csv", csv.encode("cp1252"))})
        self.assertEqual(reponse.status_code, 200, reponse.data)
        self.assertEqual(reponse.data["crees"], 1)
        self.assertEqual([(d["ligne"], d["motif"]) for d in reponse.data["doublons"]],
                         [(3, f"Doublon de la fiche n° {existant.id}."), (4, "Doublon de la ligne 2.")])
        self.assertEqual([e["ligne"] for e in reponse.data["erreurs"]], [5])
        cree = Beneficiaire.objects.get(telephone="0500000001")
        self.assertEqual((cree.prenom, cree.identifiants.get().valeur, cree.consentements.get().source), ("Aïcha", "CI-77", "import"))
        mauvais = self.clients["direction"].post(API + "import/beneficiaires/", {"fichier": SimpleUploadedFile("x.csv", b"a;b\n1;2\n")})
        self.assertEqual(mauvais.status_code, 400)

    def test_export_csv_et_json(self):
        self.beneficiaire("Kouassi", "0700000001")
        self.beneficiaire('=HYPERLINK("http://x.ci")', "+225 0700000002", quartier="@SOMME(A1)")
        reponse = self.clients["direction"].get(API + "export/beneficiaires/csv/")
        contenu = reponse.content.decode("utf-8")
        self.assertTrue(contenu.startswith("﻿id;nom;prenom"))
        self.assertIn("Kouassi", contenu)
        for cellule in ('"\'=HYPERLINK(""http://x.ci"")"', "'+225 0700000002", "'@SOMME(A1)"):  # gardées en texte par Excel
            self.assertIn(cellule, contenu)
        projets = json.loads(self.clients["direction"].get(API + "export/projets/json/").content)
        self.assertEqual([(p["intitule"], p["programme_nom"]) for p in projets], [("Projet A", "Going Beyond"), ("Projet B", "Going Beyond")])
        self.assertEqual(self.clients["merl"].get(API + "export/dons/csv/").status_code, 403)
        self.assertEqual(self.clients["direction"].get(API + "export/inconnu/csv/").status_code, 404)

    def test_regles_de_cles(self):
        self.assertEqual(regles.cles("+225 07-00-00-00-01", " A@B.ci ", ["ci 12 3", ""]),
                         [("telephone", "0700000001"), ("email", "a@b.ci"), ("identifiant", "CI123")])
        self.assertEqual(regles.cles("123", "", []), [])
