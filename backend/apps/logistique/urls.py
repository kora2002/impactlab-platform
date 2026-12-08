from django.urls import path

from . import views as v

urlpatterns = [
    path('comptes/', v.ComptesView.as_view()),
    path('courriers/', v.CourrierListCreateView.as_view()),
    path('courriers/<int:pk>/', v.CourrierDetailView.as_view()),
    path('courriers/<int:pk>/fichier/', v.CourrierFichierView.as_view()),
    path('courriers/<int:pk>/<str:action>/', v.CourrierActionView.as_view()),
    path('visites/', v.VisiteListCreateView.as_view()),
    path('visites/<int:pk>/', v.VisiteDetailView.as_view()),
    path('rubriques/', v.RubriqueListCreateView.as_view()),
    path('rubriques/<int:pk>/', v.RubriqueDetailView.as_view()),
    path('archives/', v.ArchiveListCreateView.as_view()),
    path('archives/<int:pk>/', v.ArchiveDetailView.as_view()),
    path('archives/<int:pk>/versions/', v.VersionCreateView.as_view()),
    path('versions/<int:pk>/fichier/', v.VersionFichierView.as_view()),
    path('bareme/', v.BaremeListCreateView.as_view()),
    path('bareme/<int:pk>/', v.BaremeDetailView.as_view()),
    path('missions/', v.MissionListCreateView.as_view()),
    path('missions/<int:pk>/', v.MissionDetailView.as_view()),
    path('missions/<int:pk>/visa/', v.MissionVisaView.as_view()),
    path('articles/', v.ArticleListCreateView.as_view()),
    path('articles/<int:pk>/', v.ArticleDetailView.as_view()),
    path('mouvements/', v.MouvementCreateView.as_view()),
    path('immobilisations/', v.ImmobilisationListCreateView.as_view()),
    path('immobilisations/<int:pk>/', v.ImmobilisationDetailView.as_view()),
    path('ressources/', v.RessourceListCreateView.as_view()),
    path('ressources/<int:pk>/', v.RessourceDetailView.as_view()),
    path('reservations/', v.ReservationListCreateView.as_view()),
    path('reservations/<int:pk>/', v.ReservationDetailView.as_view()),
]
