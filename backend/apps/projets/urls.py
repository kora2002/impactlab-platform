from django.urls import path
from . import views

urlpatterns = [
    # ── Projets ──
    path('',                             views.ProjetListCreateView.as_view(),      name='projets'),
    path('<int:pk>/',                    views.ProjetDetailView.as_view(),          name='projet'),
    path('actions-du-plan/',             views.ActionsDuPlanView.as_view(),         name='projets_actions_du_plan'),
    path('intervenants/',                views.IntervenantListCreateView.as_view(), name='projets_intervenants'),
    path('intervenants/<int:pk>/',       views.IntervenantDetailView.as_view(),     name='projets_intervenant'),

    # ── Activités et tâches ──
    path('activites/',                   views.ActiviteCreateView.as_view(),        name='projets_activites'),
    path('activites/<int:pk>/',          views.ActiviteDetailView.as_view(),        name='projets_activite'),
    path('activites/<int:pk>/cloturer/', views.ClotureView.as_view(),               name='projets_cloture'),
    path('taches/',                      views.TacheCreateView.as_view(),           name='projets_taches'),
    path('taches/<int:pk>/',             views.TacheDetailView.as_view(),           name='projets_tache'),

    # ── Tranches des conventions ──
    path('tranches/',                    views.TrancheCreateView.as_view(),         name='projets_tranches'),
    path('tranches/<int:pk>/',           views.TrancheDetailView.as_view(),         name='projets_tranche'),
]
