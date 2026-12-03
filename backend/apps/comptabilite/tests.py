from datetime import date
from io import BytesIO

import openpyxl
from django.test import TestCase
from rest_framework.test import APIClient

from apps.users.models import Utilisateur

from . import regles
from .models import Compte, Ecriture, Exercice, Journal

API = '/api/comptabilite/'
PLAN = [('CLASSE 4', '40', 'FOURNISSEURS'), ('CLASSE 4', '401', 'FOURNISSEURS, DETTES EN COMPTE'), ('CLASSE 4', '4011', 'Fournisseurs'),
        ('CLASSE 5', '57', 'CAISSE'), ('CLASSE 5', '571', 'CAISSE EN MONNAIE NATIONALE'),
        ('CLASSE 6', '60', 'ACHATS'), ('CLASSE 6', '604', 'ACHATS STOCKÉS'), ('CLASSE 1', '10', 'DOTATION'), ('CLASSE 1', '101', 'DOTATION NON CONSOMPTIBLE')]


def classeur(comptes):
    """Classeur au format du fichier SYCEBNL : titre, notes, puis l'en-tête Classe | Numéro | Intitulé."""
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = 'Plan comptable'
    ws.append(['Plan comptable SYCEBNL'])
    ws.append(['Nombre de comptes', len(comptes)])
    ws.append(['Classe', 'Numéro', 'Intitulé'])
    for ligne in comptes:
        ws.append(list(ligne))
    contenu = BytesIO()
    wb.save(contenu)
    return contenu.getvalue()


class ImportPlanTests(TestCase):

    def test_import_fidele_et_imputables(self):
        trace = regles.importer_plan(classeur(PLAN), 'plan.xlsx', 'test')
        self.assertEqual((trace.nb_comptes, Compte.objects.count(), len(trace.empreinte)), (9, 9, 64))
        self.assertEqual(Compte.objects.get(numero='604').intitule, 'ACHATS STOCKÉS')
        self.assertEqual(set(Compte.objects.filter(imputable=True).values_list('numero', flat=True)), {'4011', '571', '604', '101'})
        self.assertEqual(Compte.objects.get(numero='4011').classe, 4)

    def test_reimport_trace_les_changements_sans_rien_supprimer(self):
        regles.importer_plan(classeur(PLAN), 'plan.xlsx', 'test')
        nouveau = [l for l in PLAN if l[1] != '101'] + [('CLASSE 6', '605', 'AUTRES ACHATS')]
        nouveau = [(c, n, 'Caisse principale') if n == '571' else (c, n, i) for c, n, i in nouveau]
        trace = regles.importer_plan(classeur(nouveau), 'plan-v2.xlsx', 'test')
        self.assertFalse(Compte.objects.get(numero='101').actif)
        self.assertEqual(Compte.objects.get(numero='571').intitule, 'Caisse principale')
        self.assertTrue(Compte.objects.filter(numero='605').exists())
        for attendu in ['Désactivation 101', 'Intitulé 571', 'Ajout 605']:
            self.assertIn(attendu, trace.rapport)
        self.assertTrue(Compte.objects.get(numero='10').imputable)  # sans sous-compte restant, 10 devient imputable

    def test_import_refuse_doublon_et_parent_manquant(self):
        with self.assertRaisesMessage(regles.RegleNonRespectee, 'en double'):
            regles.importer_plan(classeur(PLAN + [('CLASSE 6', '604', 'Doublon')]), 'p.xlsx', 'test')
        with self.assertRaisesMessage(regles.RegleNonRespectee, 'sans compte parent'):
            regles.importer_plan(classeur(PLAN + [('CLASSE 7', '7011', 'Orphelin')]), 'p.xlsx', 'test')
        self.assertEqual(Compte.objects.count(), 0)


class EcrituresBase(TestCase):

    def setUp(self):
        regles.importer_plan(classeur(PLAN), 'plan.xlsx', 'test')
        self.exercice = Exercice.objects.create(code='2026', debut=date(2026, 1, 1), fin=date(2026, 12, 31))
        self.c = {n: Compte.objects.get(numero=n).id for n in ['4011', '571', '604', '101', '40']}
        self.clients = {}
        for nom, role in [('comptable', 'finances'), ('raf', 'finances'), ('de', 'direction'), ('agent', 'terrain')]:
            self.clients[nom] = APIClient()
            self.clients[nom].force_authenticate(Utilisateur.objects.create_user(nom, password='x', role=role))

    def saisir(self, journal='ACH', jour='2026-03-10', piece='FAC-001', lignes=None, qui='comptable'):
        lignes = lignes or [(self.c['604'], 500_000, 0), (self.c['4011'], 0, 500_000)]
        return self.clients[qui].post(API + 'ecritures/', {
            'journal': Journal.objects.get(code=journal).id, 'date': jour, 'piece': piece, 'libelle': 'Facture prestation',
            'lignes': [{'compte': c, 'debit': d, 'credit': cr} for c, d, cr in lignes]}, format='json')

    def agir(self, qui, ecriture, action, **donnees):
        return self.clients[qui].post(f"{API}ecritures/{ecriture['id']}/{action}/", donnees, format='json')


