from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase

from apps.beneficiaires.models import Beneficiaire
from apps.comptabilite.models import Ecriture, LigneEcriture
from apps.decaissements import regles
from apps.decaissements.models import BonCommande, Decision, Facture, FicheDepense, Paiement, Reception, Requisition
from apps.users.models import Utilisateur


class DonneesDemoTests(TestCase):
    """La commande de démonstration reconstruit un jeu complet, et refuse d'empiler deux jeux."""

    def test_le_jeu_est_complet_et_coherent(self):
        call_command("donnees_demo", verbosity=0)

        self.assertTrue(Utilisateur.objects.get(username="admin").is_superuser)
        self.assertTrue(Utilisateur.objects.get(username="finance").check_password("impactlab2026"))
        self.assertEqual(Beneficiaire.objects.count(), 60)
        self.assertEqual(Requisition.objects.count(), 29)
        self.assertEqual(Ecriture.objects.count(), 48)
        self.assertEqual(LigneEcriture.objects.count(), 96)

        # Chaque étape franchie possède les objets du circuit : bon, réception, facture, paiement
        for statut, objets in [
            (Requisition.Statut.COMMANDEE, (BonCommande,)),
            (Requisition.Statut.RECUE, (BonCommande, Reception)),
            (Requisition.Statut.FACTUREE, (BonCommande, Reception, Facture)),
            (Requisition.Statut.PAYEE, (BonCommande, Reception, Facture, Paiement)),
        ]:
            for requisition in Requisition.objects.filter(statut=statut):
                for modele in objets:
                    self.assertTrue(
                        modele.objects.filter(requisition=requisition).exists(),
                        f"{requisition.reference} ({statut}) sans {modele.__name__}",
                    )

    def test_les_dates_du_circuit_et_la_caisse_sont_coherentes(self):
        """Un paiement ne précède jamais sa demande, et la caisse reste approvisionnée."""
        call_command("donnees_demo", verbosity=0)

        paiements = list(Paiement.objects.select_related("requisition"))
        self.assertTrue(paiements)
        for paiement in paiements:
            soumission = paiement.requisition.decisions.get(etape=Decision.Etape.SOUMISSION)
            self.assertLessEqual(soumission.date.date(), paiement.date_execution,
                                 f"{paiement.requisition.reference} payée avant sa demande")
            self.assertGreaterEqual(regles.delai_traitement(paiement), 0)

        solde = regles.solde_caisse()
        self.assertGreaterEqual(solde, regles.FONDS_DE_CAISSE)
        self.assertEqual(regles.alertes_caisse(solde), [])

    def test_une_seconde_execution_exige_reinitialiser(self):
        call_command("donnees_demo", verbosity=0)
        with self.assertRaises(CommandError):
            call_command("donnees_demo", verbosity=0)

        # Une fiche de dépense protège son paiement : la remise à zéro doit la supprimer d'abord.
        payee = Requisition.objects.filter(statut=Requisition.Statut.PAYEE).first()
        FicheDepense.objects.create(requisition=payee, paiement=payee.paiement,
                                    beneficiaire=Utilisateur.objects.get(username="admin"))

        call_command("donnees_demo", "--reinitialiser", verbosity=0)
        self.assertEqual(Requisition.objects.count(), 29)
        self.assertEqual(Beneficiaire.objects.count(), 60)
        self.assertFalse(FicheDepense.objects.exists())
