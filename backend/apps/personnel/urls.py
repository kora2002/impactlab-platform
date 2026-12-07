from django.urls import path
from . import views

urlpatterns = [
    path('moi/',                                views.MoiView.as_view(),               name='personnel_moi'),
    path('agents/',                             views.AgentListCreateView.as_view(),   name='personnel_agents'),
    path('agents/<int:pk>/',                    views.AgentDetailView.as_view(),       name='personnel_agent'),
    path('contrats/',                           views.ContratCreateView.as_view(),     name='personnel_contrats'),
    path('contrats/<int:pk>/',                  views.ContratDetailView.as_view(),     name='personnel_contrat'),
    path('pieces/',                             views.PieceCreateView.as_view(),       name='personnel_pieces'),
    path('pieces/<int:pk>/',                    views.PieceDetailView.as_view(),       name='personnel_piece'),
    path('ajustements/',                        views.AjustementCreateView.as_view(),  name='personnel_ajustements'),
    path('ajustements/<int:pk>/',               views.AjustementDetailView.as_view(),  name='personnel_ajustement'),
    path('feuilles/',                           views.FeuilleListCreateView.as_view(), name='personnel_feuilles'),
    path('feuilles/<int:pk>/',                  views.FeuilleDetailView.as_view(),     name='personnel_feuille'),
    path('feuilles/<int:pk>/<str:action>/',     views.FeuilleActionView.as_view(),     name='personnel_feuille_action'),
    path('projets/',                            views.ProjetsView.as_view(),           name='personnel_projets'),
    path('lignes/',                           views.LigneCreateView.as_view(),       name='personnel_lignes'),
    path('lignes/<int:pk>/',                    views.LigneDetailView.as_view(),       name='personnel_ligne'),
    path('absences/',                           views.AbsenceListCreateView.as_view(), name='personnel_absences'),
    path('absences/<int:pk>/<str:action>/',     views.AbsenceActionView.as_view(),     name='personnel_absence_action'),
    path('calendrier/',                         views.CalendrierView.as_view(),        name='personnel_calendrier'),
    path('imputation/',                         views.ImputationView.as_view(),        name='personnel_imputation'),
    path('reglage/',                            views.ReglageView.as_view(),           name='personnel_reglage'),
]
