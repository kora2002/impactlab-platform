from django.urls import path
from . import views

urlpatterns = [
    path('criteres/',             views.CritereListCreateView.as_view(), name='inclusion_criteres'),
    path('criteres/<int:pk>/',    views.CritereDetailView.as_view(),     name='inclusion_critere'),
    path('profils/',              views.ProfilListView.as_view(),        name='inclusion_profils'),
    path('profils/<int:pk>/',     views.ProfilView.as_view(),            name='inclusion_profil'),
    path('cohortes/',             views.CohorteListView.as_view(),       name='inclusion_cohortes'),
    path('cibles/<int:pk>/',      views.CibleView.as_view(),             name='inclusion_cible'),
    path('tableau-de-bord/',      views.TableauDeBordView.as_view(),     name='inclusion_tableau_de_bord'),
]
