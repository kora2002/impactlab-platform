from django.urls import path

from . import views

urlpatterns = [
    path('reglage/', views.ReglageView.as_view()),
    path('valeurs/', views.ValeurListCreateView.as_view()),
    path('valeurs/<int:pk>/', views.ValeurDetailView.as_view()),
    path('valeurs/<int:pk>/valider/', views.ValeurValiderView.as_view()),
    path('projets/', views.ProjetsView.as_view()),
    path('projets/<int:pk>/', views.ProjetView.as_view()),
    path('projets/<int:pk>/programmer/', views.ProgrammerView.as_view()),
    path('parametres/<int:projet>/', views.ParametresView.as_view()),
    path('resultats/', views.ResultatCreateView.as_view()),
    path('resultats/<int:pk>/', views.ResultatDetailView.as_view()),
    path('suivis/', views.SuiviListView.as_view()),
    path('suivis/<int:pk>/', views.SuiviDetailView.as_view()),
    path('enquetes/', views.EnqueteListView.as_view()),
    path('enquetes/<int:pk>/', views.EnqueteDetailView.as_view()),
    path('enquetes/<int:pk>/relancer/', views.EnqueteRelancerView.as_view()),
    path('rapport/', views.RapportView.as_view()),
]
