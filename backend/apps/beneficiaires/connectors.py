import os
import requests
from .models import Structure

# Identifiants lus dans backend/.env (chargé par config/settings.py)
ASSO_PRO_BASE_URL = "https://addj.impactlab-cilis.org/api"
ASSO_PRO_USERNAME = os.getenv("ASSO_PRO_USERNAME")
ASSO_PRO_PASSWORD = os.getenv("ASSO_PRO_PASSWORD")

SAGEO_BASE_URL = "https://api-sageo.impactlab-cilis.org/api/v1"
SAGEO_EMAIL    = os.getenv("SAGEO_EMAIL")
SAGEO_PASSWORD = os.getenv("SAGEO_PASSWORD")

MOODLE_BASE_URL = "https://academy.impactlab-cilis.org/webservice/rest/server.php"
MOODLE_TOKEN    = os.getenv("MOODLE_TOKEN")



def get_token_asso_pro():
    """Obtenir un token JWT depuis ASSO-PRO"""
    try:
        response = requests.post(
            f"{ASSO_PRO_BASE_URL}/users/login/",
            json={"username": ASSO_PRO_USERNAME, "password": ASSO_PRO_PASSWORD},
            timeout=10
        )
        if response.status_code == 200:
            return response.json().get("access")
        return None
    except Exception:
        return None


def get_cookies_sageo():
    """Obtenir les cookies de session depuis SAGEO/IGBS"""
    try:
        session = requests.Session()
        response = session.post(
            f"{SAGEO_BASE_URL}/auth/login",
            json={"email": SAGEO_EMAIL, "password": SAGEO_PASSWORD},
            timeout=10
        )
        if response.status_code == 200:
            return session.cookies
        return None
    except Exception:
        return None


def importer_organisations_asso_pro():
    """
    Récupère toutes les organisations depuis ASSO-PRO
    avec leur niveau de professionnalisation (diagnostic)
    et les importe dans notre base comme Structure de type 'association'
    """
    try:
        # ── 1. Authentification ──
        token = get_token_asso_pro()
        if not token:
            return {"erreur": "Impossible de s'authentifier à ASSO-PRO.", "importees": 0}

        headers = {"Authorization": f"Bearer {token}"}

        # ── 2. Récupérer la liste des organisations ──
        response = requests.get(
            f"{ASSO_PRO_BASE_URL}/users/organisations/",
            headers=headers,
            timeout=10
        )
        if response.status_code != 200:
            return {"erreur": f"Erreur API ASSO-PRO : {response.status_code}", "importees": 0}

        organisations = response.json()
        importees = 0
        doublons  = 0
        erreurs   = []

        for org in organisations:
            try:
                org_id = org.get("id", "")
                nom    = org.get("nom", "")

                if Structure.objects.filter(nom=nom, type="association").exists():
                    doublons += 1
                    continue

                # ── 3. Récupérer le niveau de professionnalisation ──
                niveau_pro = ""
                try:
                    diag_response = requests.get(
                        f"{ASSO_PRO_BASE_URL}/diagnostics/by-org/{org_id}/",
                        headers=headers,
                        timeout=5
                    )
                    if diag_response.status_code == 200:
                        diag_data       = diag_response.json()
                        score_total     = diag_data.get("score_total", "")
                        niveau          = diag_data.get("niveau", "")
                        professionalism = diag_data.get("professionalism_level", "")
                        if score_total:
                            niveau_pro = f"Score : {score_total}/100 — {niveau} ({professionalism})"
                except Exception:
                    pass

                # ── 4. Créer la structure ──
                Structure.objects.create(
                    nom=nom,
                    type="association",
                    secteur=org.get("type_nom", ""),
                    contact_email=org.get("email", ""),
                    contact_tel=org.get("contact", ""),
                    contact_nom=org.get("ville", ""),
                    description=f"Importée depuis ASSO-PRO — ID: {org_id} — {org.get('pays', '')}",
                    niveau_professionnalisation=niveau_pro,
                    source="asso_pro",
                )
                importees += 1

            except Exception as e:
                erreurs.append(f"Erreur pour {org.get('nom', '?')} : {str(e)}")

        return {
            "importees": importees,
            "doublons":  doublons,
            "erreurs":   erreurs,
            "message":   f"{importees} organisation(s) importée(s) depuis ASSO-PRO."
        }

    except requests.exceptions.ConnectionError:
        return {"erreur": "Impossible de contacter l'API ASSO-PRO.", "importees": 0}
    except Exception as e:
        return {"erreur": str(e), "importees": 0}


