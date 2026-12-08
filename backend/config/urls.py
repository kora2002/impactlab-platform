from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView

urlpatterns = [
    # Admin Django
    path('admin/', admin.site.urls),

    # Documentation API (Swagger)
    path('api/schema/', SpectacularAPIView.as_view(), name='schema'),
    path('api/docs/', SpectacularSwaggerView.as_view(url_name='schema'), name='swagger-ui'),

    # API Users
    path('api/users/', include('apps.users.urls')),

    # API Notifications (cloche interne)
    path('api/notifications/', include('apps.notifications.urls')),

    # API Programmes
    path('api/programmes/', include('apps.programmes.urls')),

    # API Bénéficiaires
    path('api/', include('apps.beneficiaires.urls')),

    # API Inscriptions
    path('api/inscriptions/', include('apps.inscriptions.urls')),

    # API Suivi
    path('api/suivi/', include('apps.suivi.urls')),

    # API Financements
    path('api/financements/', include('apps.financements.urls')),

    # API Documents
    path('api/documents/', include('apps.documents.urls')),
    

    # API Dashboard
    path('api/dashboard/', include('apps.dashboard.urls')),

    # API Suivi DOT Conductor
    path('api/conductor/', include('apps.conductor.urls')),

    # API Planification IMPACT'LAB 360 (plan stratégique, MAB, PTBA)
    path('api/planification/', include('apps.planification.urls')),

    # API Gouvernance IMPACT'LAB 360 (organes, mandats, réunions, décisions)
    path('api/gouvernance/', include('apps.gouvernance.urls')),

    # API Projets IMPACT'LAB 360 (projets, activités, tâches, tranches)
    path('api/projets/', include('apps.projets.urls')),

    # API Gestion des risques IMPACT'LAB 360 (registre, cotations, incidents, audit, rapport au CA)
    path('api/risques/', include('apps.risques.urls')),

    # API Suivi-évaluation IMPACT'LAB 360 (plan de S&E, calendrier, évaluations, retours des bénéficiaires)
    path('api/suivi-evaluation/', include('apps.suivi_evaluation.urls')),

    # API Genre et inclusion IMPACT'LAB 360 (profils d'inclusion, cibles par cohorte, désagrégation)
    path('api/inclusion/', include('apps.inclusion.urls')),

    # API Membres et cotisations IMPACT'LAB 360 (registre, admission, cotisations, sanctions, votants)
    path('api/membres/', include('apps.membres.urls')),

    # API Dons IMPACT'LAB 360 (donateurs, registre des dons, contrôle éthique, reçus et attestations)
    path('api/dons/', include('apps.dons.urls')),

    # API Bénévoles IMPACT'LAB 360 (engagement, affectations, heures valorisées, indemnités et alerte de requalification)
    path('api/benevoles/', include('apps.benevoles.urls')),

    # API Personnel IMPACT'LAB 360 (dossier, feuilles de temps imputées aux projets, congés et absences)
    path('api/personnel/', include('apps.personnel.urls')),
    path('api/consultants/', include('apps.consultants.urls')),
    path('api/propositions/', include('apps.propositions.urls')),
    path('api/opportunites/', include('apps.opportunites.urls')),
    path('api/partenariats/', include('apps.partenariats.urls')),
    path('api/mesure-impact/', include('apps.mesure_impact.urls')),
    path('api/ethique/', include('apps.ethique.urls')),
    path('api/entites/', include('apps.entites.urls')),

    # API Décaissements IMPACT'LAB 360 (lignes budgétaires, réquisitions et leur circuit de validation)
    path('api/decaissements/', include('apps.decaissements.urls')),
    path('api/comptabilite/', include('apps.comptabilite.urls')),
    path('api/logistique/', include('apps.logistique.urls')),
    path('api/workflows/', include('apps.workflows.urls')),
    # API Portail et intégrations IMPACT'LAB 360 (clés d'API, webhooks, registre partagé, extranet, paiements en ligne)
    path('api/portail/', include('apps.portail.urls')),
    # API Tableaux de bord et reporting IMPACT'LAB 360 (dix tableaux, rapports standards, page publique « Notre impact »)
    path('api/pilotage/', include('apps.pilotage.urls')),
] + static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)