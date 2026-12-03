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

export default api;