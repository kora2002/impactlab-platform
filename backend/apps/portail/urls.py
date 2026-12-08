from django.urls import path

from . import views as v

urlpatterns = [
    path('choix/', v.ChoixView.as_view(), name='portail_choix'),
    # Applications clientes et lecture par les plateformes (M24-01)
    path('applications/', v.ApplicationListView.as_view(), name='portail_applications'),
    path('applications/<int:pk>/revoquer/', v.ApplicationRevoquerView.as_view(), name='portail_application_revoquer'),
    path('donnees/<str:objet>/', v.DonneesView.as_view(), name='portail_donnees'),
    # Webhooks (M24-02)
    path('abonnements/', v.AbonnementListView.as_view(), name='portail_abonnements'),
    path('abonnements/<int:pk>/', v.AbonnementDetailView.as_view(), name='portail_abonnement'),
    path('abonnements/<int:pk>/tester/', v.AbonnementTesterView.as_view(), name='portail_abonnement_tester'),
    path('envois/', v.EnvoiListView.as_view(), name='portail_envois'),
    # Registre des bénéficiaires (M24-03)
    path('registre/', v.RegistreView.as_view(), name='portail_registre'),
    path('registre/<int:pk>/', v.RegistreDetailView.as_view(), name='portail_registre_fiche'),
    path('registre/<int:pk>/consentement/', v.ConsentementView.as_view(), name='portail_consentement'),
    path('registre/<int:pk>/identifiants/', v.IdentifiantView.as_view(), name='portail_identifiants'),
    path('identifiants/<int:pk>/', v.IdentifiantDetailView.as_view(), name='portail_identifiant'),
    path('doublons/', v.DoublonsView.as_view(), name='portail_doublons'),
    path('fusions/', v.FusionView.as_view(), name='portail_fusions'),
    # Comptes du portail et leur espace (M24-04, M24-05)
    path('comptes/', v.CompteListView.as_view(), name='portail_comptes'),
    path('comptes/<int:pk>/', v.CompteDetailView.as_view(), name='portail_compte'),
    path('fiches/<str:espace>/', v.FichesView.as_view(), name='portail_fiches'),
    path('espace/', v.EspaceView.as_view(), name='portail_espace'),
    path('espace/paiements/', v.EspacePaiementsView.as_view(), name='portail_espace_paiements'),
    path('espace/paiements/<int:pk>/simuler/', v.EspaceSimulerView.as_view(), name='portail_espace_simuler'),
    path('paiements/', v.PaiementListView.as_view(), name='portail_paiements'),
    # Import et export (M24-06)
    path('export/<str:objet>/<str:extension>/', v.ExportView.as_view(), name='portail_export'),
    path('import/beneficiaires/', v.ImportView.as_view(), name='portail_import'),
]
