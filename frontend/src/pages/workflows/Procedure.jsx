import { useState } from "react";
import { Link, useParams, useSearchParams } from "react-router-dom";
import { ArrowLeft } from "lucide-react";
import api from "../../services/api";
import { useAuth } from "../../contexts/useAuth";
import { Carte, Etat, Pastille } from "../conductor/ui";
import { dateFr, s, texte, useDonnees } from "../conductor/outils";
import { dateHeure } from "../ethique/outils";
import { formLigne } from "../projets/outils";
import { Choix, Tableau } from "../projets/ui";
import { TexteProcedure } from "./AideProcedure";
import { STATUTS_VERSION, useEnvoi } from "./outils";

// Fiche d'une procédure du manuel (M20-01, M20-06) : la version choisie, l'historique des versions et, pour la Direction,
// la publication d'une nouvelle version appuyée sur une note.
export default function Procedure() {
  const { code } = useParams();
  const [params, setParams] = useSearchParams();
  const versions = useDonnees("workflows/procedures/", { code });
  const direction = useAuth().utilisateur?.role === "direction";
  const [publier, setPublier] = useState(false);
  return (
    <div>
      <Link to="/procedures" style={{ ...s.lien, display: "inline-flex", alignItems: "center", gap: "6px", marginBottom: "1rem" }}>
        <ArrowLeft size={16} aria-hidden="true" /> Procédures et circuits
      </Link>
      <Etat ressource={versions}>
        {(liste) => {
          if (!liste.length) return <div style={s.centre}>Aucune procédure publiée sous ce code.</div>;
          const p = liste.find((v) => String(v.id) === params.get("version")) || liste.find((v) => v.statut === "en_vigueur") || liste[0];
          return (
            <>
              <div style={s.entete}>
                <div>
                  <h1 style={s.titre}>{p.titre}</h1>
                  <p style={s.sousTitre}>
                    {texte(p.rubrique)} · version {p.version} du {dateFr(p.date_effet)}{p.note_numero && ` · note ${p.note_numero}`}{" "}
                    <Pastille niveau={STATUTS_VERSION[p.statut][1]}>{STATUTS_VERSION[p.statut][0]}</Pastille>
                  </p>
                </div>
                {direction && <button type="button" style={s.btnPrimaire} onClick={() => setPublier(!publier)}>{publier ? "Fermer" : "Publier une nouvelle version"}</button>}
              </div>
              {publier && <Carte titre="Nouvelle version" style={{ marginBottom: "1rem" }}><FormVersion base={p} apres={() => { setPublier(false); setParams({}); versions.recharger(); }} /></Carte>}
              <div style={{ display: "grid", gap: "1rem", gridTemplateColumns: "repeat(auto-fit, minmax(320px, 1fr))", alignItems: "start" }}>
                <Carte titre="Contenu de la version">
                  <TexteProcedure p={p} />
                  <ModelesLies ids={p.modeles} />
                </Carte>
                <Carte titre="Versions">
                  <Tableau colonnes={["Version", "Statut", "Date d'effet", "Note", "Publiée le"]} vide=""
                    lignes={liste.map((v) => [
                      v.id === p.id ? <strong key="v">v{v.version}</strong> : <button key="v" type="button" style={{ ...s.lien, background: "none", border: 0, padding: 0, cursor: "pointer" }} onClick={() => setParams({ version: v.id })}>v{v.version}</button>,
                      <Pastille key="s" niveau={STATUTS_VERSION[v.statut][1]}>{STATUTS_VERSION[v.statut][0]}</Pastille>,
                      dateFr(v.date_effet), texte(v.note_numero), dateHeure(v.publiee_le)])} />
                  <p style={{ ...s.note, marginBottom: 0 }}>Une version publiée ne change plus ; chaque demande reste régie par la version en vigueur à sa date.</p>
                </Carte>
              </div>
            </>
          );
        }}
      </Etat>
    </div>
  );
}

