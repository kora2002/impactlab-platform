"""Jeu de données de démonstration d'Impact'Lab, reproductible et cohérent.

    python manage.py donnees_demo                    # base encore vide
    python manage.py donnees_demo --reinitialiser    # efface puis reconstruit

Les comptes créés sont « admin » / « impactlab2026 » (Direction) et « finance » / « impactlab2026 » (Finances).
Chaque réquisition avance avec les objets de son circuit : une offre retenue avant le bon de commande,
une réception avant la facture, une facture avant l'ordre de paiement.
"""

from datetime import date, datetime, time, timedelta
from random import Random

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from apps.beneficiaires.models import Beneficiaire
from apps.comptabilite.models import Compte, Ecriture, Exercice, Journal, LigneEcriture
from apps.decaissements import regles
from apps.decaissements.models import (
    BonCommande, Decision, Facture, FicheDepense, Fournisseur, Imputation, LigneBesoin, LigneBudgetaire,
    MouvementCaisse, Offre, Paiement, Reception, Requisition, Signature,
)
from apps.documents.models import Document
from apps.inscriptions.models import Inscription
from apps.programmes.models import Cohorte, Etape, Programme
from apps.projets.models import Projet
from apps.suivi.models import SuiviInsertion

MOT_DE_PASSE = "impactlab2026"


