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
    path('requisitions/<int:pk>/impression/',  views.RequisitionImpressionView.as_view(), name='decaissements_requisition_impression'),
    path('requisitions/<int:pk>/fiche/',       views.RequisitionFicheView.as_view(),      name='decaissements_requisition_fiche'),
    path('requisitions/<int:pk>/<str:action>/', views.RequisitionActionView.as_view(),    name='decaissements_action'),
    path('offres/<int:pk>/',                   views.OffreDeleteView.as_view(),           name='decaissements_offre'),
    path('fournisseurs/',                      views.FournisseurListCreateView.as_view(), name='decaissements_fournisseurs'),
    path('fournisseurs/<int:pk>/',             views.FournisseurDetailView.as_view(),     name='decaissements_fournisseur'),
    path('caisse/',                            views.CaisseView.as_view(),                name='decaissements_caisse'),
    path('a-traiter/',                         views.ATraiterView.as_view(),              name='decaissements_a_traiter'),
    path('cockpit/',                           views.CockpitView.as_view(),               name='decaissements_cockpit'),
    # Fiche de suivi et de justification des dépenses (CDC §8.5)
    path('fiches/',                            views.FicheListView.as_view(),             name='decaissements_fiches'),
    path('tresorerie/',                        views.ComptesTresorerieView.as_view(),     name='decaissements_tresorerie'),
    path('etats/justifications/',              views.EtatJustificationsView.as_view(),    name='decaissements_etat_justifications'),
    path('fiches/<int:pk>/',                   views.FicheDetailView.as_view(),           name='decaissements_fiche'),
    path('fiches/<int:pk>/lignes/',            views.FicheLigneView.as_view(),            name='decaissements_fiche_lignes'),
    path('fiches/<int:pk>/complements/',       views.FicheComplementView.as_view(),       name='decaissements_fiche_complements'),
    path('fiches/<int:pk>/retours/',           views.FicheRetourView.as_view(),           name='decaissements_fiche_retours'),
    path('fiches/<int:pk>/<str:action>/',      views.FicheActionView.as_view(),           name='decaissements_fiche_action'),
    path('lignes-depense/<int:pk>/',           views.LigneDepenseDeleteView.as_view(),    name='decaissements_ligne_depense'),
    path('retours/<int:pk>/confirmer/',        views.RetourConfirmerView.as_view(),       name='decaissements_retour_confirmer'),
]
