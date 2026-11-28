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

    # API Décaissements IMPACT'LAB 360 (lignes budgétaires, réquisitions et leur circuit de validation)
    path('api/decaissements/', include('apps.decaissements.urls')),
    path('api/comptabilite/', include('apps.comptabilite.urls')),
] + static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)