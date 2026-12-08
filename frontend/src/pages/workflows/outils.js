import { useState } from "react";
import { messageErreur } from "../planification/outils";

// Libellés du référentiel des procédures et du moteur de circuits (IMPACT'LAB 360, module M20) ; les codes sont ceux de l'API.
export const ROLES_PARAMETRAGE = ["direction", "finances"];
export const STATUTS_DEMANDE = { en_cours: ["En cours", "orange"], approuvee: ["Approuvée", "vert"], rejetee: ["Rejetée", "rouge"] };
export const DECISIONS = { attente: ["En attente", ""], approuvee: ["Approuvée", "vert"], rejetee: ["Rejetée", "rouge"] };
export const STATUTS_VERSION = { en_vigueur: ["En vigueur", "vert"], remplacee: ["Remplacée", ""], a_venir: ["À venir", "orange"] };
export const AUTEURS_NOTE = { pca: "Présidence du CA (PCA)", de: "Direction exécutive (DE)" };
export const NATURES = { delegation: "Délégation de signature", interim: "Intérim" };

/** Remplace chaque {{champ}} du modèle par sa valeur ; un champ vide reste une ligne à compléter à la main. */
export const remplir = (corps, valeurs) => corps.replace(/\{\{\s*(\w+)\s*\}\}/g, (_, champ) => valeurs[champ] || "……………………");

/** [erreur, envoyer(requête), envoi en cours] : envoyer renvoie la réponse, ou false après avoir posé le message d'erreur. */
export function useEnvoi(apres) {
  const [erreur, setErreur] = useState("");
  const [envoi, setEnvoi] = useState(false);
  const envoyer = (requete) => {
    setEnvoi(true);
    return requete.then((r) => { setErreur(""); apres?.(r); return r; })
      .catch((err) => { setErreur(messageErreur(err)); return false; })
      .finally(() => setEnvoi(false));
  };
  return [erreur, envoyer, envoi];
}