function ModelesLies({ ids }) {
  const modeles = useDonnees("workflows/modeles/");
  if (!ids.length) return null;
  return (
    <Etat ressource={modeles}>
      {(liste) => (
        <div style={{ fontSize: "13.5px" }}>
          <div style={{ fontWeight: 600 }}>Modèles</div>
          {liste.filter((m) => ids.includes(m.id)).map((m) => (
            <div key={m.id}><Link to={`/procedures/modeles/${m.id}/imprimer`} style={s.lien}>{m.titre}</Link></div>
          ))}
        </div>
      )}
    </Etat>
  );
}

const TEXTES = [["objet", "Objet"], ["champ", "Champ d'application"], ["regles", "Règles de gestion"], ["acteurs", "Acteurs"], ["documents", "Documents"]];

/** Publication d'une version : nouvelle procédure (sans base) ou nouvelle version d'une procédure existante (note exigée). */
export function FormVersion({ base, apres }) {
  const notes = useDonnees("workflows/notes/");
  const modeles = useDonnees("workflows/modeles/");
  const [v, setV] = useState({
    code: base?.code || "", titre: base?.titre || "", rubrique: base?.rubrique || "", note: "", date_effet: "",
    modeles: base?.modeles || [], ...Object.fromEntries(TEXTES.map(([cle]) => [cle, base?.[cle] || ""])),
  });
  const [erreur, envoyer] = useEnvoi(apres);
  const cocher = (id) => setV({ ...v, modeles: v.modeles.includes(id) ? v.modeles.filter((x) => x !== id) : [...v.modeles, id] });
  return (
    <form style={{ display: "grid", gap: "10px", marginTop: "10px", fontSize: "13px" }}
      onSubmit={(e) => { e.preventDefault(); envoyer(api.post("workflows/procedures/", { ...v, note: v.note || null })); }}>
      {erreur && <div style={s.erreur}>{erreur}</div>}
      <div style={formLigne}>
        {!base && <label>Code<br /><input required value={v.code} placeholder="achat-materiel" onChange={(e) => setV({ ...v, code: e.target.value })} style={s.champ} /></label>}
        <label>Titre<br /><input required value={v.titre} onChange={(e) => setV({ ...v, titre: e.target.value })} style={{ ...s.champ, minWidth: "260px" }} /></label>
        <label>Rubrique du manuel<br /><input value={v.rubrique} onChange={(e) => setV({ ...v, rubrique: e.target.value })} style={s.champ} /></label>
        <label>Date d'effet<br /><input type="date" required value={v.date_effet} onChange={(e) => setV({ ...v, date_effet: e.target.value })} style={s.champ} /></label>
        <Etat ressource={notes}>
          {(liste) => (
            <label>Note du PCA ou de la DE{base && " (obligatoire)"}<br />
              <Choix valeur={v.note} vide="Choisir…" libelle="Note" options={liste.map((n) => [n.id, `${n.numero} — ${n.objet}`])} onChange={(note) => setV({ ...v, note })} />
            </label>
          )}
        </Etat>
      </div>
      {TEXTES.map(([cle, libelle]) => (
        <label key={cle}>{libelle}<br />
          <textarea rows={3} value={v[cle]} onChange={(e) => setV({ ...v, [cle]: e.target.value })} style={{ ...s.champ, width: "100%" }} />
        </label>
      ))}
      <Etat ressource={modeles}>
        {(liste) => (
          <fieldset style={{ border: 0, padding: 0, display: "flex", gap: "14px", flexWrap: "wrap" }}>
            <legend style={{ fontWeight: 500, marginBottom: "4px" }}>Modèles de documents</legend>
            {liste.map((m) => (
              <label key={m.id} style={{ display: "flex", gap: "6px", alignItems: "center" }}>
                <input type="checkbox" checked={v.modeles.includes(m.id)} onChange={() => cocher(m.id)} /> {m.titre}
              </label>
            ))}
          </fieldset>
        )}
      </Etat>
      <div><button type="submit" style={s.btnPrimaire}>Publier</button></div>
    </form>
  );
}
