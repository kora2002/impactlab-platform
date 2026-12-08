import { useState } from "react";
import { messageErreur } from "../planification/outils";

// Portail et intégrations (IMPACT'LAB 360, module M24) : libellés et aides partagés par les écrans.
export const OPERATEURS = { orange: "Orange Money", mtn: "MTN MoMo", moov: "Moov Money", wave: "Wave" };
export const NIVEAU_PAIEMENT = { en_attente: "orange", confirme: "vert", echoue: "rouge" };
export const EXPORTS = { beneficiaires: "Bénéficiaires", membres: "Membres", projets: "Projets", dons: "Dons" };

export const dateHeure = (v) => (v ? new Date(v).toLocaleString("fr-FR", { dateStyle: "short", timeStyle: "short" }) : "—");

/** Consentement : dernier enregistré, ou jamais recueilli (null). */
export const CONSENTEMENT = { true: ["Accordé", "vert"], false: ["Retiré", "rouge"], null: ["Non recueilli", ""] };

/** Envoie une requête, garde le message d'erreur et appelle apres() en cas de succès. */
export function useEnvoi(apres) {
  const [erreur, setErreur] = useState("");
  const envoyer = (requete) => requete.then((r) => { setErreur(""); apres?.(); return r || true; })
    .catch((err) => { setErreur(messageErreur(err)); return false; });
  return [erreur, envoyer];
}

