from django.urls import path

from . import views

urlpatterns = [
    path('choix/',                            views.ChoixView.as_view(),                name='workflows_choix'),
    path('notes/',                            views.NoteListCreateView.as_view(),       name='workflows_notes'),
    path('procedures/',                       views.ProcedureListCreateView.as_view(),  name='workflows_procedures'),
    path('procedures/<int:pk>/',              views.ProcedureDetailView.as_view(),      name='workflows_procedure'),
    path('aide/<slug:code>/',                 views.AideView.as_view(),                 name='workflows_aide'),
    path('circuits/',                         views.CircuitListCreateView.as_view(),    name='workflows_circuits'),
    path('circuits/<int:pk>/',                views.CircuitDetailView.as_view(),        name='workflows_circuit'),
    path('etapes/',                           views.EtapeCreateView.as_view(),          name='workflows_etapes'),
    path('etapes/<int:pk>/',                  views.EtapeDetailView.as_view(),          name='workflows_etape'),
    path('delegations/',                      views.DelegationListCreateView.as_view(), name='workflows_delegations'),
    path('delegations/<int:pk>/',             views.DelegationDetailView.as_view(),     name='workflows_delegation'),
    path('demandes/',                         views.DemandeListCreateView.as_view(),    name='workflows_demandes'),
    path('demandes/<int:pk>/',                views.DemandeDetailView.as_view(),        name='workflows_demande'),
    path('demandes/<int:pk>/<str:decision>/', views.DemandeDecisionView.as_view(),      name='workflows_decision'),
    path('modeles/',                          views.ModeleListCreateView.as_view(),     name='workflows_modeles'),
    path('modeles/<int:pk>/',                 views.ModeleDetailView.as_view(),         name='workflows_modele'),
    path('journal/',                          views.JournalListView.as_view(),          name='workflows_journal'),
    path('indicateurs/',                      views.IndicateursView.as_view(),          name='workflows_indicateurs'),
]
