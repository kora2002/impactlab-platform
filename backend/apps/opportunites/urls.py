from django.urls import path

from . import views

urlpatterns = [
    path('reglage/',                        views.ReglageView.as_view(),               name='opportunites_reglage'),
    path('criteres/',                       views.CritereListCreateView.as_view(),     name='opportunites_criteres'),
    path('criteres/<int:pk>/',              views.CritereDetailView.as_view(),         name='opportunites_critere'),
    path('sources/',                        views.SourceListCreateView.as_view(),      name='opportunites_sources'),
    path('sources/<int:pk>/',               views.SourceDetailView.as_view(),          name='opportunites_source'),
    path('choix/',                          views.ChoixView.as_view(),                 name='opportunites_choix'),
    path('opportunites/',                   views.OpportuniteListCreateView.as_view(), name='opportunites'),
    path('opportunites/<int:pk>/',          views.OpportuniteDetailView.as_view(),     name='opportunite'),
    path('opportunites/<int:pk>/<str:action>/', views.OpportuniteActionView.as_view(), name='opportunite_action'),
    path('notes/<int:pk>/',                 views.NoteDetailView.as_view(),            name='opportunites_note'),
    path('avis/',                           views.AvisCreateView.as_view(),            name='opportunites_avis'),
    path('taches/',                         views.TacheCreateView.as_view(),           name='opportunites_taches'),
    path('taches/<int:pk>/',                views.TacheDetailView.as_view(),           name='opportunites_tache'),
    path('partenaires/',                    views.PartenaireCreateView.as_view(),      name='opportunites_partenaires'),
    path('partenaires/<int:pk>/',           views.PartenaireDetailView.as_view(),      name='opportunites_partenaire'),
    path('evenements/',                     views.EvenementCreateView.as_view(),       name='opportunites_evenements'),
    path('evenements/<int:pk>/',            views.EvenementDetailView.as_view(),       name='opportunites_evenement'),
    path('pieces/',                         views.PieceListCreateView.as_view(),       name='opportunites_pieces'),
    path('pieces/<int:pk>/',                views.PieceDetailView.as_view(),           name='opportunites_piece'),
    path('alertes/',                        views.AlertesView.as_view(),               name='opportunites_alertes'),
    path('pipeline/',                       views.PipelineView.as_view(),              name='opportunites_pipeline'),
]
