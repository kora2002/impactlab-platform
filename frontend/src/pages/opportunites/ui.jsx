import { Pastille } from "../conductor/ui";

/** Alertes calculées par le serveur (dépôt proche, tâche en retard, pièce expirée), ou un tiret. */
export const Alertes = ({ liste }) => (liste?.length
  ? <span style={{ display: "inline-flex", gap: "4px", flexWrap: "wrap" }}>{liste.map((a) => <Pastille key={a.texte} niveau={a.niveau}>{a.texte}</Pastille>)}</span>
  : "—");
