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

export default api;