"""Scénarios de recette des lots C2 à C6 (CDC §32.1, §48, §49)."""
from datetime import date

from django.core.files.uploadedfile import SimpleUploadedFile
from rest_framework.test import APIClient

from apps.decaissements.models import BonCommande, Facture, Fournisseur, Imputation, LigneBudgetaire, Paiement, Requisition
from apps.programmes.models import Programme
from apps.projets.models import Projet

from . import regles
from .models import Compte, Ecriture, Exercice, Journal, LigneEcriture, Schema, Ventilation
from .tests import API, EcrituresBase, classeur

PLAN_C2 = [
    ('CLASSE 1', '12', 'REPORT A NOUVEAU'), ('CLASSE 1', '121', 'EXCEDENTS'), ('CLASSE 1', '129', 'DEFICITS'),
    ('CLASSE 4', '40', 'FOURNISSEURS'), ('CLASSE 4', '401', 'FOURNISSEURS'), ('CLASSE 4', '4011', 'Fournisseurs'),
    ('CLASSE 4', '42', 'PERSONNEL'), ('CLASSE 4', '421', 'Avances au personnel'),
    ('CLASSE 5', '52', 'BANQUES'), ('CLASSE 5', '521', 'Banque locale'), ('CLASSE 5', '57', 'CAISSE'), ('CLASSE 5', '571', 'Caisse'),
    ('CLASSE 6', '62', 'SERVICES EXTERIEURS'), ('CLASSE 6', '622', 'Locations'), ('CLASSE 6', '625', 'Frais de mission'),
    ('CLASSE 7', '75', 'SUBVENTIONS'), ('CLASSE 7', '751', "Subventions d'exploitation"),
]


class MoteurBase(EcrituresBase):
    """Deux projets, une facture de 500 000 FCFA partagée 300 000 / 200 000 (exemple du CDC §49)."""

    def setUp(self):
        super().setUp()
        regles.importer_plan(classeur(PLAN_C2), 'plan-c2.xlsx', 'test')
        self.cpt = {c.numero: c for c in Compte.objects.all()}
        programme = Programme.objects.create(nom="Going Beyond", type="incubation", date_debut=date(2026, 1, 1))
        self.projet_a = Projet.objects.create(programme=programme, intitule="Projet A", date_debut=date(2026, 1, 1))
        self.projet_b = Projet.objects.create(programme=programme, intitule="Projet B", date_debut=date(2026, 1, 1))
        self.ligne_a = LigneBudgetaire.objects.create(projet=self.projet_a, code="2.1", libelle="Salles", montant_prevu=1_000_000)
        self.ligne_b = LigneBudgetaire.objects.create(projet=self.projet_b, code="3.4", libelle="Salles", montant_prevu=1_000_000)
        demandeur = self.clients['agent'].handler._force_user
        fournisseur = Fournisseur.objects.create(nom="Salles Plateau")
        self.req = Requisition.objects.create(projet=self.projet_a, demandeur=demandeur, objet="Salle partagée", statut='payee')
        Imputation.objects.create(requisition=self.req, ligne=self.ligne_a, montant=300_000)
        Imputation.objects.create(requisition=self.req, ligne=self.ligne_b, montant=200_000)
        BonCommande.objects.create(requisition=self.req, fournisseur=fournisseur, montant=500_000, signataire=demandeur)
        self.facture = Facture.objects.create(requisition=self.req, numero="F-77", date=date(2026, 4, 2), montant=500_000, auteur=demandeur)
        self.paiement = Paiement.objects.create(requisition=self.req, mode='virement', reference="VIR-12", montant=500_000,
                                                prepare_par=demandeur, date_execution=date(2026, 4, 9))
        self.banque = self.creer_tresorerie("Banque Going Beyond", 'banque', '521')
        self.caisse = self.creer_tresorerie("Caisse principale", 'caisse', '571')

    def creer_tresorerie(self, libelle, type_, numero):
        reponse = self.clients['raf'].post(API + 'tresorerie/', {'libelle': libelle, 'type': type_, 'compte': self.cpt[numero].id}, format='json')
        self.assertEqual(reponse.status_code, 201, reponse.data)
        return reponse.data['id']

    def schema(self, evenement, journal, debit=None, credit=None, qui='raf'):
        return self.clients[qui].put(API + 'schemas/', {
            'evenement': evenement, 'journal': Journal.objects.get(code=journal).id,
            'compte_debit': debit and self.cpt[debit].id, 'compte_credit': credit and self.cpt[credit].id}, format='json')

    def parametrer(self):
        for evenement, journal, debit, credit in [('facture', 'ACH', None, '4011'), ('paiement_virement', 'BQ', '4011', '521'),
                                                  ('recette_subvention', 'BQ', None, '751'), ('avance_mission', 'OD', '421', None),
                                                  ('a_nouveaux', 'AN', '129', '121')]:
            self.assertEqual(self.schema(evenement, journal, debit, credit).status_code, 200)
        for ligne in [self.ligne_a, self.ligne_b]:
            self.assertEqual(self.clients['raf'].put(API + 'comptes-lignes/', {'ligne': ligne.id, 'compte': '622'}, format='json').status_code, 200)

    def generer(self, type_, id_, qui='comptable'):
        return self.clients[qui].post(API + 'a-comptabiliser/', {'type': type_, 'id': id_}, format='json')


