from django.urls import path

from . import views

urlpatterns = [
    path('',                         views.EntiteListCreateView.as_view(), name='entites'),
    path('comptes/',                 views.ComptesView.as_view(),          name='entites_comptes'),
    path('projets/',                 views.ProjetsView.as_view(),          name='entites_projets'),
    path('comparatif/',              views.ComparatifView.as_view(),       name='entites_comparatif'),
    path('<int:pk>/',                views.EntiteDetailView.as_view(),     name='entite'),
    path('<int:pk>/<str:action>/',   views.EquipeView.as_view(),           name='entite_equipe'),
]
