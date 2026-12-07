from django.urls import path
from . import views

urlpatterns = [
    path('donateurs/',                      views.DonateurListCreateView.as_view(), name='dons_donateurs'),
    path('donateurs/<int:pk>/',             views.DonateurDetailView.as_view(),     name='dons_donateur'),
    path('dons/',                           views.DonListCreateView.as_view(),      name='dons_dons'),
    path('dons/<int:pk>/',                  views.DonDetailView.as_view(),          name='dons_don'),
    path('dons/<int:pk>/<str:action>/',     views.DonControleView.as_view(),        name='dons_controle'),
    path('synthese/',                       views.SyntheseView.as_view(),           name='dons_synthese'),
    path('registre/',                       views.RegistreView.as_view(),           name='dons_registre'),
    path('attestation/<int:donateur>/<int:annee>/', views.AttestationView.as_view(), name='dons_attestation'),
    path('reglage/',                        views.ReglageView.as_view(),            name='dons_reglage'),
]
