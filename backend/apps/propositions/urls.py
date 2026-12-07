from django.urls import path
from . import views

urlpatterns = [
    path('modeles/',                            views.ModeleListCreateView.as_view(),        name='propositions_modeles'),
    path('modeles/<int:pk>/',                   views.ModeleDetailView.as_view(),            name='propositions_modele'),
    path('sections-modele/',                    views.SectionModeleListCreateView.as_view(), name='propositions_sections_modele'),
    path('sections-modele/<int:pk>/',           views.SectionModeleDetailView.as_view(),     name='propositions_section_modele'),
    path('contenus/',                           views.ContenuListCreateView.as_view(),       name='propositions_contenus'),
    path('contenus/<int:pk>/',                  views.ContenuDetailView.as_view(),           name='propositions_contenu'),
    path('choix/',                              views.ChoixView.as_view(),                   name='propositions_choix'),
    path('propositions/',                       views.PropositionListCreateView.as_view(),   name='propositions_propositions'),
    path('propositions/<int:pk>/',              views.PropositionDetailView.as_view(),       name='propositions_proposition'),
    path('propositions/<int:pk>/<str:action>/', views.PropositionActionView.as_view(),       name='propositions_proposition_action'),
    path('sections/<int:pk>/',                  views.SectionDetailView.as_view(),           name='propositions_section'),
    path('sections/<int:pk>/<str:action>/',     views.SectionActionView.as_view(),           name='propositions_section_action'),
    path('lignes/',                             views.LigneListCreateView.as_view(),         name='propositions_lignes'),
    path('lignes/<int:pk>/',                    views.LigneDetailView.as_view(),             name='propositions_ligne'),
    path('criteres/',                           views.CritereListCreateView.as_view(),       name='propositions_criteres'),
    path('criteres/<int:pk>/',                  views.CritereDetailView.as_view(),           name='propositions_critere'),
]
