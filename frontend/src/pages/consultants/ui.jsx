import { Pastille } from "../conductor/ui";
import { dateFr, s } from "../conductor/outils";

/** État de l'attestation CNPS d'un intervenant. */
export function Cnps({ intervenant: i }) {
  if (!i.cnps_validite) return <Pastille niveau="rouge">Manquante</Pastille>;
  return <Pastille niveau={i.cnps_valide ? "vert" : "rouge"}>{i.cnps_valide ? "Valide" : "Expirée"} · {dateFr(i.cnps_validite)}</Pastille>;
}

/** Lien vers un fichier déposé, ou un tiret. */
export const Fichier = ({ url, libelle = "Ouvrir" }) => (url ? <a href={url} target="_blank" rel="noreferrer" style={s.lien}>{libelle}</a> : "—");

/** Champ fichier qui envoie dès qu'un fichier est choisi. */
export const Depot = ({ libelle, onFichier }) => (
  <input type="file" aria-label={libelle} onChange={(e) => e.target.files[0] && onFichier(e.target.files[0])} style={{ fontSize: "12px", maxWidth: "220px" }} />
);
