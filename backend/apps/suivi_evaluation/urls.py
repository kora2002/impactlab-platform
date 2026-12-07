from django.urls import path
from . import views

urlpatterns = [
    path('tableau-de-bord/',               views.TableauDeBordView.as_view(),        name='se_tableau_de_bord'),
    path('projets/<int:pk>/',              views.ProjetSEView.as_view(),             name='se_projet'),

    # ── Plan de suivi-évaluation ──
    path('plans/',                         views.PlanCreateView.as_view(),           name='se_plans'),
    path('plans/<int:pk>/',                views.PlanDetailView.as_view(),           name='se_plan'),
    path('plans/<int:pk>/generer-lignes/', views.GenererLignesView.as_view(),        name='se_generer_lignes'),
    path('plans/<int:pk>/<str:action>/',   views.PlanTransitionView.as_view(),       name='se_plan_transition'),
    path('lignes/',                        views.LigneCreateView.as_view(),          name='se_lignes'),
    path('lignes/<int:pk>/',               views.LigneDetailView.as_view(),          name='se_ligne'),

    # ── Calendrier d'évaluation ──
    path('echeances/',                     views.EcheanceListView.as_view(),         name='se_echeances'),
    path('echeances/generer/',             views.GenererCalendrierView.as_view(),    name='se_generer_calendrier'),
    path('echeances/<int:pk>/',            views.EcheanceDetailView.as_view(),       name='se_echeance'),

    # ── Évaluations, réponse de la Direction, retours ──
    path('evaluations/',                   views.EvaluationListCreateView.as_view(), name='se_evaluations'),
    path('evaluations/<int:pk>/',          views.EvaluationDetailView.as_view(),     name='se_evaluation'),
    path('recommandations/',               views.RecommandationCreateView.as_view(), name='se_recommandations'),
    path('recommandations/<int:pk>/',      views.RecommandationDetailView.as_view(), name='se_recommandation'),
    path('retours/',                       views.RetourListCreateView.as_view(),     name='se_retours'),
    path('retours/<int:pk>/',              views.RetourDetailView.as_view(),         name='se_retour'),
]