class MoteurTests(MoteurBase):

    def test_parametrage_controle(self):
        self.assertContains(self.schema('facture', 'ACH', '622', '4011'), 'Laissez ce compte vide', status_code=400)
        self.assertContains(self.schema('paiement_virement', 'BQ', None, '521'), 'obligatoire', status_code=400)
        self.assertContains(self.schema('facture', 'ACH', None, '401'), "n'est pas imputable", status_code=400)
        self.assertEqual(self.schema('facture', 'ACH', None, '4011', qui='de').status_code, 403)  # la Direction consulte, le RAF paramètre
        self.assertContains(self.clients['raf'].put(API + 'comptes-lignes/', {'ligne': self.ligne_a.id, 'compte': '4011'}, format='json'),
                            'classe 6', status_code=400)

    def test_rien_n_est_invente_sans_parametrage(self):
        self.assertContains(self.generer('facture', self.facture.id), "n'est pas paramétré", status_code=400)
        self.schema('facture', 'ACH', None, '4011')
        self.assertContains(self.generer('facture', self.facture.id), 'Compte de charge non choisi', status_code=400)

    def test_facture_multi_projets_une_charge_ventilee(self):
        self.parametrer()
        self.assertEqual(len(self.clients['comptable'].get(API + 'a-comptabiliser/').data), 2)
        ecriture = self.generer('facture', self.facture.id).data
        self.assertEqual(ecriture['statut'], 'brouillard')
        charge = [l for l in ecriture['lignes'] if l['compte_numero'] == '622']
        self.assertEqual(len(charge), 1)  # la charge générale n'apparaît qu'une fois
        self.assertEqual((charge[0]['debit'], sorted(v['montant'] for v in charge[0]['ventilations'])), (500_000, [200_000, 300_000]))
        self.assertContains(self.generer('facture', self.facture.id), 'déjà une écriture', status_code=400)
        self.assertEqual(self.agir('de', ecriture, 'valider').status_code, 200)
        self.agir('de', self.generer('paiement', self.paiement.id).data, 'valider')
        self.assertEqual(self.clients['comptable'].get(API + 'a-comptabiliser/').data, [])

        data = self.clients['raf'].get(API + 'analytique/').data
        par_projet = {p['code']: p['charges'] for p in data['projets']}
        self.assertEqual((par_projet[self.projet_a.code], par_projet[self.projet_b.code]), (300_000, 200_000))
        self.assertTrue(data['rapproche'])
        self.assertEqual(data['general']['charges'], 500_000)

    def test_contrepassation_annule_aussi_l_analytique_et_libere_la_source(self):
        self.parametrer()
        ecriture = self.generer('facture', self.facture.id).data
        self.agir('de', ecriture, 'valider')
        inverse = self.agir('raf', ecriture, 'contrepasser', motif='Mauvaise ligne').data
        self.agir('de', inverse, 'valider')
        data = self.clients['raf'].get(API + 'analytique/').data
        self.assertEqual(sum(p['charges'] for p in data['projets']), 0)
        self.assertTrue(data['rapproche'])
        self.assertIn('facture', [o['type'] for o in self.clients['comptable'].get(API + 'a-comptabiliser/').data])

    def test_ventilation_desequilibree_refusee_et_hors_projet_par_defaut(self):
        e = self.saisir(lignes=[(self.cpt['622'].id, 100_000, 0), (self.cpt['571'].id, 0, 100_000)], piece='OD-1').data
        ligne = LigneEcriture.objects.get(ecriture_id=e['id'], debit=100_000)
        Ventilation.objects.create(ligne_ecriture=ligne, projet=self.projet_a, montant=60_000)
        self.assertContains(self.agir('de', e, 'valider'), 'ventilation analytique', status_code=400)
        Ventilation.objects.all().delete()
        self.assertEqual(self.agir('de', e, 'valider').status_code, 200)
        self.assertEqual(list(Ventilation.objects.values_list('projet', 'montant')), [(None, 100_000)])


