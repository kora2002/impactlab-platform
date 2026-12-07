from datetime import date, timedelta

from django.test import TestCase
from rest_framework.test import APIClient

from apps.financements.models import Bailleur, Financement
from apps.opportunites.models import Opportunite
from apps.programmes.models import Programme
from apps.users.models import Utilisateur

from . import calculs
from .models import Convention, Evaluation, Obligation, Partenaire, Tranche

API = "/api/partenariats/"
AUJ = date.today()
J = timedelta


class PartenariatsTests(TestCase):
    """Seuil de la deuxième signature par défaut : 25 000 000 FCFA."""

    def setUp(self):
        self.comptes = {n: Utilisateur.objects.create(username=n, role=r) for n, r in
                        (("direction", "direction"), ("pca", "direction"), ("responsable", "responsable"),
                         ("finances", "finances"), ("merl", "merl"), ("terrain", "terrain"))}
        self.client = APIClient()
        self.connecter("responsable")

    def connecter(self, nom):
        self.client.force_authenticate(self.comptes[nom])

    def partenaire(self, etape="formalisation", **autres):
        p = Partenaire.objects.create(**{"nom": "ONG Locale", "categorie": "associatif", "etape": etape, **autres})
        calculs.initialiser(p)
        return p

    def convention(self, partenaire=None, montant=10_000_000, statut="brouillon", **autres):
        return Convention.objects.create(partenaire=partenaire or self.partenaire(), objet="Appui aux jeunes", montant=montant,
                                         date_debut=AUJ, date_fin=AUJ + J(days=365), statut=statut, **autres)

    def agir(self, nom, convention, action, **donnees):
        self.connecter(nom)
        return self.client.post(f"{API}conventions/{convention.id}/{action}/", donnees, format="json")

    def test_reference_et_initialisation(self):
        r = self.client.post(f"{API}partenaires/", {"nom": "Université Test", "categorie": "academique"}, format="json")
        self.assertEqual(r.status_code, 201)
        self.assertEqual((r.data["etape"], len(r.data["verifications"]), len(r.data["capacites"])), ("identification", 4, 6))
        r = self.client.post(f"{API}conventions/", {"partenaire": r.data["id"], "objet": "Stages", "type": "protocole"}, format="json")
        self.assertEqual(r.status_code, 201)
        self.assertEqual(r.data["reference"], f"CONV-{AUJ.year}-001")

    def test_cycle_de_vie(self):
        p = self.partenaire("identification")
        avancer = lambda: self.client.post(f"{API}partenaires/{p.id}/avancer/")  # noqa: E731
        self.assertEqual(avancer().data["etape"], "diligence")
        self.assertEqual(avancer().status_code, 400)  # aucune vérification faite
        verifications = list(p.verifications.all())
        for v, resultat in zip(verifications, ("conforme", "conforme", "reserve", "non_conforme")):
            self.client.patch(f"{API}verifications/{v.id}/", {"resultat": resultat}, format="json")
        self.assertEqual(avancer().status_code, 400)  # une vérification non conforme
        self.client.patch(f"{API}verifications/{verifications[3].id}/", {"resultat": "conforme"}, format="json")
        r = avancer()
        self.assertEqual(r.data["etape"], "capacites")
        self.assertIn("Réserve à la diligence", r.data["alertes"][0]["texte"])
        self.assertEqual(avancer().status_code, 400)  # grille non notée
        for c in p.capacites.all():
            self.client.patch(f"{API}capacites/{c.id}/", {"note": 3}, format="json")
        r = avancer()
        self.assertEqual((r.data["etape"], r.data["niveau_risque"]), ("formalisation", "faible"))
        self.assertEqual(avancer().status_code, 400)  # la mise en œuvre vient de la signature
        self.connecter("direction")
        self.assertEqual(self.client.post(f"{API}partenaires/{p.id}/clore/").status_code, 400)  # motif obligatoire
        self.assertEqual(self.client.post(f"{API}partenaires/{p.id}/clore/", {"motif": "Fin"}, format="json").data["etape"], "cloture")
        capacites = p.capacites.all()
        for note, niveau in ((2, "modere"), (1, "eleve")):
            capacites.update(note=note)
            self.assertEqual(calculs.niveau_risque(p.capacites.all()), niveau)

    def test_circuit_et_deuxieme_signature(self):
        trop_tot = self.convention(self.partenaire("diligence"))
        self.assertEqual(self.agir("responsable", trop_tot, "soumettre").status_code, 400)
        c = self.convention(montant=30_000_000)
        self.assertEqual(self.agir("responsable", c, "soumettre").data["statut"], "raf")
        self.assertEqual(self.agir("responsable", c, "viser").status_code, 403)
        self.assertEqual(self.agir("finances", c, "viser").data["statut"], "de")
        self.assertEqual(self.agir("finances", c, "signer").status_code, 403)
        self.assertEqual(self.agir("direction", c, "signer").data["statut"], "pca")  # au-delà du seuil
        self.assertEqual(self.agir("direction", c, "signer").status_code, 400)  # même signataire
        r = self.agir("pca", c, "signer")
        self.assertEqual((r.data["statut"], r.data["date_signature"], len(r.data["visas"])), ("signee", str(AUJ), 4))
        self.assertEqual(Partenaire.objects.get(pk=c.partenaire_id).etape, "mise_en_oeuvre")
        petite = self.convention(statut="de")
        self.assertEqual(self.agir("direction", petite, "signer").data["statut"], "signee")  # sous le seuil, une signature

    def test_renvoi_et_verrouillage(self):
        c = self.convention()
        self.agir("responsable", c, "soumettre")
        self.assertEqual(self.agir("finances", c, "renvoyer").status_code, 400)  # motif obligatoire
        self.agir("responsable", c, "soumettre")  # déjà chez le RAF : refusé
        r = self.agir("finances", c, "renvoyer", commentaire="Budget à revoir")
        self.assertEqual((r.data["statut"], r.data["visas"][-1]["decision"]), ("brouillon", "Renvoyée"))
        self.agir("responsable", c, "soumettre")
        self.assertEqual(self.client.patch(f"{API}conventions/{c.id}/", {"objet": "Autre"}, format="json").status_code, 400)
        self.assertEqual(self.client.delete(f"{API}conventions/{c.id}/").status_code, 400)

    def test_avenant(self):
        c = self.convention(statut="signee")
        donnees = {"convention": c.id, "objet": "Prolongation", "date": str(AUJ), "date_fin": str(AUJ + J(days=500)), "montant": 12_000_000}
        self.assertEqual(self.client.post(f"{API}avenants/", donnees, format="json").status_code, 403)
        self.connecter("direction")
        self.assertEqual(self.client.post(f"{API}avenants/", donnees, format="json").data["numero"], 1)
        c.refresh_from_db()
        self.assertEqual((c.date_fin, c.montant), (AUJ + J(days=500), 12_000_000))
        brouillon = self.convention()
        self.assertEqual(self.client.post(f"{API}avenants/", {**donnees, "convention": brouillon.id}, format="json").status_code, 400)

    def test_tranches_conditionnees(self):
        c = self.convention(type="sous_subvention", statut="signee")
        rapport = Obligation.objects.create(convention=c, type="rapport_financier", libelle="Rapport T1", echeance=AUJ)
        tranche = lambda montant, **autres: self.client.post(  # noqa: E731
            f"{API}tranches/", {"convention": c.id, "montant": montant, "date_prevue": str(AUJ), **autres}, format="json")
        self.assertEqual(tranche(4_000_000).data["numero"], 1)
        t2 = tranche(6_000_000, condition=rapport.id).data
        self.assertEqual(tranche(1).status_code, 400)  # total au-delà du montant
        self.connecter("finances")
        verser = lambda: self.client.post(f"{API}tranches/{t2['id']}/verser/")  # noqa: E731
        self.assertEqual(verser().status_code, 400)  # rapport non remis
        self.assertEqual(self.client.post(f"{API}obligations/{rapport.id}/verifier/").status_code, 400)
        rapport.faite = True
        rapport.save()
        self.assertEqual(verser().status_code, 400)  # pièces non vérifiées
        self.assertTrue(self.client.post(f"{API}obligations/{rapport.id}/verifier/").data["pieces_verifiees"])
        self.assertEqual(verser().data["statut"], "versee")
        self.connecter("responsable")
        autre = self.convention(statut="signee")
        self.assertEqual(self.client.post(f"{API}tranches/", {"convention": autre.id, "montant": 1, "date_prevue": str(AUJ)},
                                          format="json").status_code, 400)  # pas une sous-subvention

    def test_score_de_sante_et_evaluation(self):
        p = self.partenaire("identification")
        r = self.client.post(f"{API}evaluations/", {"partenaire": p.id, "annee": AUJ.year, "date": str(AUJ), "valeur_ajoutee": 4,
                                                     "relation": 4, "avis_partenaire": 4}, format="json")
        self.assertEqual(r.status_code, 400)  # pas encore en mise en œuvre
        p.etape = "mise_en_oeuvre"
        p.save()
        c = self.convention(p, statut="signee")
        for faite in (True, True, False):
            Obligation.objects.create(convention=c, libelle="Rapport", echeance=AUJ - J(days=10), faite=faite)
        donnees = {"partenaire": p.id, "annee": AUJ.year, "date": str(AUJ), "valeur_ajoutee": 4, "relation": 4, "avis_partenaire": 4}
        self.assertEqual(self.client.post(f"{API}evaluations/", {**donnees, "decision": "clore"}, format="json").status_code, 400)
        self.assertEqual(self.client.post(f"{API}evaluations/", donnees, format="json").status_code, 201)
        sante = self.client.get(f"{API}partenaires/{p.id}/").data["sante"]
        self.assertEqual((sante["score"], sante["niveau"], sante["obligations_tenues"]), (77, "bon", 67))  # (80 × 3 + 67) / 4
        self.client.post(f"{API}evaluations/", {**donnees, "decision": "clore", "commentaire": "Objectifs atteints"}, format="json")
        p.refresh_from_db()
        self.assertEqual((p.etape, p.motif_cloture), ("cloture", "Objectifs atteints"))

    def test_alertes(self):
        p = self.partenaire("mise_en_oeuvre")
        c = self.convention(p, statut="signee", type="sous_subvention", date_signature=AUJ - J(days=400))
        c.date_fin = AUJ + J(days=30)
        c.save()
        Obligation.objects.create(convention=c, libelle="Rapport annuel", echeance=AUJ - J(days=1))
        prochain = Obligation.objects.create(convention=c, libelle="Logo sur les supports", type="visibilite", echeance=AUJ + J(days=10))
        Tranche.objects.create(convention=c, montant=1, date_prevue=AUJ, condition=prochain)
        textes = [a["texte"] for a in self.client.get(f"{API}partenaires/").data[0]["alertes"]]
        self.assertEqual(len(textes), 5)
        self.assertIn("Évaluation annuelle à faire", textes)
        self.assertTrue(any("Se termine" in t for t in textes) and any("En retard" in t for t in textes)
                        and any("À rendre" in t for t in textes) and any("Tranche 1 bloquée" in t for t in textes))
        Evaluation.objects.create(partenaire=p, annee=AUJ.year, date=AUJ, valeur_ajoutee=3, relation=3, avis_partenaire=3)
        echeances = self.client.get(f"{API}echeances/").data
        self.assertEqual((len(echeances["obligations"]), echeances["tranches"][0]["bloquee"]), (2, True))

    def test_vue360_par_le_bailleur(self):
        bailleur = Bailleur.objects.create(nom="Fondation Test", type="fondation")
        programme = Programme.objects.create(nom="Going Beyond", type="incubation", date_debut=AUJ)
        Financement.objects.create(programme=programme, bailleur=bailleur, montant_prevu=5_000_000, montant_realise=2_000_000, date_debut=AUJ)
        Opportunite.objects.create(intitule="Appel emploi", bailleur=bailleur, date_limite=AUJ + J(days=30))
        p = self.partenaire("mise_en_oeuvre", bailleur=bailleur, categorie="financier")
        self.convention(p, statut="signee")
        vue = self.client.get(f"{API}partenaires/{p.id}/vue360/").data
        self.assertEqual((vue["montant_conventions"], vue["bailleur"]["total_prevu"], vue["bailleur"]["total_realise"]),
                         (10_000_000, 5_000_000, 2_000_000))
        self.assertEqual(len(vue["bailleur"]["opportunites"]), 1)
        autre = self.client.post(f"{API}partenaires/", {"nom": "Doublon", "categorie": "financier", "bailleur": bailleur.id}, format="json")
        self.assertEqual(autre.status_code, 400)  # un bailleur, un seul partenaire

    def test_droits(self):
        p = self.partenaire()
        self.connecter("merl")
        self.assertEqual(self.client.get(f"{API}partenaires/").status_code, 200)
        self.assertEqual(self.client.post(f"{API}partenaires/", {"nom": "X", "categorie": "media"}, format="json").status_code, 403)
        self.connecter("finances")
        self.assertEqual(self.client.patch(f"{API}partenaires/{p.id}/", {"nom": "Y"}, format="json").status_code, 403)
        self.connecter("terrain")
        self.assertEqual(self.client.get(f"{API}partenaires/").status_code, 403)
        self.connecter("responsable")
        self.assertEqual(self.client.post(f"{API}partenaires/{p.id}/clore/", {"motif": "Fin"}, format="json").status_code, 403)
        self.assertEqual(self.client.put(f"{API}reglage/", {"seuil_pca": 1}, format="json").status_code, 403)
        self.assertEqual(self.agir("responsable", self.convention(p, statut="de"), "signer").status_code, 403)
