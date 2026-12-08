from django.core.management.base import BaseCommand

from apps.workflows.regles import escalader


class Command(BaseCommand):
    help = "Prévient le rôle d'escalade des étapes de circuit en retard (à planifier chaque jour)."

    def handle(self, *args, **options):
        self.stdout.write(f"{escalader()} étape(s) en retard signalée(s).")
