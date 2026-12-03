from django.test import TestCase
from rest_framework.test import APIClient

from .models import Utilisateur

API = '/api/users/'
MDP = 'Provisoire-2026!'


class EquipeTests(TestCase):
    """La page Équipe : seule la Direction gère les comptes, et personne ne s'attribue un rôle."""

    def setUp(self):
        self.de = Utilisateur.objects.create_user('de', password=MDP, role='direction')
        self.agent = Utilisateur.objects.create_user('agent', password=MDP, role='terrain')
        self.clients = {}
        for nom, utilisateur in [('de', self.de), ('agent', self.agent)]:
            self.clients[nom] = APIClient()
            self.clients[nom].force_authenticate(utilisateur)

    def test_seule_la_direction_gere_l_equipe(self):
        agent = self.clients['agent']
        self.assertEqual(agent.get(API).status_code, 403)
        self.assertEqual(agent.post(API + 'creer/', {'username': 'x', 'password': MDP, 'role': 'direction'}).status_code, 403)
        self.assertEqual(agent.patch(f'{API}{self.agent.id}/', {'role': 'direction'}).status_code, 403)

    def test_personne_ne_change_son_propre_role_par_le_profil(self):
        self.clients['agent'].put(API + 'profil/', {'role': 'direction', 'is_active': False, 'telephone': '0700'})
        self.agent.refresh_from_db()
        self.assertEqual((self.agent.role, self.agent.is_active, self.agent.telephone), ('terrain', True, '0700'))

    def test_la_direction_cree_change_le_role_desactive_et_reinitialise(self):
        de = self.clients['de']
        cree = de.post(API + 'creer/', {'username': 'raf', 'password': MDP, 'first_name': 'Awa', 'last_name': 'Koné', 'role': 'finances'})
        self.assertEqual(cree.status_code, 201, cree.data)
        raf = Utilisateur.objects.get(username='raf')
        self.assertEqual(de.patch(f'{API}{raf.id}/', {'password': 'Nouveau-Provisoire-7'}).status_code, 200)
        self.assertEqual(de.patch(f'{API}{raf.id}/', {'is_active': False}).status_code, 200)
        self.assertEqual(de.patch(f'{API}{raf.id}/', {'role': 'direction'}).status_code, 200)
        # Devenu membre de la Direction, son compte ne se gère plus que par l'administrateur
        self.assertEqual(de.patch(f'{API}{raf.id}/', {'is_active': True}).status_code, 400)
        raf.refresh_from_db()
        self.assertEqual((raf.role, raf.is_active), ('direction', False))
        self.assertTrue(raf.check_password('Nouveau-Provisoire-7'))
        # Un compte désactivé ne peut plus se connecter
        self.assertEqual(APIClient().post(API + 'login/', {'username': 'raf', 'password': 'Nouveau-Provisoire-7'}).status_code, 401)

    def test_mot_de_passe_trop_faible_refuse(self):
        self.assertEqual(self.clients['de'].patch(f'{API}{self.agent.id}/', {'password': '1234'}).status_code, 400)

    def test_un_compte_direction_ne_se_gere_que_par_l_administrateur(self):
        pca = Utilisateur.objects.create_user('pca', password=MDP, role='direction')
        self.assertEqual(self.clients['de'].patch(f'{API}{pca.id}/', {'password': 'Prise-De-Controle-9'}).status_code, 400)
        admin = APIClient()
        admin.force_authenticate(Utilisateur.objects.create_superuser('admin', password=MDP, role='direction'))
        self.assertEqual(admin.patch(f'{API}{pca.id}/', {'password': 'Nouveau-Provisoire-8'}).status_code, 200)

    def test_reinitialiser_le_mot_de_passe_ferme_les_sessions(self):
        jeton = APIClient().post(API + 'login/', {'username': 'agent', 'password': MDP}).data['access']
        session = APIClient()
        session.credentials(HTTP_AUTHORIZATION=f'Bearer {jeton}')
        self.assertEqual(session.get(API + 'profil/').status_code, 200)
        self.clients['de'].patch(f'{API}{self.agent.id}/', {'password': 'Nouveau-Provisoire-7'})
        self.assertEqual(session.get(API + 'profil/').status_code, 401)

    def test_la_direction_ne_s_enferme_pas_dehors(self):
        de = self.clients['de']
        self.assertEqual(de.patch(f'{API}{self.de.id}/', {'is_active': False}).status_code, 400)
        self.assertEqual(de.patch(f'{API}{self.de.id}/', {'role': 'terrain'}).status_code, 400)
        self.assertEqual(de.patch(f'{API}{self.de.id}/', {'telephone': '0101'}).status_code, 200)
