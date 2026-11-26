import { createContext, useContext } from "react";

// Projet actif, choisi dans le menu : il filtre le cockpit, les réquisitions et les budgets.
// Valeur : [identifiant du projet en texte, ou "" pour tous les projets ; fonction pour le changer]
export const ProjetActif = createContext(["", () => {}]);
export const useProjetActif = () => useContext(ProjetActif);
export const CLE_PROJET = "projet_actif";
