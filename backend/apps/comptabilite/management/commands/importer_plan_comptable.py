from pathlib import Path

from django.core.management.base import BaseCommand, CommandError

from apps.comptabilite.regles import RegleNonRespectee, importer_plan


class Command(BaseCommand):
    help = "Importe ou met à jour le plan comptable SYCEBNL depuis le classeur Excel transmis par Impact'Lab."

    def add_arguments(self, parser):
        parser.add_argument('fichier')
        parser.add_argument('--auteur', default='commande importer_plan_comptable')

    def handle(self, fichier, auteur, **options):
        chemin = Path(fichier)
        if not chemin.is_file():
            raise CommandError(f"Fichier introuvable : {chemin}")
        try:
            trace = importer_plan(chemin.read_bytes(), chemin.name, auteur)
        except RegleNonRespectee as erreur:
            raise CommandError(str(erreur))
        self.stdout.write(self.style.SUCCESS(f"{trace.nb_comptes} comptes importés (SHA-256 {trace.empreinte[:12]}…)."))
        self.stdout.write(trace.rapport)
