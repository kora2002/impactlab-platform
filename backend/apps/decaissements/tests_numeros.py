from datetime import date

from django.test import TestCase

from apps.ethique.models import Alerte

from .models import numero_suivant


class NumeroSuivantTests(TestCase):

    def test_au_dela_de_999_l_ordre_reste_numerique(self):
        debut = f"AL-{date.today().year}-"
        for rang in ("998", "999", "1000"):
            Alerte.objects.create(numero=debut + rang, code_hache="x", categorie="autre", faits="Faits")
        self.assertEqual(numero_suivant(Alerte, "numero", "AL"), debut + "1001")  # le tri texte redonnait 1000

    def test_premier_numero_de_l_annee(self):
        self.assertEqual(numero_suivant(Alerte, "numero", "AL"), f"AL-{date.today().year}-001")