class RecettesTests(MoteurBase):

    def recette(self, montant=1_000_000):
        reponse = self.clients['comptable'].post(API + 'recettes/', {
            'nature': 'subvention', 'tiers': 'Fondation Mastercard', 'libelle': 'Tranche 2', 'projet': self.projet_a.id,
            'montant': montant, 'echeance': '2026-05-31'}, format='json')
        self.assertEqual(reponse.status_code, 201, reponse.data)
        return reponse.data

    def encaisser(self, recette, montant, reference='AVIS-1'):
        return self.clients['comptable'].post(f"{API}recettes/{recette['id']}/encaisser/", {
            'date': '2026-05-10', 'montant': montant, 'compte_tresorerie': self.banque, 'reference': reference}, format='json')

    def test_attendu_encaisse_reste_distincts_et_ecriture(self):
        self.parametrer()
        recette = self.recette()
        self.assertTrue(recette['reference'].startswith('REC-'))
        self.assertEqual(self.encaisser(recette, 400_000).data['situation'], {'encaisse': 400_000, 'reste': 600_000, 'etat': 'en_retard'})
        self.assertContains(self.encaisser(recette, 700_000), 'reste à recevoir', status_code=400)
        self.assertContains(self.encaisser(recette, 100_000, reference=' '), 'preuve', status_code=400)
        encaissement = next(o for o in self.clients['comptable'].get(API + 'a-comptabiliser/').data if o['type'] == 'encaissement')
        ecriture = self.generer('encaissement', encaissement['id']).data
        self.assertEqual([(l['compte_numero'], l['debit'], l['credit']) for l in ecriture['lignes']], [('521', 400_000, 0), ('751', 0, 400_000)])
        self.assertEqual(ecriture['lignes'][1]['ventilations'][0]['projet'], self.projet_a.code)


class MissionsTests(MoteurBase):

    def mission(self, avance=150_000):
        reponse = self.clients['agent'].post(API + 'missions/', {
            'destination': 'Bouaké', 'objet': 'Atelier Jeunes Pairs', 'debut': '2026-06-02', 'fin': '2026-06-04',
            'projet': self.projet_a.id, 'ligne': self.ligne_a.id, 'avance': avance}, format='json')
        self.assertEqual(reponse.status_code, 201, reponse.data)
        return reponse.data

    def action(self, qui, mission, action, **d):
        return self.clients[qui].post(f"{API}missions/{mission['id']}/{action}/", d, format='json')

    def test_cycle_complet_avec_reliquat(self):
        self.parametrer()
        m = self.mission()
        self.assertEqual((m['duree'], m['actions']), (3, []))
        self.assertEqual(self.action('agent', m, 'approuver').status_code, 400)  # le missionnaire n'approuve pas sa mission
        self.assertEqual(self.action('de', m, 'approuver').data['statut'], 'approuvee')
        self.assertContains(self.action('comptable', m, 'verser'), 'compte de trésorerie', status_code=400)
        self.action('comptable', m, 'verser', compte_tresorerie=self.caisse, date='2026-06-01')
        self.assertContains(self.action('agent', m, 'justifier', depenses=120_000), 'rapport', status_code=400)
        self.action('agent', m, 'justifier', depenses=120_000, rapport='Atelier tenu, 42 participants.')
        self.assertEqual(self.action('comptable', m, 'regulariser', compte_tresorerie=self.caisse, date='2026-06-08').data['statut'], 'regularisee')

        a_faire = {o['type']: o['id'] for o in self.clients['comptable'].get(API + 'a-comptabiliser/').data}
        avance = self.generer('avance', a_faire['avance']).data
        self.assertEqual([(l['compte_numero'], l['debit'], l['credit']) for l in avance['lignes']], [('421', 150_000, 0), ('571', 0, 150_000)])
        regul = self.generer('regularisation', a_faire['regularisation']).data
        self.assertEqual(sorted((l['compte_numero'], l['debit'], l['credit']) for l in regul['lignes']),
                         [('421', 0, 150_000), ('571', 30_000, 0), ('622', 120_000, 0)])
        for e in [avance, regul]:
            self.assertEqual(self.agir('de', e, 'valider').status_code, 200)
        rapport = self.clients['raf'].get(f"{API}etats/projet/{self.projet_a.id}/").data
        self.assertEqual(next(l for l in rapport['lignes'] if l['code'] == '2.1')['realise'], 120_000)

    def test_chacun_voit_ses_missions(self):
        self.mission()
        self.assertEqual(len(self.clients['agent'].get(API + 'missions/').data['results']), 1)
        self.assertEqual(len(self.clients['comptable'].get(API + 'missions/').data['results']), 1)
        self.assertContains(self.action('de', self.mission(), 'rejeter'), 'motif', status_code=400)


