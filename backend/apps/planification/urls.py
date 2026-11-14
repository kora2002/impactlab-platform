from django.urls import path
from . import views

urlpatterns = [
    # ── Plan stratégique et sa structure ──
    path('plans/',                      views.PlanListCreateView.as_view(),   name='planification_plans'),
    path('plans/<int:pk>/',             views.PlanDetailView.as_view(),       name='planification_plan'),
    path('objectifs/',                  views.ObjectifCreateView.as_view(),   name='planification_objectifs'),
    path('objectifs/<int:pk>/',         views.ObjectifDetailView.as_view(),   name='planification_objectif'),
    path('axes/',                       views.AxeCreateView.as_view(),        name='planification_axes'),
    path('axes/<int:pk>/',              views.AxeDetailView.as_view(),        name='planification_axe'),
    path('actions/',                    views.ActionCreateView.as_view(),     name='planification_actions'),
    path('actions/<int:pk>/',           views.ActionDetailView.as_view(),     name='planification_action'),
    path('indicateurs/',                views.IndicateurCreateView.as_view(), name='planification_indicateurs'),
    path('indicateurs/<int:pk>/',       views.IndicateurDetailView.as_view(), name='planification_indicateur'),

    # ── Matrice d'actions budgétisée ──
    path('plans/<int:pk>/mab/',         views.MabView.as_view(),              name='planification_mab'),
    path('plans/<int:pk>/mab/export/',  views.MabExportView.as_view(),        name='planification_mab_export'),
    path('budgets/',                    views.BudgetView.as_view(),           name='planification_budgets'),
    path('cibles/',                     views.CibleView.as_view(),            name='planification_cibles'),

    # ── PTBA ──
    path('ptbas/',                      views.PtbaListCreateView.as_view(),   name='planification_ptbas'),
    path('ptbas/<int:pk>/',             views.PtbaDetailView.as_view(),       name='planification_ptba'),
    path('ptbas/<int:pk>/export/',      views.PtbaExportView.as_view(),       name='planification_ptba_export'),
    path('lignes-ptba/<int:pk>/',       views.LignePtbaView.as_view(),        name='planification_ligne_ptba'),
]
