from django.urls import path
from . import views

urlpatterns = [
    path('membres/',                        views.MembreListCreateView.as_view(),   name='membres_membres'),
    path('membres/<int:pk>/',               views.MembreDetailView.as_view(),       name='membres_membre'),
    path('membres/<int:pk>/<str:action>/',  views.MembreActionView.as_view(),       name='membres_action'),
    path('paiements/',                      views.PaiementCreateView.as_view(),     name='membres_paiements'),
    path('paiements/<int:pk>/',             views.PaiementDetailView.as_view(),     name='membres_paiement'),
    path('sanctions/',                      views.SanctionListCreateView.as_view(), name='membres_sanctions'),
    path('sanctions/<int:pk>/',             views.SanctionDetailView.as_view(),     name='membres_sanction'),
    path('sanctions/<int:pk>/<str:action>/', views.SanctionActionView.as_view(),    name='membres_sanction_action'),
    path('baremes/',                        views.BaremeListView.as_view(),         name='membres_baremes'),
    path('baremes/<int:annee>/',            views.BaremeView.as_view(),             name='membres_bareme'),
    path('cotisations/',                    views.CotisationsView.as_view(),        name='membres_cotisations'),
    path('votants/',                        views.VotantsView.as_view(),            name='membres_votants'),
]
