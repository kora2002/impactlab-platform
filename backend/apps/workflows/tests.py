from datetime import date, timedelta
from importlib import import_module
from unittest.mock import patch

from django.apps import apps
from django.core.exceptions import PermissionDenied
from django.db import DatabaseError
from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from apps.notifications.models import Notification
from apps.users.models import Utilisateur

from . import regles
from .admin import JournalAdmin
from .models import Circuit, Delegation, Demande, Etape, Journal, Modele, Note, Procedure, Validation

API = "/api/workflows/"
AUJ = date.today()
J = timedelta


@override_settings(PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"])
class WorkflowsTests(TestCase):
    """La bibliothèque livrée par la migration 0002 est présente dans chaque test."""

    def setUp(self):
        self.comptes = {n: Utilisateur.objects.create(username=n, role=r) for n, r in
                        (("direction", "direction"), ("raf", "finances"), ("responsable", "responsable"),
                         ("terrain", "terrain"), ("terrain2", "terrain"))}
        self.client = APIClient()
        self.connecter("terrain")
        # Circuit du moteur : RAF, puis Direction au-delà de 100 000 FCFA
        self.circuit = Circuit.objects.create(code="achat-test", libelle="Achat de test", procedure="achat-test")
        Etape.objects.create(circuit=self.circuit, ordre=1, libelle="Contrôle du RAF", role="finances", delai=2)
        Etape.objects.create(circuit=self.circuit, ordre=2, libelle="Approbation DE", role="direction", seuil=100_000)
        self.v1 = Procedure.objects.create(code="achat-test", titre="Achats", date_effet=date(2026, 1, 1))

    def connecter(self, nom):
        self.client.force_authenticate(self.comptes[nom])

    def demander(self, montant=50_000, nom="terrain"):
        self.connecter(nom)
        return self.client.post(f"{API}demandes/", {"circuit": self.circuit.id, "objet": "Fournitures", "montant": montant},
                                format="json", HTTP_USER_AGENT="Navigateur de test")

    def decider(self, nom, demande_id, decision="approuver", **donnees):
        self.connecter(nom)
        if "etape" not in donnees:  # l'étape en cours, comme l'envoie l'écran
            donnees["etape"] = getattr(regles.en_cours(Demande.objects.get(pk=demande_id)), "ordre", 1)
        return self.client.post(f"{API}demandes/{demande_id}/{decision}/", donnees, format="json")

    def test_bibliotheque_livree(self):
        moteur = set(Circuit.objects.filter(module="").exclude(pk=self.circuit.pk).values_list("code", flat=True))
        self.assertEqual(moteur, {"paie", "recrutement", "revision", "rapport_mensuel"})
        self.assertEqual(Circuit.objects.exclude(module="").count(), 16)
        da = Circuit.objects.get(code="da")
        self.assertEqual(da.lien, "/finances/requisitions")
        r = self.client.post(f"{API}demandes/", {"circuit": da.id, "objet": "Ordinateur", "montant": 10}, format="json")
        self.assertEqual(r.status_code, 400)
        self.assertIn("Finances › Réquisitions", str(r.data))
        r = self.client.get(f"{API}aide/da/")
        self.assertEqual((r.data["titre"], r.data["statut"]), ("Demande d'achat", "en_vigueur"))
        self.assertEqual(self.client.get(f"{API}aide/inconnue/").status_code, 404)

    def test_etapes_selon_le_montant_et_circuit_complet(self):
        petite = self.demander(50_000).data
        self.assertEqual([v["libelle"] for v in petite["validations"]], ["Contrôle du RAF"])
        self.assertEqual(petite["procedure"], self.v1.id)
        grande = self.demander(150_000).data
        self.assertEqual(len(grande["validations"]), 2)
        self.assertTrue(Notification.objects.filter(destinataire=self.comptes["raf"], titre__contains=grande["reference"]).exists())
        r = self.decider("raf", grande["id"])
        self.assertEqual((r.data["statut"], r.data["etape"]["libelle"]), ("en_cours", "Approbation DE"))
        r = self.decider("direction", grande["id"])
        self.assertEqual(r.data["statut"], "approuvee")
        self.assertTrue(all(len(v["empreinte"]) == 64 and v["signature_intacte"] for v in r.data["validations"]))
        # Le contenu validé change après coup : la signature ne correspond plus
        Demande.objects.filter(pk=grande["id"]).update(montant=1)
        self.assertFalse(regles.signature_intacte(Validation.objects.filter(demande_id=grande["id"]).first()))

    def test_refus_attendus(self):
        d = self.demander(150_000).data
        self.assertEqual(self.decider("responsable", d["id"]).status_code, 404)   # hors de son rôle, la demande ne lui est pas visible
        self.connecter("raf")
        mienne = self.client.post(f"{API}demandes/", {"circuit": self.circuit.id, "objet": "Mien", "montant": 10}, format="json").data
        self.assertEqual(self.decider("raf", mienne["id"]).status_code, 403)     # le demandeur ne valide pas sa demande
        self.assertEqual(self.decider("raf", d["id"], "rejeter").status_code, 400)  # motif obligatoire
        r = self.decider("raf", d["id"], "rejeter", commentaire="Devis manquant")
        self.assertEqual((r.data["statut"], r.data["validations"][1]["decision"]), ("rejetee", "attente"))
        self.assertTrue(r.data["validations"][0]["signature_intacte"])
        self.assertEqual(self.decider("direction", d["id"]).status_code, 400)  # demande close
        self.assertTrue(Notification.objects.filter(destinataire=self.comptes["terrain"], message="Devis manquant").exists())

    def test_delegation_et_interim(self):
        d = self.demander().data
        delegation = Delegation.objects.create(titulaire=self.comptes["raf"], remplacant=self.comptes["terrain2"],
                                               debut=AUJ - J(days=1), fin=AUJ + J(days=5), nature="interim")
        r = self.decider("terrain2", d["id"])
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.data["validations"][0]["pour_compte_de_nom"], "raf")
        delegation.fin = AUJ - J(days=1)
        delegation.save()
        autre = self.demander().data
        self.assertEqual(self.decider("terrain2", autre["id"]).status_code, 404)  # délégation échue : plus rien à traiter
        self.connecter("direction")
        r = self.client.post(f"{API}delegations/", {"titulaire": self.comptes["raf"].id, "remplacant": self.comptes["raf"].id,
                                                   "debut": AUJ, "fin": AUJ}, format="json")
        self.assertEqual(r.status_code, 400)
        self.connecter("raf")
        r = self.client.post(f"{API}delegations/", {"titulaire": self.comptes["raf"].id, "remplacant": self.comptes["terrain"].id,
                                                   "debut": AUJ, "fin": AUJ}, format="json")
        self.assertEqual(r.status_code, 403)  # la Direction désigne les remplaçants

    def test_retard_et_escalade(self):
        d = self.demander().data
        self.assertEqual(self.decider("direction", d["id"]).status_code, 403)  # dans les délais, l'étape reste au RAF
        Validation.objects.filter(demande_id=d["id"]).update(debut=timezone.now() - J(days=10))
        v = Validation.objects.get(demande_id=d["id"])
        self.assertTrue(regles.en_retard(v))
        self.assertEqual(regles.escalader(), 1)
        self.assertEqual(regles.escalader(), 0)  # une seule fois
        self.assertTrue(Notification.objects.filter(destinataire=self.comptes["direction"], titre__contains="en retard").exists())
        self.connecter("direction")
        indicateurs = {i["circuit"]: i for i in self.client.get(f"{API}indicateurs/").data}
        self.assertEqual(indicateurs[self.circuit.id]["bloquees"], 1)
        self.assertEqual(self.decider("direction", d["id"]).data["statut"], "approuvee")  # escalade : la Direction tranche
        i = {i["circuit"]: i for i in self.client.get(f"{API}indicateurs/").data}[self.circuit.id]
        self.assertEqual((i["demandes"], i["bloquees"], i["rejets"], i["delai_moyen"]), (1, 0, 0, 0.0))
        self.connecter("responsable")
        self.assertEqual(self.client.get(f"{API}indicateurs/").status_code, 403)

    def test_versions_du_manuel(self):
        ancienne = self.demander().data
        self.connecter("direction")
        version = {"code": "achat-test", "titre": "Achats révisés", "date_effet": AUJ}
        self.assertEqual(self.client.post(f"{API}procedures/", version, format="json").status_code, 400)  # note exigée
        note = Note.objects.create(numero="N°004/2026/PCA", auteur="pca", objet="Seuils d'achat", date=AUJ)
        r = self.client.post(f"{API}procedures/", {**version, "note": note.id, "date_effet": date(2025, 12, 1)}, format="json")
        self.assertEqual(r.status_code, 400)  # ne peut précéder la version en vigueur
        r = self.client.post(f"{API}procedures/", {**version, "note": note.id}, format="json")
        self.assertEqual((r.status_code, r.data.get("version")), (201, 2), r.data)
        self.assertEqual(self.client.patch(f"{API}procedures/{r.data['id']}/", {"titre": "x"}, format="json").status_code, 405)
        self.assertEqual(self.client.delete(f"{API}procedures/{self.v1.id}/").status_code, 405)
        statuts = {p["version"]: p["statut"] for p in self.client.get(f"{API}procedures/", {"code": "achat-test"}).data}
        self.assertEqual(statuts, {1: "remplacee", 2: "en_vigueur"})
        nouvelle = self.demander().data
        self.assertEqual((Demande.objects.get(pk=ancienne["id"]).procedure_id, nouvelle["procedure"]), (self.v1.id, r.data["id"]))
        self.connecter("raf")
        self.assertEqual(self.client.post(f"{API}procedures/", {**version, "code": "neuve"}, format="json").status_code, 403)

    def test_journal_audit(self):
        d = self.demander().data
        ligne = Journal.objects.get(chemin=f"{API}demandes/")
        self.assertEqual((ligne.compte_nom, ligne.methode, ligne.statut, ligne.ip, ligne.navigateur),
                         ("terrain", "POST", 201, "127.0.0.1", "Navigateur de test"))
        self.assertEqual((ligne.objet, ligne.apres["reference"]), (f"demande {d['id']}", d["reference"]))
        self.connecter("direction")
        self.client.patch(f"{API}etapes/{self.circuit.etapes.first().id}/", {"delai": 5}, format="json")
        ligne = Journal.objects.filter(chemin__startswith=f"{API}etapes/").get()
        self.assertEqual((ligne.avant["delai"], ligne.apres["delai"]), (2, 5))
        # Écriture d'un autre module : journalisée aussi, sans valeurs avant / après
        self.client.patch("/api/users/profil/", {"telephone": "0102030405"}, format="json")
        self.assertTrue(Journal.objects.filter(chemin="/api/users/profil/", methode="PATCH", avant__isnull=True).exists())
        with self.assertRaises(PermissionDenied):
            ligne.save()
        with self.assertRaises(PermissionDenied):
            ligne.delete()
        with self.assertRaises(PermissionDenied):
            Journal.objects.filter(pk=ligne.pk).update(statut=200)  # requête de masse
        with self.assertRaises(PermissionDenied):
            Journal.objects.all().delete()
        self.assertEqual(self.client.get(f"{API}journal/", {"compte": "terrain"}).data["count"], 1)
        self.assertEqual(self.client.post(f"{API}journal/", {}).status_code, 403)  # aucune écriture, même pour la Direction
        admin = JournalAdmin(Journal, None)
        self.assertFalse(admin.has_change_permission(None) or admin.has_delete_permission(None) or admin.has_add_permission(None))
        self.connecter("raf")
        self.assertEqual(self.client.get(f"{API}journal/").status_code, 403)

    def test_modele_pre_rempli(self):
        d = self.demander(150_000).data
        self.decider("raf", d["id"])
        modele = Circuit.objects.get(code="paie")  # le modèle de fiche est relié aux circuits du moteur
        fiche = Procedure.objects.get(code=modele.code).modeles.get()
        self.connecter("terrain")
        r = self.client.get(f"{API}modeles/{fiche.id}/", {"demande": d["id"]})
        self.assertIn("signataire_1", r.data["champs"])
        self.assertEqual((r.data["valeurs"]["reference"], r.data["valeurs"]["montant"]), (d["reference"], "150 000 FCFA"))
        self.assertTrue(r.data["valeurs"]["signataire_1"].startswith("raf, le "))
        self.connecter("terrain2")
        self.assertEqual(self.client.get(f"{API}modeles/{fiche.id}/", {"demande": d["id"]}).status_code, 404)  # demande d'un autre
        self.assertEqual(self.client.post(f"{API}modeles/", {"code": "x", "titre": "X", "corps": "{{a}}"}, format="json").status_code, 403)

    def test_etape_visee_et_une_signature_par_personne(self):
        """N° 7 : un second clic vise une étape déjà décidée ; une personne, ou son remplaçant, ne signe qu'une étape."""
        Etape.objects.filter(circuit=self.circuit, ordre=2).update(role="finances")
        self.comptes["raf2"] = Utilisateur.objects.create(username="raf2", role="finances")
        d = self.demander(150_000).data
        self.assertEqual(self.decider("raf", d["id"], etape=1).status_code, 200)
        self.assertEqual(self.decider("raf", d["id"], etape=1).status_code, 400)  # double clic
        self.assertEqual(self.decider("raf", d["id"], etape="abc").status_code, 400)
        self.assertEqual(self.decider("raf", d["id"], etape=2).status_code, 403)  # a déjà signé l'étape 1
        Delegation.objects.create(titulaire=self.comptes["raf"], remplacant=self.comptes["terrain2"], debut=AUJ, fin=AUJ)
        self.assertEqual(self.decider("terrain2", d["id"], etape=2).status_code, 403)  # pour le compte du même RAF
        self.assertFalse(self.client.get(f"{API}demandes/{d['id']}/").data["peut_decider"])
        self.assertEqual(self.decider("raf2", d["id"], etape=2).data["statut"], "approuvee")

    def test_panne_du_journal_sans_effet_sur_la_reponse(self):
        """N° 8 : l'écriture métier est faite ; une panne du journal est consignée sans changer la réponse."""
        with patch.object(Journal.objects, "create", side_effect=DatabaseError("panne")), \
                self.assertLogs("apps.workflows.journal", "ERROR"):
            r = self.demander()
        self.assertEqual(r.status_code, 201)
        self.assertTrue(Demande.objects.filter(pk=r.data["id"]).exists())

    def test_empreinte_couvre_statut_et_nombre_d_etapes(self):
        """N° 9 : statut forcé, étape retirée ou empreinte vidée rendent la décision « altérée »."""
        d = self.demander(150_000).data
        self.decider("raf", d["id"])
        premiere = lambda: Validation.objects.get(demande_id=d["id"], ordre=1)  # noqa: E731
        self.assertTrue(regles.signature_intacte(premiere()))
        Demande.objects.filter(pk=d["id"]).update(statut="approuvee")
        self.assertFalse(regles.signature_intacte(premiere()))
        Demande.objects.filter(pk=d["id"]).update(statut="en_cours")
        Validation.objects.filter(demande_id=d["id"], ordre=2).delete()
        self.assertFalse(regles.signature_intacte(premiere()))
        Validation.objects.filter(demande_id=d["id"]).update(empreinte="")
        self.assertFalse(regles.signature_intacte(premiere()))

    def test_remplacant_du_demandeur_sans_droit(self):
        """N° 10 : la délégation du demandeur ne donne aucun droit sur sa propre demande."""
        Delegation.objects.create(titulaire=self.comptes["raf"], remplacant=self.comptes["terrain2"], debut=AUJ, fin=AUJ)
        d = self.demander(nom="raf").data
        self.assertEqual(self.decider("terrain2", d["id"]).status_code, 403)

    def test_code_du_circuit_fige(self):
        """N° 11 : le code entre dans les signatures, il ne change plus après la création."""
        self.connecter("direction")
        r = self.client.patch(f"{API}circuits/{self.circuit.id}/", {"code": "autre"}, format="json")
        self.assertEqual(r.status_code, 400)
        self.assertEqual(Circuit.objects.get(pk=self.circuit.pk).code, "achat-test")
        r = self.client.patch(f"{API}circuits/{self.circuit.id}/", {"code": "achat-test", "actif": False}, format="json")
        self.assertEqual(r.status_code, 200)

    def test_entrees_mal_formees(self):
        """N° 12 et commentaire qui n'est pas du texte : 400, pas 500."""
        d = self.demander().data
        self.assertEqual(self.decider("raf", d["id"], commentaire=["x"]).status_code, 400)
        modele = Modele.objects.first()
        self.assertEqual(self.client.get(f"{API}modeles/{modele.id}/", {"demande": "abc"}).status_code, 400)
        self.connecter("direction")
        self.assertEqual(self.client.get(f"{API}journal/", {"du": "2026-13-45"}).status_code, 400)
        self.assertEqual(self.client.get(f"{API}journal/", {"au": "abc"}).status_code, 400)

    def test_role_d_escalade_voit_et_tranche(self):
        Etape.objects.filter(circuit=self.circuit, ordre=1).update(role_escalade="responsable")
        d = self.demander().data
        Validation.objects.filter(demande_id=d["id"]).update(debut=timezone.now() - J(days=10))
        r = self.decider("responsable", d["id"])
        self.assertEqual((r.status_code, r.data.get("statut")), (200, "approuvee"))

    def test_annulation_de_la_bibliotheque_garde_le_reste(self):
        import_module("apps.workflows.migrations.0002_bibliotheque").retirer(apps, None)
        self.assertEqual(list(Circuit.objects.values_list("code", flat=True)), ["achat-test"])
        self.assertEqual(list(Procedure.objects.values_list("code", flat=True)), ["achat-test"])
        self.assertFalse(Modele.objects.exists())
