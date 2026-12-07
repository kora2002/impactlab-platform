from django.urls import path
from . import views

urlpatterns = [
    # ── Référentiel ──
    path('categories/',             views.CategorieListCreateView.as_view(),      name='risques_categories'),
    path('categories/<int:pk>/',    views.CategorieDetailView.as_view(),          name='risques_categorie'),
    path('politiques/',             views.PolitiqueListCreateView.as_view(),      name='risques_politiques'),
    path('politiques/<int:pk>/',    views.PolitiqueDetailView.as_view(),          name='risques_politique'),
    path('seuils/',                 views.SeuilView.as_view(),                    name='risques_seuils'),
    path('resolutions/',            views.ResolutionsView.as_view(),              name='risques_resolutions'),

    # ── Registre et cartographie ──
    path('risques/',                views.RisqueListCreateView.as_view(),         name='risques_risques'),
    path('risques/<int:pk>/',       views.RisqueDetailView.as_view(),             name='risques_risque'),
    path('evaluations/',            views.EvaluationCreateView.as_view(),         name='risques_evaluations'),
    path('evaluations/<int:pk>/',   views.EvaluationDetailView.as_view(),         name='risques_evaluation'),
    path('actions/',                views.ActionCreateView.as_view(),             name='risques_actions'),
    path('actions/<int:pk>/',       views.ActionDetailView.as_view(),             name='risques_action'),
    path('carte/',                  views.CarteView.as_view(),                    name='risques_carte'),

    # ── Incidents, recommandations d'audit, rapport au CA ──
    path('incidents/',              views.IncidentListCreateView.as_view(),       name='risques_incidents'),
    path('incidents/<int:pk>/',     views.IncidentDetailView.as_view(),           name='risques_incident'),
    path('recommandations/',        views.RecommandationListCreateView.as_view(), name='risques_recommandations'),
    path('recommandations/<int:pk>/', views.RecommandationDetailView.as_view(),   name='risques_recommandation'),
    path('rapport/',                views.RapportView.as_view(),                  name='risques_rapport'),
    path('rapport/export/',         views.RapportExportView.as_view(),            name='risques_rapport_export'),
]