class TresorerieTests(MoteurBase):

    def test_transfert_releve_et_rapprochement(self):
        ecriture = self.clients['comptable'].post(API + 'tresorerie/transfert/', {
            'source': self.banque, 'destination': self.caisse, 'montant': 80_000, 'date': '2026-03-05', 'piece': 'CHQ-9',
            'journal': Journal.objects.get(code='BQ').id}, format='json').data
        self.assertEqual([(l['compte_numero'], l['debit'], l['credit']) for l in ecriture['lignes']], [('571', 80_000, 0), ('521', 0, 80_000)])
        self.agir('de', ecriture, 'valider')
        comptes = {c['id']: c for c in self.clients['raf'].get(API + 'tresorerie/').data['results']}
        self.assertEqual((comptes[self.banque]['solde']['valide'], comptes[self.caisse]['solde']['valide']), (-80_000, 80_000))

        releve = "Date;Libellé;Montant\n07/03/2026;Chèque 9;-80 000\n31/03/2026;Frais de tenue de compte;-2500\n"
        fichier = SimpleUploadedFile('releve.csv', releve.encode('utf-8'))
        resultat = self.clients['comptable'].post(f"{API}tresorerie/{self.banque}/releve/", {'fichier': fichier}, format='multipart').data
        self.assertEqual((resultat['importees'], resultat['rapprochees']), (2, 1))
        fichier = SimpleUploadedFile('releve.csv', releve.encode('utf-8'))
        self.assertEqual(self.clients['comptable'].post(f"{API}tresorerie/{self.banque}/releve/", {'fichier': fichier}, format='multipart').data['importees'], 0)
        etat = self.clients['raf'].get(f"{API}tresorerie/{self.banque}/releve/").data
        self.assertEqual(([r['montant'] for r in etat['releve_non_rapproche']], etat['rapproches']), ([-2500], 1))


class EtatsTests(MoteurBase):

    def test_resultat_bilan_et_a_nouveaux(self):
        self.parametrer()
        for type_, id_ in [('facture', self.facture.id), ('paiement', self.paiement.id)]:
            self.agir('de', self.generer(type_, id_).data, 'valider')
        an = self.saisir('AN', '2026-01-01', 'AN-OUV', [(self.cpt['521'].id, 2_000_000, 0), (self.cpt['121'].id, 0, 2_000_000)]).data
        self.agir('de', an, 'valider')

        resultat = self.clients['raf'].get(API + 'etats/resultat/').data
        self.assertEqual((resultat['total_charges'], resultat['resultat']), (500_000, -500_000))
        bilan = self.clients['raf'].get(API + 'etats/bilan/').data
        self.assertTrue(bilan['equilibre'], bilan)
        self.assertEqual((bilan['total_actif'], bilan['resultat']), (1_500_000, -500_000))

        suivant = Exercice.objects.create(code='2027', debut=date(2027, 1, 1), fin=date(2027, 12, 31))
        url = f"{API}exercices/{self.exercice.id}/a-nouveaux/"
        self.assertContains(self.clients['comptable'].post(url, {'suivant': suivant.id}, format='json'), 'Clôturez', status_code=400)
        self.clients['raf'].post(f"{API}exercices/{self.exercice.id}/cloturer/")
        report = self.clients['comptable'].post(url, {'suivant': suivant.id}, format='json').data
        self.assertEqual(sorted((l['compte_numero'], l['debit'], l['credit']) for l in report['lignes']),
                         [('121', 0, 2_000_000), ('129', 500_000, 0), ('521', 1_500_000, 0)])
        self.assertEqual(self.agir('de', report, 'valider').status_code, 200)
        self.assertContains(self.clients['comptable'].post(url, {'suivant': suivant.id}, format='json'), 'déjà été générés', status_code=400)
