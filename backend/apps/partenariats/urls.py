from django.urls import path

from . import views

urlpatterns = [
    path('reglage/',                           views.ReglageView.as_view(),              name='partenariats_reglage'),
    path('modeles/',                           views.ModeleListCreateView.as_view(),     name='partenariats_modeles'),
    path('modeles/<int:pk>/',                  views.ModeleDetailView.as_view(),         name='partenariats_modele'),
    path('choix/',                             views.ChoixView.as_view(),                name='partenariats_choix'),
    path('partenaires/',                       views.PartenaireListCreateView.as_view(), name='partenaires'),
    path('partenaires/<int:pk>/',              views.PartenaireDetailView.as_view(),     name='partenaire'),
    path('partenaires/<int:pk>/vue360/',       views.Vue360View.as_view(),               name='partenaire_vue360'),
    path('partenaires/<int:pk>/<str:action>/', views.PartenaireActionView.as_view(),     name='partenaire_action'),
    path('contacts/',                          views.ContactCreateView.as_view(),        name='partenariats_contacts'),
    path('contacts/<int:pk>/',                 views.ContactDetailView.as_view(),        name='partenariats_contact'),
    path('interactions/',                      views.InteractionCreateView.as_view(),    name='partenariats_interactions'),
    path('interactions/<int:pk>/',             views.InteractionDetailView.as_view(),    name='partenariats_interaction'),
    path('verifications/<int:pk>/',            views.VerificationDetailView.as_view(),   name='partenariats_verification'),
    path('capacites/<int:pk>/',                views.CapaciteDetailView.as_view(),       name='partenariats_capacite'),
    path('evaluations/',                       views.EvaluationCreateView.as_view(),     name='partenariats_evaluations'),
    path('conventions/',                       views.ConventionListCreateView.as_view(), name='conventions'),
    path('conventions/<int:pk>/',              views.ConventionDetailView.as_view(),     name='convention'),
    path('conventions/<int:pk>/<str:action>/', views.ConventionActionView.as_view(),     name='convention_action'),
    path('obligations/',                       views.ObligationCreateView.as_view(),     name='partenariats_obligations'),
    path('obligations/<int:pk>/',              views.ObligationDetailView.as_view(),     name='partenariats_obligation'),
    path('obligations/<int:pk>/verifier/',     views.ObligationVerifierView.as_view(),   name='partenariats_verifier'),
    path('avenants/',                          views.AvenantCreateView.as_view(),        name='partenariats_avenants'),
    path('tranches/',                          views.TrancheCreateView.as_view(),        name='partenariats_tranches'),
    path('tranches/<int:pk>/',                 views.TrancheDetailView.as_view(),        name='partenariats_tranche'),
    path('tranches/<int:pk>/verser/',          views.TrancheVerserView.as_view(),        name='partenariats_verser'),
    path('echeances/',                         views.EcheancesView.as_view(),            name='partenariats_echeances'),
]
