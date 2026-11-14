from django.urls import path
from . import views

urlpatterns = [
    path('rounds/',             views.RoundsView.as_view(),          name='conductor_rounds'),
    path('synthese/',           views.SyntheseView.as_view(),        name='conductor_synthese'),
    path('jl/',                 views.ClassementJLView.as_view(),    name='conductor_classement_jl'),
    path('jl/<int:pk>/',        views.FicheJLView.as_view(),         name='conductor_fiche_jl'),
    path('jp/',                 views.ListeJPView.as_view(),         name='conductor_liste_jp'),
    path('jp/<int:pk>/',        views.FicheJPView.as_view(),         name='conductor_fiche_jp'),
    path('alertes/',            views.AlertesView.as_view(),         name='conductor_alertes'),
    path('doublons/',           views.DoublonsView.as_view(),        name='conductor_doublons'),
    path('historique/',         views.HistoriqueView.as_view(),      name='conductor_historique'),
    path('import/',             views.ImportView.as_view(),          name='conductor_import'),
    path('imports/',            views.ImportsView.as_view(),         name='conductor_imports'),
    path('modele/<str:table>/', views.ModeleView.as_view(),          name='conductor_modele'),
    path('cibles/',             views.CibleListCreateView.as_view(), name='conductor_cibles'),
    path('cibles/<int:pk>/',    views.CibleDetailView.as_view(),     name='conductor_cible'),
]
