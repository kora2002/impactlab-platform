// Logistique, missions, courrier et archives (IMPACT'LAB 360, module M19) : libellés, droits et aides partagés par les écrans.
import { useState } from "react";
import { messageErreur } from "../planification/outils";

// Secrétariat : enregistrement du courrier, plan de classement, barème, stocks, biens et ressources
export const SECRETARIAT = ["direction", "finances"];
export const ENCADREMENT = ["direction", "responsable", "merl", "finances"];

export const SENS = { arrivee: "Arrivée", depart: "Départ" };
export const CANAUX = { courrier: "Courrier papier", courriel: "Courriel", porteur: "Dépôt par porteur" };
export const STATUTS_COURRIER = { enregistre: ["Enregistré", "orange"], impute: ["Imputé", "orange"], traite: ["Traité", "vert"] };
export const TYPES_VISITE = { visite: "Visite", appel: "Appel" };
export const ACCES = { interne: "Tout le personnel", restreint: "Encadrement", confidentiel: "Direction et déposant" };
export const SORTS = { detruire: "Destruction", conserver: "Conservation définitive" };
export const CATEGORIES_BIEN = {
  informatique: "Matériel informatique", mobilier: "Mobilier", vehicule: "Véhicule", materiel: "Matériel et équipement", autre: "Autre",
};
export const SORTIES = { cession: "Cession", rebut: "Mise au rebut", perte: "Perte ou vol" };
export const TYPES_RESSOURCE = { vehicule: "Véhicule", salle: "Salle", equipement: "Équipement" };
export const STATUTS_MISSION = {
  soumise: ["À approuver", "orange"], approuvee: ["Approuvée", "vert"], avance: ["Avance versée", "vert"],
  justifiee: ["Justifiée, à régulariser", "orange"], regularisee: ["Régularisée", "vert"], rejetee: ["Rejetée", "rouge"],
};
export const FORMATS = ".pdf,.doc,.docx,.odt,.xls,.xlsx,.ods,.ppt,.pptx,.txt,.csv,.md,.jpg,.jpeg,.png,.eml,.msg";

export const dateHeure = (v) => (v ? new Date(v).toLocaleString("fr-FR", { dateStyle: "short", timeStyle: "short" }) : "—");
export const annees = () => { const a = new Date().getFullYear(); return [a, a - 1, a - 2].map((x) => [x, String(x)]); };

/** Même calcul que le serveur : jours départ et retour inclus, une nuit de moins que de jours. */
export function frais(debut, fin, bareme, transport, autres) {
  const jours = debut && fin ? Math.round((new Date(fin) - new Date(debut)) / 86400000) + 1 : 0;
  if (!bareme || jours < 1) return null;
  const nuits = jours - 1;
  return { jours, nuits, total: jours * bareme.indemnite_jour + nuits * bareme.hebergement_nuit + Number(transport || 0) + Number(autres || 0) };
}

/** Envoie une requête, garde l'erreur à afficher et rappelle « apres » en cas de succès. */
export function useEnvoi(apres) {
  const [erreur, setErreur] = useState("");
  const envoyer = (requete) => requete.then((r) => { setErreur(""); apres?.(); return r || true; })
    .catch((err) => { setErreur(messageErreur(err)); return false; });
  return [erreur, envoyer];
}