def importer_entreprises_sageo():
    """
    Récupère les entreprises accompagnées depuis SAGEO
    et les importe dans notre base comme Structure de type 'entreprise'
    """
    try:
        # ── 1. Authentification ──
        cookies = get_cookies_sageo()
        if not cookies:
            return {"erreur": "Impossible de s'authentifier à SAGEO.", "importees": 0}

        # ── 2. Récupérer les entreprises SAGEO ──
        response = requests.get(
            f"{SAGEO_BASE_URL}/staff/entreprises",
            cookies=cookies,
            timeout=10
        )
        if response.status_code != 200:
            return {"erreur": f"Erreur API SAGEO : {response.status_code}", "importees": 0}

        data       = response.json()
        entreprises = data.get("entreprises", [])
        importees  = 0
        doublons   = 0
        erreurs    = []

        for entreprise in entreprises:
            try:
                nom = entreprise.get("nom", "")

                if Structure.objects.filter(nom=nom, type="entreprise").exists():
                    doublons += 1
                    continue

                Structure.objects.create(
                    nom=nom,
                    type="entreprise",
                    secteur=entreprise.get("secteur", ""),
                    contact_email=entreprise.get("email", ""),
                    contact_tel=entreprise.get("telephone", ""),
                    description=f"Importée depuis SAGEO — Statut : {entreprise.get('statut', '')}",
                    source="sageo",
                )
                importees += 1

            except Exception as e:
                erreurs.append(f"Erreur pour {entreprise.get('nom', '?')} : {str(e)}")

        return {
            "importees": importees,
            "doublons":  doublons,
            "erreurs":   erreurs,
            "message":   f"{importees} entreprise(s) importée(s) depuis SAGEO."
        }

    except requests.exceptions.ConnectionError:
        return {"erreur": "Impossible de contacter l'API SAGEO.", "importees": 0}
    except Exception as e:
        return {"erreur": str(e), "importees": 0}


def importer_porteurs_igbs():
    """
    Récupère les porteurs de projets IGBS depuis SAGEO
    et les importe dans notre base comme Bénéficiaires
    """
    from apps.beneficiaires.models import Beneficiaire
    try:
        # ── 1. Authentification ──
        cookies = get_cookies_sageo()
        if not cookies:
            return {"erreur": "Impossible de s'authentifier à SAGEO.", "importees": 0}

        # ── 2. Récupérer les porteurs IGBS ──
        response = requests.get(
            f"{SAGEO_BASE_URL}/staff/porteurs",
            cookies=cookies,
            timeout=10
        )
        if response.status_code != 200:
            return {"erreur": f"Erreur API IGBS : {response.status_code}", "importees": 0}

        data     = response.json()
        porteurs = data.get("porteurs", [])
        importees = 0
        doublons  = 0
        erreurs   = []

        for porteur in porteurs:
            try:
                email     = porteur.get("email", "")
                telephone = porteur.get("telephone", "") or "N/A"
                nom       = porteur.get("nom", "")
                prenom    = porteur.get("prenom", "")

                # Vérifie si le bénéficiaire existe déjà
                if (email and Beneficiaire.objects.filter(email=email).exists()) or \
                   Beneficiaire.objects.filter(telephone=telephone).exists():
                    doublons += 1
                    continue

                Beneficiaire.objects.create(
                    nom=nom,
                    prenom=prenom,
                    genre=porteur.get("genre", "homme"),
                    email=email,
                    telephone=telephone,
                    localite=porteur.get("ville", ""),
                    statut_pro="entrepreneur",
                )
                importees += 1

            except Exception as e:
                erreurs.append(f"Erreur pour {porteur.get('nom', '?')} : {str(e)}")

        return {
            "importees": importees,
            "doublons":  doublons,
            "erreurs":   erreurs,
            "message":   f"{importees} porteur(s) IGBS importé(s) comme bénéficiaires."
        }

    except requests.exceptions.ConnectionError:
        return {"erreur": "Impossible de contacter l'API IGBS.", "importees": 0}
    except Exception as e:
        return {"erreur": str(e), "importees": 0}
    

