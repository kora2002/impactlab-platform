from django.urls import path

from . import views

urlpatterns = [
    path('signalements/', views.SignalementView.as_view()),
    path('signalements/suivi/', views.SuiviSignalementView.as_view()),
    path('signalements/message/', views.MessageSignalementView.as_view()),
    path('reglage/', views.ReglageView.as_view()),
    path('moi/', views.MoiView.as_view()),
    path('signatures/', views.SignatureView.as_view()),
    path('habilitations/', views.HabilitationListCreateView.as_view()),
    path('habilitations/<int:pk>/', views.HabilitationDetailView.as_view()),
    path('comptes/', views.ComptesView.as_view()),
    path('alertes/', views.AlerteListView.as_view()),
    path('alertes/<int:pk>/', views.AlerteDetailView.as_view()),
    path('alertes/<int:pk>/messages/', views.AlerteMessageView.as_view()),
    path('alertes/<int:pk>/pieces/', views.AlertePieceView.as_view()),
    path('alertes/<int:pk>/auditions/', views.AlerteAuditionView.as_view()),
    path('alertes/<int:pk>/<str:action>/', views.AlerteActionView.as_view()),
    path('pieces/<int:pk>/', views.PieceView.as_view()),
    path('statistiques/', views.StatistiquesView.as_view()),
    path('declarations/', views.DeclarationListCreateView.as_view()),
    path('declarations/options/', views.DeclarationOptionsView.as_view()),
    path('declarations/<int:pk>/', views.DeclarationDetailView.as_view()),
    path('campagne/', views.CampagneView.as_view()),
    path('formations/', views.FormationListCreateView.as_view()),
    path('formations/<int:pk>/', views.FormationDetailView.as_view()),
]