class EcrituresTests(EcrituresBase):

    def test_validation_par_une_autre_personne_et_numerotation(self):
        e1, e2 = self.saisir().data, self.saisir(piece='FAC-002').data
        self.assertEqual(e1['statut'], 'brouillard')
        self.assertContains(self.agir('comptable', e1, 'valider'), 'une autre personne', status_code=400)
        self.assertEqual(self.agir('de', e1, 'valider').data['numero'], 'ACH-2026-0001')
        self.assertEqual(self.agir('raf', e2, 'valider').data['numero'], 'ACH-2026-0002')

    def test_qui_modifie_un_brouillard_ne_le_valide_pas(self):
        e = self.saisir().data
        self.clients['raf'].patch(f"{API}ecritures/{e['id']}/", {'libelle': 'Corrigé par le RAF'}, format='json')
        self.assertContains(self.agir('raf', e, 'valider'), 'une autre personne', status_code=400)
        self.assertEqual(self.agir('comptable', e, 'valider').status_code, 200)

    def test_controles_avant_validation(self):
        desequilibre = self.saisir(lignes=[(self.c['604'], 500_000, 0), (self.c['4011'], 0, 400_000)]).data
        self.assertContains(self.agir('de', desequilibre, 'valider'), 'déséquilibrée', status_code=400)
        non_imputable = self.saisir(piece='X', lignes=[(self.c['604'], 100, 0), (self.c['40'], 0, 100)]).data
        self.assertContains(self.agir('de', non_imputable, 'valider'), "n'est pas imputable", status_code=400)
        self.assertEqual(self.saisir(piece=' ').status_code, 400)  # pièce obligatoire dès la saisie
        self.agir('de', self.saisir(piece='FAC-9').data, 'valider')
        self.assertContains(self.agir('de', self.saisir(piece='FAC-9').data, 'valider'), 'Doublon', status_code=400)
        self.assertContains(self.saisir(jour='2027-01-05'), "Aucun exercice", status_code=400)

    def test_ecriture_validee_figee_et_contrepassation(self):
        e = self.saisir().data
        self.agir('de', e, 'valider')
        url = f"{API}ecritures/{e['id']}/"
        self.assertEqual(self.clients['comptable'].delete(url).status_code, 400)
        self.assertEqual(self.clients['comptable'].patch(url, {'libelle': 'modifié'}, format='json').status_code, 400)
        self.assertContains(self.agir('raf', e, 'contrepasser'), 'motif', status_code=400)
        inverse = self.agir('raf', e, 'contrepasser', motif='Erreur de compte').data
        self.assertEqual((inverse['statut'], inverse['origine']), ('brouillard', e['id']))
        self.assertEqual([(l['debit'], l['credit']) for l in inverse['lignes']], [(0, 500_000), (500_000, 0)])
        self.assertContains(self.agir('raf', e, 'contrepasser', motif='encore'), 'déjà été contrepassée', status_code=400)
        self.assertEqual(self.agir('de', inverse, 'valider').status_code, 200)

    def test_droits(self):
        self.assertEqual(self.clients['agent'].get(API + 'ecritures/').status_code, 403)
        self.assertEqual(self.saisir(qui='de').status_code, 403)  # la Direction valide, elle ne saisit pas
        self.assertEqual(self.clients['de'].get(API + 'balance/').status_code, 200)

    def test_cloture(self):
        e = self.saisir().data
        reponse = self.clients['raf'].post(f"{API}exercices/{self.exercice.id}/cloturer/")
        self.assertContains(reponse, 'brouillard', status_code=400)
        self.agir('de', e, 'valider')
        self.assertEqual(self.clients['raf'].post(f"{API}exercices/{self.exercice.id}/cloturer/").status_code, 200)
        self.assertContains(self.saisir(piece='FAC-3'), 'clôturé', status_code=400)


class EditionsTests(EcrituresBase):

    def test_balance_six_colonnes_et_grand_livre(self):
        # À-nouveau d'ouverture : caisse 200 000 contre dotation ; un achat en février (avant la période) ; un achat en mars
        for journal, jour, piece, lignes in [
                ('AN', '2026-01-01', 'AN-2026', [(self.c['571'], 200_000, 0), (self.c['101'], 0, 200_000)]),
                ('CAI', '2026-02-10', 'PC-01', [(self.c['604'], 50_000, 0), (self.c['571'], 0, 50_000)]),
                ('CAI', '2026-03-10', 'PC-02', [(self.c['604'], 30_000, 0), (self.c['571'], 0, 30_000)])]:
            self.agir('de', self.saisir(journal, jour, piece, lignes).data, 'valider')
        self.saisir('CAI', '2026-03-11', 'PC-03', [(self.c['604'], 999, 0), (self.c['571'], 0, 999)])  # brouillard : exclu

        data = self.clients['raf'].get(API + 'balance/', {'du': '2026-03-01', 'au': '2026-03-31'}).data
        caisse = next(l for l in data['lignes'] if l['compte'] == '571')
        self.assertEqual((caisse['an_debit'], caisse['an_credit'], caisse['debit'], caisse['credit'], caisse['solde_debit']),
                         (150_000, 0, 0, 30_000, 120_000))
        achats = next(l for l in data['lignes'] if l['compte'] == '604')
        self.assertEqual((achats['an_debit'], achats['debit'], achats['solde_debit']), (50_000, 30_000, 80_000))
        self.assertTrue(data['equilibre'])
        self.assertEqual(data['totaux']['solde_debit'], data['totaux']['solde_credit'])

        livre = self.clients['raf'].get(API + 'grand-livre/', {'du': '2026-03-01', 'au': '2026-03-31', 'compte': '57'}).data['comptes']
        self.assertEqual(len(livre), 1)
        self.assertEqual((livre[0]['report'], livre[0]['solde'], livre[0]['mouvements'][0]['piece']), (150_000, 120_000, 'PC-02'))
        self.assertEqual(livre[0]['mouvements'][0]['numero'], 'CAI-2026-0002')
