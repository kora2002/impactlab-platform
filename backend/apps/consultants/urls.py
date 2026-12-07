from django.urls import path
from . import views

urlpatterns = [
    path('intervenants/',                     views.IntervenantListCreateView.as_view(), name='consultants_intervenants'),
    path('intervenants/<int:pk>/',            views.IntervenantDetailView.as_view(),     name='consultants_intervenant'),
    path('intervenants/<int:pk>/cnps/',       views.CnpsView.as_view(),                  name='consultants_cnps'),
    path('points-focaux/',                    views.PointsFocauxView.as_view(),          name='consultants_points_focaux'),
    path('missions/',                         views.MissionListCreateView.as_view(),     name='consultants_missions'),
    path('missions/<int:pk>/',                views.MissionDetailView.as_view(),         name='consultants_mission'),
    path('livrables/',                        views.LivrableListCreateView.as_view(),    name='consultants_livrables'),
    path('livrables/<int:pk>/',               views.LivrableDetailView.as_view(),        name='consultants_livrable'),
    path('livrables/<int:pk>/<str:action>/',  views.LivrableActionView.as_view(),        name='consultants_livrable_action'),
    path('echeances/',                        views.EcheancesView.as_view(),             name='consultants_echeances'),
    path('honoraires/',                       views.HonorairesView.as_view(),            name='consultants_honoraires'),
    path('reglage/',                          views.ReglageView.as_view(),               name='consultants_reglage'),
]