class Command(BaseCommand):
    help = ("Reconstruit le jeu de démonstration : comptes admin et finance, bénéficiaires, programmes, "
            "inscriptions, documents, suivis, projets avec leur budget, réquisitions avec leur circuit "
            "d'achat et écritures comptables.")

    def add_arguments(self, parser):
        parser.add_argument(
            "--reinitialiser", action="store_true",
            help="Efface le jeu de démonstration déjà présent avant de le reconstruire.",
        )

    def handle(self, *args, reinitialiser, **options):
        with transaction.atomic():
            if reinitialiser:
                self._effacer()
            elif self._present():
                raise CommandError(
                    "Des données de démonstration sont déjà présentes : "
                    "relancez avec --reinitialiser pour les reconstruire."
                )
            self.admin, self.finance = self._comptes()
            programmes = self._programmes()
            beneficiaires = self._beneficiaires()
            self._inscriptions(beneficiaires)
            self._documents(beneficiaires)
            self._suivis(beneficiaires, programmes)
            projets = self._projets(programmes)
            self._comptabilite(projets)
            self._requisitions(projets)
        self._resume(options.get("verbosity", 1))

    # ─── Remise à zéro ───────────────────────────────────────────────────────

    def _effacer(self):
        """Supprime le jeu dans l'ordre des dépendances (une écriture fige sa facture et son paiement)."""
        # Les fiches protègent leur paiement et leur écriture : elles partent d'abord,
        # avec leurs lignes, compléments et retours.
        FicheDepense.objects.all().delete()
        Ecriture.objects.all().delete()  # lignes et ventilations comprises
        MouvementCaisse.objects.all().delete()
        Signature.objects.all().delete()
        Paiement.objects.all().delete()
        Facture.objects.all().delete()
        Reception.objects.all().delete()
        BonCommande.objects.all().delete()
        Offre.objects.all().delete()
        Decision.objects.all().delete()
        Imputation.objects.all().delete()
        LigneBesoin.objects.all().delete()
        Requisition.objects.all().delete()
        SuiviInsertion.objects.all().delete()
        Document.objects.all().delete()
        Inscription.objects.all().delete()
        LigneBudgetaire.objects.all().delete()
        Projet.objects.all().delete()
        Cohorte.objects.all().delete()
        Etape.objects.all().delete()
        Programme.objects.all().delete()
        Beneficiaire.objects.all().delete()

    def _present(self):
        return (Beneficiaire.objects.exists() or Programme.objects.exists()
                or Requisition.objects.exists() or Ecriture.objects.exists())

    # ─── Comptes ─────────────────────────────────────────────────────────────

    def _comptes(self):
        U = get_user_model()
        admin, _ = U.objects.get_or_create(
            username="admin",
            defaults={
                "email": "admin@impactlab.local",
                "first_name": "Direction",
                "last_name": "Impact'Lab",
                "role": U.Role.DIRECTION,
                "is_staff": True,
                "is_superuser": True,
            },
        )
        admin.set_password(MOT_DE_PASSE)
        admin.save()
        finance, _ = U.objects.get_or_create(
            username="finance",
            defaults={
                "email": "finance@impactlab.local",
                "first_name": "Awa",
                "last_name": "Traoré",
                "role": U.Role.FINANCES,
                "is_staff": True,
            },
        )
        finance.set_password(MOT_DE_PASSE)
        finance.save()
        return admin, finance

    # ─── Bénéficiaires, programmes, inscriptions, documents, suivis ──────────

    def _programmes(self):
        programmes = []
        for nom, type_programme in [
            ("Insertion des jeunes", Programme.Type.INSERTION),
            ("Incubateur Impact", Programme.Type.INCUBATION),
            ("Ecole de la deuxieme chance", Programme.Type.EDUCATION),
        ]:
            programme = Programme.objects.create(
                nom=nom,
                type=type_programme,
                description="Programme de demonstration.",
                objectifs="Objectifs de demonstration.",
                date_debut=date(2025, 1, 15),
                statut=Programme.Statut.ACTIF,
                localite="Dakar",
                responsable=self.admin,
            )
            Etape.objects.create(programme=programme, nom="Accueil", ordre=1)
            Etape.objects.create(programme=programme, nom="Accompagnement", ordre=2)
            for numero in (1, 2):
                Cohorte.objects.create(
                    programme=programme,
                    nom=f"Cohorte {numero} - 2026",
                    date_debut=date(2026, 1, 10),
                    capacite=40,
                )
            programmes.append(programme)
        return programmes

    def _beneficiaires(self):
        hasard = Random(42)
        prenoms_h = ["Moussa", "Ibrahim", "Cheikh", "Abdoulaye", "Ousmane", "Modou", "Pape", "Alioune",
                     "Souleymane", "Lamine"]
        prenoms_f = ["Fatou", "Aminata", "Awa", "Mariama", "Ndeye", "Khady", "Sokhna", "Aissatou",
                     "Coumba", "Bineta"]
        noms = ["Diop", "Ndiaye", "Fall", "Sow", "Ba", "Diallo", "Gueye", "Sarr", "Faye", "Cisse", "Kane", "Sy"]
        localites = ["Dakar", "Thies", "Saint-Louis", "Kaolack", "Ziguinchor", "Touba", "Mbour", "Rufisque"]
        statuts = [code for code, _ in Beneficiaire.StatutPro.choices]

        beneficiaires = []
        for i in range(60):
            femme = i % 2 == 1
            beneficiaires.append(Beneficiaire.objects.create(
                nom=hasard.choice(noms),
                prenom=hasard.choice(prenoms_f if femme else prenoms_h),
                genre=Beneficiaire.Genre.FEMME if femme else Beneficiaire.Genre.HOMME,
                date_naissance=date(1995, 1, 1) + timedelta(days=hasard.randint(0, 3000)),
                nationalite="Senegalaise",
                telephone=f"77{hasard.randint(1000000, 9999999)}",
                email=f"beneficiaire{i}@example.com",
                localite=hasard.choice(localites),
                quartier="Quartier " + str(hasard.randint(1, 20)),
                niveau_etudes=hasard.choice(["Bac", "Licence", "Master", "BEP", "CAP"]),
                statut_pro=hasard.choice(statuts),
                experience="Experience de demo.",
            ))
        return beneficiaires

    def _inscriptions(self, beneficiaires):
        hasard = Random(43)
        cohortes = list(Cohorte.objects.all())
        statuts = [code for code, _ in Inscription.Statut.choices]
        for i, beneficiaire in enumerate(beneficiaires):
            if i % 3 == 0:
                continue  # 40 inscrits sur 60 bénéficiaires
            Inscription.objects.create(
                beneficiaire=beneficiaire,
                cohorte=cohortes[i % len(cohortes)],
                statut=hasard.choice(statuts),
                valideur=self.admin,
            )

    def _documents(self, beneficiaires):
        for i, beneficiaire in enumerate(beneficiaires[:32]):
            Document.objects.create(
                nom=f"CV - {beneficiaire.nom} {beneficiaire.prenom}",
                type_doc=Document.TypeDoc.CV if i % 2 == 0 else Document.TypeDoc.PIECE_IDENTITE,
                fichier=f"documents/demo/fichier-{i}.pdf",
                description="Document de demonstration.",
                beneficiaire=beneficiaire,
            )

    def _suivis(self, beneficiaires, programmes):
        hasard = Random(44)
        statuts = [code for code, _ in SuiviInsertion.StatutInsertion.choices]
        for i, beneficiaire in enumerate(beneficiaires[:30]):
            SuiviInsertion.objects.create(
                beneficiaire=beneficiaire,
                programme=programmes[i % len(programmes)],
                jalon=["3_mois", "6_mois", "12_mois"][i % 3],
                statut_insertion=hasard.choice(statuts),
                notes="Suivi de demonstration.",
            )

    # ─── Projets, budget et comptabilité ─────────────────────────────────────

    def _projets(self, programmes):
        projets = []
        for programme in programmes:
            projet = Projet.objects.create(
                programme=programme,
                intitule=f"Projet pilote {programme.nom}",
                date_debut=date(2026, 1, 5),
                budget=12_000_000,
            )
            LigneBudgetaire.objects.create(
                projet=projet, code="6011", libelle="Achats de fournitures", montant_prevu=4_000_000,
            )
            LigneBudgetaire.objects.create(
                projet=projet, code="6050", libelle="Prestations de service", montant_prevu=3_000_000,
            )
            projets.append(projet)
        return projets

    def _comptabilite(self, projets):
        exercice, _ = Exercice.objects.get_or_create(
            code="2026", defaults={"debut": date(2026, 1, 1), "fin": date(2026, 12, 31)},
        )

        comptes = {}
        for numero, intitule, classe in [
            ("6011", "Achats de fournitures", 6),
            ("6050", "Prestations de service", 6),
            ("4011", "Fournisseurs", 4),
            ("5211", "Banque", 5),
            ("5711", "Caisse", 5),
        ]:
            comptes[numero], _ = Compte.objects.get_or_create(
                numero=numero, defaults={"intitule": intitule, "classe": classe, "imputable": True},
            )

        journaux = {journal.code: journal for journal in Journal.objects.all()}
        if not journaux:
            raise CommandError("Les journaux comptables manquent : appliquez d'abord les migrations.")
        modeles = [
            ("ACH", "6011", "4011", "Achat de fournitures", 120_000),
            ("ACH", "6050", "4011", "Prestation de formateur", 350_000),
            ("BQ", "4011", "5211", "Paiement fournisseur", 275_000),
            ("CAI", "6050", "5711", "Reglement en especes", 45_000),
        ]
        for i in range(48):
            code_journal, compte_debit, compte_credit, libelle, base = modeles[i % len(modeles)]
            montant = base + i * 5_000
            # Un tiers de brouillards, le reste validé : les deux onglets de l'écran Écritures ont de la matière.
            statut = Ecriture.Statut.VALIDEE if i % 3 else Ecriture.Statut.BROUILLARD
            ecriture = Ecriture.objects.create(
                journal=journaux[code_journal],
                exercice=exercice,
                date=date(2026, 1, 1) + timedelta(days=i * 4),
                piece=f"P-{2026}-{i + 1:03d}",
                libelle=libelle,
                statut=statut,
                auteur=self.admin,
                valideur=self.admin if statut == Ecriture.Statut.VALIDEE else None,
            )
            if statut == Ecriture.Statut.VALIDEE:
                ecriture.numero = f"{code_journal}-2026-{i + 1:04d}"
                ecriture.save(update_fields=["numero"])
            LigneEcriture.objects.create(
                ecriture=ecriture, compte=comptes[compte_debit], libelle=libelle, tiers="Fournisseur demo",
                debit=montant, credit=0,
            )
            LigneEcriture.objects.create(
                ecriture=ecriture, compte=comptes[compte_credit], libelle=libelle, tiers="Fournisseur demo",
                debit=0, credit=montant,
            )

    # ─── Réquisitions avec leur circuit d'achat complet ──────────────────────

    # Étapes du circuit et leur jour, compté depuis la demande, dans le scénario de démonstration.
    JOURS_CIRCUIT = {
        "soumission": 0, "verification": 2, "consultation": 4, "approbation": 5,
        "commande": 6, "reception": 8, "facture": 10, "paiement": 12,
    }

    def _instant(self, jour):
        """Le moment du scénario : les dates auto_now_add des décisions y sont ramenées."""
        moment = datetime.combine(jour, time(9))
        return timezone.make_aware(moment) if settings.USE_TZ else moment

    def _decision(self, requisition, etape, sens, demande_le, **champs):
        """Trace le passage d'étape au jour du circuit, et non au jour de la génération."""
        decision = Decision.objects.create(requisition=requisition, etape=etape, sens=sens,
                                           auteur=self.admin, **champs)
        jour = demande_le + timedelta(days=self.JOURS_CIRCUIT[etape])
        Decision.objects.filter(pk=decision.pk).update(date=self._instant(jour))
        return decision

    def _requisitions(self, projets):
        hasard = Random(11)
        S = Requisition.Statut

        fournisseurs = []
        for nom in ["Ets Sahel Services", "Global Bureau SARL", "Alpha Formation", "Trans-Services BF"]:
            fournisseur, _ = Fournisseur.objects.get_or_create(
                nom=nom, defaults={"telephone": "+226 70 00 00 00"},
            )
            fournisseurs.append(fournisseur)

        lignes = {projet.id: list(projet.lignes_budgetaires.all()) for projet in projets}
        objets = [
            "Achat de fournitures de bureau",
            "Location de salle pour atelier",
            "Prestation de formateur",
            "Carburant pour missions terrain",
            "Impression de supports de communication",
            "Achat de matériel informatique",
            "Restauration des participants",
            "Entretien du véhicule du projet",
        ]
        # Chaque statut arrive avec les objets du circuit qui vont avec : rien ne manque à l'étape atteinte.
        plan = [
            (S.BROUILLON, 3), (S.SOUMISE, 3), (S.VERIFIEE, 3), (S.OFFRE_RETENUE, 3),
            (S.APPROUVEE, 3), (S.COMMANDEE, 3), (S.RECUE, 3), (S.FACTUREE, 3),
            (S.PAYEE, 3), (S.REJETEE, 2),
        ]

        # Le circuit se déroule sur les cinq derniers mois, du plus ancien au plus récent :
        # les paiements tombent ainsi dans la fenêtre du cockpit et les délais restent plausibles.
        base = date.today() - timedelta(days=150)
        sorties_caisse = 0
        i = 0
        for statut, nombre in plan:
            for _ in range(nombre):
                projet = projets[i % len(projets)]
                total_vise = hasard.randint(40, 260) * 1000
                demande_le = base + timedelta(days=i * 5)
                requisition = Requisition.objects.create(
                    projet=projet,
                    demandeur=self.admin,
                    objet=objets[i % len(objets)],
                    justification="Besoin saisi pour la démonstration locale.",
                    statut=statut,
                )
                # created_at est auto_now_add : la demande reprend le jour du scénario.
                Requisition.objects.filter(pk=requisition.pk).update(created_at=self._instant(demande_le))
                requisition.created_at = self._instant(demande_le)
                besoin = LigneBesoin.objects.create(
                    requisition=requisition, designation=requisition.objet, quantite=2, prix_unitaire=total_vise // 2,
                    premier_mois=date(2026, 1, 1), nb_mois=1,
                )
                total = besoin.montant

                ligne = lignes[projet.id][i % len(lignes[projet.id])]
                Imputation.objects.create(
                    requisition=requisition, ligne=ligne, montant=min(total, ligne.montant_prevu),
                )

                self._decision(requisition, Decision.Etape.SOUMISSION, Decision.Sens.VALIDEE, demande_le,
                               commentaire="Demande soumise.")

                if statut in (S.BROUILLON, S.SOUMISE, S.REJETEE):
                    if statut == S.REJETEE:
                        self._decision(requisition, Decision.Etape.VERIFICATION, Decision.Sens.REJETEE,
                                       demande_le, commentaire="Pièces justificatives incomplètes.")
                    i += 1
                    continue

                self._decision(requisition, Decision.Etape.VERIFICATION, Decision.Sens.VALIDEE, demande_le,
                               commentaire="Budget vérifié.")

                # Mise en concurrence : une offre jusqu'à 250 000 FCFA, trois au-delà
                nb_offres = 1 if total <= 250_000 else 3
                montants = sorted(hasard.randint(int(total * 0.9), int(total * 1.1)) for _ in range(nb_offres))
                retenue = i % nb_offres
                offres = []
                for k in range(nb_offres):
                    offres.append(Offre.objects.create(
                        requisition=requisition,
                        fournisseur=fournisseurs[(i + k) % len(fournisseurs)],
                        montant=montants[k],
                        delai="7 jours",
                        retenue=statut != S.VERIFIEE and k == retenue,
                    ))
                if statut == S.VERIFIEE:
                    i += 1
                    continue

                self._decision(requisition, Decision.Etape.CONSULTATION, Decision.Sens.VALIDEE, demande_le,
                               commentaire=f"Offre de {offres[retenue].fournisseur.nom} retenue.")
                if statut == S.OFFRE_RETENUE:
                    i += 1
                    continue

                self._decision(requisition, Decision.Etape.APPROBATION, Decision.Sens.VALIDEE, demande_le,
                               commentaire="Dépense approuvée.")
                if statut == S.APPROUVEE:
                    i += 1
                    continue

                bon = BonCommande.objects.create(
                    requisition=requisition,
                    fournisseur=offres[retenue].fournisseur,
                    montant=offres[retenue].montant,
                    signataire=self.admin,
                )
                self._decision(requisition, Decision.Etape.COMMANDE, Decision.Sens.VALIDEE, demande_le,
                               commentaire=f"Bon {bon.numero} signé.")
                if statut == S.COMMANDEE:
                    i += 1
                    continue

                Reception.objects.create(
                    requisition=requisition,
                    date=demande_le + timedelta(days=8),
                    auteur=self.admin,
                    commission="Direction, Finances" if total > 250_000 else "",
                    observations="Livraison conforme au bon de commande.",
                )
                self._decision(requisition, Decision.Etape.RECEPTION, Decision.Sens.VALIDEE, demande_le,
                               commentaire="Service fait.")
                if statut == S.RECUE:
                    i += 1
                    continue

                Facture.objects.create(
                    requisition=requisition, numero=f"FA-2026-{i + 110:04d}",
                    date=demande_le + timedelta(days=10), montant=bon.montant, auteur=self.admin,
                )
                self._decision(requisition, Decision.Etape.FACTURE, Decision.Sens.VALIDEE, demande_le,
                               commentaire="Facture enregistrée.")
                if statut == S.FACTUREE:
                    i += 1
                    continue

                mode = Paiement.Mode.ESPECES if bon.montant <= 250_000 else Paiement.Mode.VIREMENT
                paiement = Paiement.objects.create(
                    requisition=requisition,
                    mode=mode,
                    montant=bon.montant,
                    prepare_par=self.admin,
                    reference="" if mode == Paiement.Mode.ESPECES else f"VIR-2026-{i + 40:04d}",
                    date_execution=demande_le + timedelta(days=12),
                )
                for qualite in (["direction"] if mode == Paiement.Mode.ESPECES else ["direction", "finances"]):
                    Signature.objects.create(paiement=paiement, signataire=self.admin, qualite=qualite)
                self._decision(requisition, Decision.Etape.PAIEMENT, Decision.Sens.VALIDEE, demande_le,
                               commentaire="Paiement exécuté.")
                if mode == Paiement.Mode.ESPECES:
                    MouvementCaisse.objects.create(
                        date=paiement.date_execution, sens=MouvementCaisse.Sens.SORTIE, montant=bon.montant,
                        libelle=f"Paiement {requisition.reference}", requisition=requisition, auteur=self.admin,
                    )
                    sorties_caisse += bon.montant
                i += 1

        if sorties_caisse:
            # Sans entrée, le brouillard de caisse partirait de zéro et les paiements en espèces le
            # rendraient négatif : le scénario approvisionne la caisse avant ses sorties.
            montant = (sorties_caisse + regles.FONDS_DE_CAISSE + 49_999) // 50_000 * 50_000
            MouvementCaisse.objects.create(
                date=base, sens=MouvementCaisse.Sens.ENTREE, montant=montant,
                libelle="Retrait bancaire pour la caisse", auteur=self.finance,
            )

    # ─── Récapitulatif ───────────────────────────────────────────────────────

    def _resume(self, verbosite=1):
        if not verbosite:
            return
        self.stdout.write(self.style.SUCCESS("Jeu de démonstration reconstruit."))
        self.stdout.write(
            f"Comptes : admin et finance (mot de passe {MOT_DE_PASSE})."
        )
        self.stdout.write(
            f"Bénéficiaires {Beneficiaire.objects.count()} · inscriptions {Inscription.objects.count()} · "
            f"documents {Document.objects.count()} · suivis {SuiviInsertion.objects.count()}"
        )
        self.stdout.write(
            f"Programmes {Programme.objects.count()} · cohortes {Cohorte.objects.count()} · "
            f"projets {Projet.objects.count()} · lignes budgétaires {LigneBudgetaire.objects.count()}"
        )
        self.stdout.write(
            f"Réquisitions {Requisition.objects.count()} · bons {BonCommande.objects.count()} · "
            f"réceptions {Reception.objects.count()} · factures {Facture.objects.count()} · "
            f"paiements {Paiement.objects.count()}"
        )
        self.stdout.write(
            f"Écritures {Ecriture.objects.count()} ({Ecriture.objects.filter(statut=Ecriture.Statut.BROUILLARD).count()} "
            f"brouillards) · lignes {LigneEcriture.objects.count()}"
        )
