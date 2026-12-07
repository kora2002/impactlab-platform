from django.urls import path
from . import views

urlpatterns = [
    path('benevoles/',                  views.BenevoleListCreateView.as_view(),    name='benevoles_benevoles'),
    path('benevoles/<int:pk>/',         views.BenevoleDetailView.as_view(),        name='benevoles_benevole'),
    path('affectations/',               views.AffectationListCreateView.as_view(), name='benevoles_affectations'),
    path('affectations/<int:pk>/',      views.AffectationDetailView.as_view(),     name='benevoles_affectation'),
    path('pointages/',                  views.PointageListCreateView.as_view(),    name='benevoles_pointages'),
    path('pointages/<int:pk>/',         views.PointageDetailView.as_view(),        name='benevoles_pointage'),
    path('indemnites/',                 views.IndemniteListCreateView.as_view(),   name='benevoles_indemnites'),
    path('indemnites/<int:pk>/',        views.IndemniteDetailView.as_view(),       name='benevoles_indemnite'),
    path('alertes/',                    views.AlertesView.as_view(),               name='benevoles_alertes'),
    path('valorisation/',               views.ValorisationView.as_view(),          name='benevoles_valorisation'),
    path('attestation/<int:pk>/',       views.AttestationView.as_view(),           name='benevoles_attestation'),
    path('reglage/',                    views.ReglageView.as_view(),               name='benevoles_reglage'),
]
