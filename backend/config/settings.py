from pathlib import Path
from datetime import timedelta
from dotenv import load_dotenv
from django.core.exceptions import ImproperlyConfigured
import os

# ==========================================================
# Chargement des variables d'environnement
# ==========================================================
load_dotenv()

BASE_DIR = Path(__file__).resolve().parent.parent

# ==========================================================
# Sécurité
# ==========================================================
# Sans clé secrète, les sessions et les jetons JWT seraient falsifiables :
# l'application refuse de démarrer plutôt que de signer avec une valeur vide.
SECRET_KEY = os.getenv("SECRET_KEY")
if not SECRET_KEY:
    raise ImproperlyConfigured(
        "SECRET_KEY n'est pas définie : renseignez-la dans backend/.env "
        "(voir backend/.env.example)."
    )

# Sûr par défaut : le mode debug doit être demandé explicitement.
DEBUG = os.getenv("DEBUG", "False") == "True"

# Hôtes autorisés, séparés par des virgules : "localhost,127.0.0.1,mon.domaine"
ALLOWED_HOSTS = [
    hote.strip()
    for hote in os.getenv("ALLOWED_HOSTS", "localhost,127.0.0.1").split(",")
    if hote.strip()
]

# ==========================================================
# Applications
# ==========================================================
INSTALLED_APPS = [
    # Django
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",

    # Applications tierces
    "rest_framework",
    "rest_framework_simplejwt",
    "corsheaders",
    "drf_spectacular",

    # Applications du projet
    "apps.users",
    "apps.notifications",
    "apps.programmes",
    "apps.beneficiaires",
    "apps.inscriptions",
    "apps.suivi",
    "apps.financements",
    "apps.documents",
    "apps.dashboard",   # Supprimer si l'application n'existe pas
    "apps.conductor",
    "apps.planification",
    "apps.gouvernance",
    "apps.projets",
    "apps.risques",
    "apps.suivi_evaluation",
    "apps.inclusion",
    "apps.membres",
    "apps.dons",
    "apps.benevoles",
    "apps.personnel",
    "apps.consultants",
    "apps.propositions",
    "apps.opportunites",
    "apps.partenariats",
    "apps.mesure_impact",
    "apps.ethique",
    "apps.entites",
    "apps.decaissements",
    "apps.comptabilite",
    "apps.logistique",
    "apps.workflows",
    "apps.portail",
    "apps.pilotage",
]

# ==========================================================
# Middleware
# ==========================================================
MIDDLEWARE = [
    "corsheaders.middleware.CorsMiddleware",
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "apps.workflows.journal.JournalMiddleware",  # journal d'audit des écritures (M20-05)
]

# ==========================================================
# URLs
# ==========================================================
ROOT_URLCONF = "config.urls"

# ==========================================================
# Templates
# ==========================================================
TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"

# ==========================================================
# Base de données PostgreSQL
# ==========================================================
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": os.getenv("DATABASE_NAME"),
        "USER": os.getenv("DATABASE_USER"),
        "PASSWORD": os.getenv("DATABASE_PASSWORD"),
        "HOST": os.getenv("DATABASE_HOST"),
        "PORT": os.getenv("DATABASE_PORT"),
    }
}

# ==========================================================
# Modèle utilisateur personnalisé
# ==========================================================
AUTH_USER_MODEL = "users.Utilisateur"

# ==========================================================
# Validation des mots de passe
# ==========================================================
AUTH_PASSWORD_VALIDATORS = [
    {
        "NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.CommonPasswordValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.NumericPasswordValidator",
    },
]

# ==========================================================
# Internationalisation
# ==========================================================
LANGUAGE_CODE = "fr-fr"
TIME_ZONE = "Africa/Abidjan"

USE_I18N = True
USE_TZ = True

# ==========================================================
# Fichiers statiques et médias
# ==========================================================
STATIC_URL = "static/"

MEDIA_URL = "/media/"
MEDIA_ROOT = BASE_DIR / "media"

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# ==========================================================
# Django REST Framework
# ==========================================================
REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": (
        # JWT de simplejwt ; un compte du portail extranet n'y ouvre que son espace (M24-04)
        "apps.portail.authentification.JWTCloisonne",
    ),
    "DEFAULT_PERMISSION_CLASSES": (
        "rest_framework.permissions.IsAuthenticated",
    ),
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
    # Les listes sont paginées : 50 éléments par page (voir config/pagination.py)
    "DEFAULT_PAGINATION_CLASS": "config.pagination.PaginationStandard",
    # Connexion : dix tentatives par minute et par adresse, pour arrêter un essai de mots de passe en série
    # Canal d'alerte public (M21) : cinq signalements et trente consultations de suivi par heure et par adresse
    # Nombre de proxys inverses devant le serveur : 0 = adresse vue par le serveur, sinon l'en-tête X-Forwarded-For
    # n'est lu qu'à cette profondeur (sans ce réglage, un client change d'identité en changeant l'en-tête)
    "NUM_PROXIES": int(os.getenv("NUM_PROXIES", "0")),
    "DEFAULT_THROTTLE_RATES": {"login": os.getenv("LOGIN_THROTTLE_RATE", "10/min"), "signalement": "5/hour", "suivi_alerte": "30/hour",
                               "impact_public": "60/min"},  # page publique « Notre impact » (M23-04)
}

# Paiements en ligne du portail (M24-05) : retour de l'opérateur simulé tant que l'agrégateur n'est pas branché.
# À mettre à False en production : sinon un titulaire peut confirmer lui-même un paiement qu'il n'a pas fait.
PAIEMENT_SIMULE = os.getenv("PAIEMENT_SIMULE", "False") == "True"

# ==========================================================
# JWT
# ==========================================================
SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(hours=8),
    "REFRESH_TOKEN_LIFETIME": timedelta(days=7),
    "ROTATE_REFRESH_TOKENS": False,
    "BLACKLIST_AFTER_ROTATION": False,
    "AUTH_HEADER_TYPES": ("Bearer",),
    "USER_ID_FIELD": "id",
    "USER_ID_CLAIM": "user_id",
    "ALGORITHM": "HS256",
    # Jeton refusé dès que le mot de passe change : une réinitialisation ferme les sessions ouvertes
    "CHECK_REVOKE_TOKEN": True,
}

# ==========================================================
# CORS
# ==========================================================
# Origines autorisées, séparées par des virgules :
# "http://localhost:5173,https://app.exemple.ci"
CORS_ALLOWED_ORIGINS = [
    origine.strip()
    for origine in os.getenv("CORS_ALLOWED_ORIGINS", "http://localhost:5173").split(",")
    if origine.strip()
]

# ==========================================================
# Swagger
# ==========================================================
SPECTACULAR_SETTINGS = {
    "TITLE": "Impact'Lab GDC API",
    "DESCRIPTION": "API de gestion des bénéficiaires et du suivi-évaluation des programmes.",
    "VERSION": "1.0.0",
}