import axios from "axios";

// URL de l'API fournie par VITE_API_URL (voir .env.example), localhost par défaut.
// Le slash final est garanti : axios concatène baseURL et chemin relatif tel quel.
const baseURL = (import.meta.env.VITE_API_URL || "http://localhost:8000/api/").replace(/\/+$/, "") + "/";

const api = axios.create({
  baseURL,
  headers: {
    "Content-Type": "application/json",
  },
});

// Ajouter automatiquement le token JWT
api.interceptors.request.use((config) => {
  const token = localStorage.getItem("access");

  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }

  return config;
});

// Les listes de l'API sont paginées par 50 : on assemble les pages suivantes
// pour que les écrans continuent de recevoir un tableau complet.
const PAGES_MAX = 100;

api.interceptors.response.use(async (response) => {
  const { data, config } = response;
  if (config._sansPagination || !Array.isArray(data?.results)) {
    return response;
  }

  const lignes = [...data.results];
  let suivant = data.next;
  let pages = 1;

  while (suivant && pages < PAGES_MAX) {
    const page = await api.get(suivant, { _sansPagination: true, params: undefined });
    lignes.push(...page.data.results);
    suivant = page.data.next;
    pages += 1;
  }

  if (suivant) {
    console.warn(`Liste tronquée à ${lignes.length} éléments : pagination incomplète.`);
  }

  response.data = lignes;
  return response;
});

// Session expirée (jeton d'accès de 8 h) : on le renouvelle une fois avec le jeton de rafraîchissement et on rejoue
// la requête ; si c'est impossible, retour à la connexion au lieu de laisser chaque écran échouer en 401.
let renouvellement = null;

async function renouvelerAcces() {
  const refresh = localStorage.getItem("refresh");
  if (!refresh) throw new Error("Aucun jeton de rafraîchissement.");
  // axios nu : la demande de renouvellement ne doit pas repasser par ces intercepteurs
  const { data } = await axios.post(`${baseURL}users/token/refresh/`, { refresh });
  localStorage.setItem("access", data.access);
  if (data.refresh) localStorage.setItem("refresh", data.refresh);
}

function finDeSession() {
  ["access", "refresh", "utilisateur"].forEach((cle) => localStorage.removeItem(cle));
  if (window.location.pathname !== "/login") window.location.assign("/login");
}

api.interceptors.response.use(undefined, async (erreur) => {
  const { config, response } = erreur;
  const connexion = config?.url?.startsWith("users/login"); // un 401 y signale de mauvais identifiants
  if (response?.status !== 401 || !config || config._dejaRenouvele || connexion) throw erreur;
  try {
    // plusieurs requêtes refusées en même temps partagent un seul renouvellement
    renouvellement = renouvellement || renouvelerAcces().finally(() => { renouvellement = null; });
    await renouvellement;
  } catch {
    finDeSession();
    throw erreur;
  }
  return api({ ...config, _dejaRenouvele: true });
});

export default api;