from django.urls import path
from . import views

urlpatterns = [
    path('tableau-de-bord/',            views.TableauDeBordView.as_view(),    name='gouvernance_tableau_de_bord'),

    # ── Organes et mandats ──
    path('organes/',                    views.OrganeListCreateView.as_view(), name='gouvernance_organes'),
    path('organes/<int:pk>/',           views.OrganeDetailView.as_view(),     name='gouvernance_organe'),
    path('mandats/',                    views.MandatListCreateView.as_view(), name='gouvernance_mandats'),
    path('mandats/<int:pk>/',           views.MandatDetailView.as_view(),     name='gouvernance_mandat'),

    # ── Réunions : présences, résolutions, votes ──
    path('reunions/',                   views.ReunionListCreateView.as_view(), name='gouvernance_reunions'),
    path('reunions/<int:pk>/',          views.ReunionDetailView.as_view(),     name='gouvernance_reunion'),
    path('participations/<int:pk>/',    views.ParticipationView.as_view(),     name='gouvernance_participation'),
    path('resolutions/',                views.ResolutionCreateView.as_view(),  name='gouvernance_resolutions'),
    path('resolutions/<int:pk>/',       views.ResolutionDetailView.as_view(),  name='gouvernance_resolution'),
    path('resolutions/<int:pk>/votes/', views.VoteView.as_view(),              name='gouvernance_votes'),

    # ── Suivi des décisions ──
    path('actions/',                    views.ActionListCreateView.as_view(),  name='gouvernance_actions'),
    path('actions/<int:pk>/',           views.ActionDetailView.as_view(),      name='gouvernance_action'),
]
