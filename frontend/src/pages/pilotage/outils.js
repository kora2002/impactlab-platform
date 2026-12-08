import { fcfa } from "../planification/outils";

// Libellés et mise en forme du module Pilotage (IMPACT'LAB 360, M23) ; les valeurs arrivent brutes de l'API.
export const MOIS = ["Janvier", "Février", "Mars", "Avril", "Mai", "Juin", "Juillet", "Août", "Septembre", "Octobre", "Novembre", "Décembre"];

const nombre = (v, decimales) => Number(v).toLocaleString("fr-FR", { maximumFractionDigits: decimales });

/** Valeur d'un chiffre clé selon son format : nombre, fcfa, pct (de 0 à 100), ratio ou texte. */
export function valeur({ valeur: v, format }) {
  if (v === null || v === undefined || v === "") return "—";
  if (format === "fcfa") return `${fcfa(v)} FCFA`;
  if (format === "pct") return `${nombre(v, 1)} %`;
  if (format === "ratio") return nombre(v, 2);
  return typeof v === "number" ? nombre(v, 1) : v;
}

/** Cellule d'un tableau détaillé : les nombres à la française, le vide en tiret. */
export const cellule = (v) => (v === null || v === undefined || v === "" ? "—" : typeof v === "number" ? nombre(v, 2) : v);