def get_cours_moodle():
    """
    Récupère la liste des cours, les inscrits et leur progression
    depuis Impact'Lab Academy (Moodle)
    """
    try:
        # ── 1. Récupérer les cours ──
        response = requests.get(
            MOODLE_BASE_URL,
            params={
                "wstoken":            MOODLE_TOKEN,
                "wsfunction":         "core_course_get_courses",
                "moodlewsrestformat": "json",
            },
            timeout=10
        )
        if response.status_code != 200:
            return {"erreur": f"Erreur API Moodle : {response.status_code}", "cours": []}

        tous_cours = [c for c in response.json() if c.get("id") != 1]
        cours_data = []

        # ── 2. Pour chaque cours, récupérer les inscrits ──
        for cours in tous_cours:
            cours_id = cours.get("id")

            inscrits_response = requests.get(
                MOODLE_BASE_URL,
                params={
                    "wstoken":            MOODLE_TOKEN,
                    "wsfunction":         "core_enrol_get_enrolled_users",
                    "moodlewsrestformat": "json",
                    "courseid":           cours_id,
                },
                timeout=10
            )

            inscrits = []
            if inscrits_response.status_code == 200:
                inscrits = [
                    u for u in inscrits_response.json()
                    if any(r.get("shortname") == "student" for r in u.get("roles", []))
                ]

            # ── 3. Pour chaque inscrit, récupérer sa progression ──
            inscrits_avec_progression = []
            for user in inscrits:
                try:
                    prog_response = requests.get(
                        MOODLE_BASE_URL,
                        params={
                            "wstoken":            MOODLE_TOKEN,
                            "wsfunction":         "core_completion_get_course_completion_status",
                            "moodlewsrestformat": "json",
                            "courseid":           cours_id,
                            "userid":             user.get("id"),
                        },
                        timeout=5
                    )
                    progression = "—"
                    if prog_response.status_code == 200:
                        data_prog = prog_response.json()
                        status    = data_prog.get("completionstatus", {})
                        progression = "✅ Terminé" if status.get("completed") else "⏳ En cours"
                except Exception:
                    progression = "—"

                inscrits_avec_progression.append({
                    "id":                 user.get("id"),
                    "nom":                user.get("fullname", ""),
                    "email":              user.get("email", ""),
                    "pays":               user.get("country", ""),
                    "derniere_connexion":  user.get("lastcourseaccess", 0),
                    "progression":        progression,
                })

            cours_data.append({
                "id":           cours_id,
                "nom":          cours.get("fullname", ""),
                "code":         cours.get("shortname", ""),
                "categorie_id": cours.get("categoryid"),
                "visible":      cours.get("visible", 1),
                "resume":       cours.get("summary", ""),
                "nb_inscrits":  len(inscrits_avec_progression),
                "inscrits":     inscrits_avec_progression,
            })

        return {
            "total":   len(cours_data),
            "cours":   cours_data,
            "message": f"{len(cours_data)} cours récupéré(s) depuis Impact'Lab Academy."
        }

    except requests.exceptions.ConnectionError:
        return {"erreur": "Impossible de contacter Impact'Lab Academy.", "cours": []}
    except Exception as e:
        return {"erreur": str(e), "cours": []}