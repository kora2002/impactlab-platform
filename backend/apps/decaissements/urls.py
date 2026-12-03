from django.urls import path

from . import views

urlpatterns = [
    path('projets/',                           views.ProjetsView.as_view(),               name='decaissements_projets'),
    path('lignes/',                            views.LigneListCreateView.as_view(),       name='decaissements_lignes'),
    path('lignes/<int:pk>/',                   views.LigneDetailView.as_view(),           name='decaissements_ligne'),
    path('requisitions/',                      views.RequisitionListCreateView.as_view(), name='decaissements_requisitions'),
    path('requisitions/compteurs/',            views.RequisitionCompteursView.as_view(),  name='decaissements_requisitions_compteurs'),
    path('requisitions/<int:pk>/',             views.RequisitionDetailView.as_view(),     name='decaissements_requisition'),
    path('requisitions/<int:pk>/offres/',      views.OffreCreateView.as_view(),           name='decaissements_offres'),
    path('requisitions/<int:pk>/<str:action>/', views.RequisitionActionView.as_view(),    name='decaissements_action'),
    path('offres/<int:pk>/',                   views.OffreDeleteView.as_view(),           name='decaissements_offre'),
    path('fournisseurs/',                      views.FournisseurListCreateView.as_view(), name='decaissements_fournisseurs'),
    path('fournisseurs/<int:pk>/',             views.FournisseurDetailView.as_view(),     name='decaissements_fournisseur'),
    path('caisse/',                            views.CaisseView.as_view(),                name='decaissements_caisse'),
    path('a-traiter/',                         views.ATraiterView.as_view(),              name='decaissements_a_traiter'),
    path('cockpit/',                           views.CockpitView.as_view(),               name='decaissements_cockpit'),
]
