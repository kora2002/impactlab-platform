from django.urls import path

from . import views

urlpatterns = [
    path('options/',                          views.OptionsView.as_view(),      name='pilotage_options'),
    path('tableaux/',                         views.TableauxView.as_view(),     name='pilotage_tableaux'),
    path('tableaux/<str:code>/<str:fichier>/', views.ExportView.as_view(),      name='pilotage_export'),
    path('rapports/<str:code>/',              views.RapportView.as_view(),      name='pilotage_rapport'),
    path('impact/',                           views.ImpactPublicView.as_view(), name='pilotage_impact_public'),
]
