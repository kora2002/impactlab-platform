import { useState } from "react";
import { Link } from "react-router-dom";
import { Carte, Etat, Pastille } from "../conductor/ui";
import { pluriel, s, telecharger, useDonnees } from "../conductor/outils";
import { aujourdHui, formLigne, grilleChiffres } from "../projets/outils";
import { Tableau } from "../projets/ui";
import { MOIS, cellule, valeur } from "./outils";

const ANNEE = new Date().getFullYear();
const VIDE = { du: `${ANNEE}-01-01`, au: aujourdHui(), entite: "", projet: "", bailleur: "" };
const LIGNES_MAX = 10;
const ALERTES_MAX = 6;
const tuile = { border: "1px solid var(--bordure)", borderRadius: "8px", padding: "10px 12px" };

// Tableaux de bord par niveau de responsabilité (IMPACT'LAB 360, module M23) : quelques chiffres, les alertes et le lien
// vers l'écran détaillé ; chaque rôle ne reçoit que ses tableaux.
export default function Pilotage() {
  const [filtres, setFiltres] = useState(VIDE);
  const params = Object.fromEntries(Object.entries(filtres).filter(([, v]) => v));
  const options = useDonnees("pilotage/options/");
  const ressource = useDonnees("pilotage/tableaux/", params);
  const incoherent = filtres.du && filtres.au && filtres.du > filtres.au;
  // Changer d'entité vide le projet choisi, et la liste des projets se limite à l'entité et à celles qui lui sont rattachées
  const champ = (cle) => ({
    value: filtres[cle], style: s.champ,
    onChange: (e) => setFiltres({ ...filtres, [cle]: e.target.value, ...(cle === "entite" && { projet: "" }) }),
  });
  const entite = options.data?.entites.find((e) => String(e.id) === filtres.entite);
  const projets = (options.data?.projets || []).filter((p) => !entite || entite.sous_entites.includes(p.entite));
  const liste = (cle, libelle, elements, nom) => (
    <label>{libelle}<br />
      <select {...champ(cle)}>
        <option value="">Tous</option>
        {elements.map((e) => <option key={e.id} value={e.id}>{nom(e)}</option>)}
      </select>
    </label>
  );

  return (
    <div>
      <div style={s.entete}>
        <div>
          <h1 style={s.titre}>Pilotage</h1>
          <p style={s.sousTitre}>Tableaux de bord de la gouvernance, de la stratégie, des projets et des finances, rapports standards</p>
        </div>
        <div className="no-print" style={{ display: "flex", gap: "8px", flexWrap: "wrap" }}>
          <Link to="/notre-impact" style={s.btnSecondaire}>Page publique « Notre impact »</Link>
          <button onClick={() => window.print()} style={s.btnSecondaire}>Imprimer ou enregistrer en PDF</button>
        </div>
      </div>

      <div className="no-print" style={{ display: "grid", gap: "1rem", marginBottom: "1rem" }}>
        <Carte titre="Filtres">
          <div style={formLigne}>
            <label>Du<br /><input type="date" {...champ("du")} /></label>
            <label>Au<br /><input type="date" {...champ("au")} /></label>
            {liste("entite", "Entité", options.data?.entites || [], (e) => e.nom)}
            {liste("projet", "Projet", projets, (p) => `${p.code} — ${p.intitule}`)}
            {liste("bailleur", "Bailleur", options.data?.bailleurs || [], (b) => b.nom)}
            <button style={s.btnSecondaire} onClick={() => setFiltres(VIDE)}>Réinitialiser</button>
          </div>
          <p style={{ ...s.note, marginTop: "8px" }}>
            Chaque tableau applique les filtres que ses données permettent ; le projet et le bailleur valent pour les tableaux Projet et Finances.
          </p>
        </Carte>
        {options.data?.rapports.length > 0 && <Rapports options={options.data} />}
      </div>

      {incoherent
        ? <div style={s.avertissement}>La date de début doit précéder la date de fin.</div>
        : (
          <Etat ressource={ressource}>
            {(d) => d.tableaux.map((t) => <TableauDeBord key={t.code} t={t} params={params} />)}
          </Etat>
        )}
    </div>
  );
}

function TableauDeBord({ t, params }) {
  const [erreur, setErreur] = useState("");
  const exporter = (fichier) => {
    setErreur("");
    telecharger(`pilotage/tableaux/${t.code}/${fichier}/?${new URLSearchParams(params)}`, `Pilotage_${t.code}.${fichier === "csv" ? "csv" : "xlsx"}`)
      .catch(() => setErreur("L'export n'a pas abouti. Réessayez."));
  };
  const lien = (i, contenu) => (t.liens[i] ? <Link to={t.liens[i]} style={s.lien}>{contenu}</Link> : contenu);

  return (
    <Carte style={{ marginBottom: "1rem", breakInside: "avoid" }}>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start", gap: "12px", flexWrap: "wrap" }}>
        <div>
          <h2 style={{ ...s.titreCarte, marginBottom: "2px" }}>{t.titre}</h2>
          <div style={s.note}>Pour : {t.destinataires} · {t.filtres.length ? `Filtres appliqués : ${t.filtres.join(", ")}` : "Sans filtre"}</div>
        </div>
        <div className="no-print" style={{ display: "flex", gap: "6px" }}>
          <Link to={t.lien} style={s.btnAction}>Voir le détail</Link>
          <button style={s.btnAction} onClick={() => exporter("excel")}>Excel</button>
          <button style={s.btnAction} onClick={() => exporter("csv")}>CSV</button>
        </div>
      </div>
      {erreur && <div style={{ ...s.erreur, marginTop: "8px" }} role="alert">{erreur}</div>}

      {t.chiffres.length > 0 && (
        <div style={{ ...grilleChiffres, marginTop: "12px" }}>
          {t.chiffres.map((c) => (
            <div key={c.libelle} style={tuile}>
              <div style={{ fontSize: "12.5px", color: "var(--texte-doux)" }}>{c.libelle}</div>
              <div style={{ fontSize: "18px", fontWeight: 600, fontVariantNumeric: "tabular-nums", marginTop: "2px" }}>{valeur(c)}</div>
              {c.note && <div style={s.note}>{c.note}</div>}
            </div>
          ))}
        </div>
      )}

      {t.alertes.length > 0 && (
        <div style={{ marginBottom: "12px" }}>
          <Pastille niveau="orange">{pluriel(t.alertes.length, "alerte")}</Pastille>
          <ul style={{ margin: "8px 0 0", paddingLeft: "18px", fontSize: "13px", display: "grid", gap: "3px" }}>
            {t.alertes.slice(0, ALERTES_MAX).map((a, i) => <li key={i}>{a}</li>)}
          </ul>
          {t.alertes.length > ALERTES_MAX && <div style={s.note}>… et {t.alertes.length - ALERTES_MAX} de plus dans l'export.</div>}
        </div>
      )}

      {t.lignes.length > 0 && (
        <>
          <Tableau vide="" colonnes={t.colonnes}
            lignes={t.lignes.slice(0, LIGNES_MAX).map((l, i) => l.map((v, j) => (j ? cellule(v) : lien(i, cellule(v)))))} />
          {t.lignes.length > LIGNES_MAX && <div style={s.note}>{t.lignes.length - LIGNES_MAX} ligne(s) de plus dans l'export.</div>}
        </>
      )}
      {t.note && <p style={{ ...s.note, marginTop: "8px" }}>{t.note}</p>}
    </Carte>
  );
}

const PERIODES = { mois: "mensuel", trimestre: "trimestriel", annee: "annuel" };

function Rapports({ options }) {
  const maintenant = new Date();
  const [form, setForm] = useState({ code: options.rapports[0].code, annee: ANNEE, mois: maintenant.getMonth() + 1,
    trimestre: Math.floor(maintenant.getMonth() / 3) + 1, projet: "" });
  const rapport = options.rapports.find((r) => r.code === form.code);
  const champ = (cle) => ({ value: form[cle], onChange: (e) => setForm({ ...form, [cle]: e.target.value }), style: s.champ });
  const projetManquant = rapport.code === "mensuel-projet" && !form.projet;
  const params = new URLSearchParams({
    annee: form.annee,
    ...(rapport.periodicite === "mois" && { mois: form.mois }),
    ...(rapport.periodicite === "trimestre" && { trimestre: form.trimestre }),
    ...(rapport.code === "mensuel-projet" && { projet: form.projet }),
  });

  return (
    <Carte titre="Rapports standards">
      <div style={formLigne}>
        <label>Rapport<br />
          <select {...champ("code")}>
            {options.rapports.map((r) => <option key={r.code} value={r.code}>{r.titre} ({PERIODES[r.periodicite]})</option>)}
          </select>
        </label>
        <label>Année<br /><input type="number" min="2000" max="2100" {...champ("annee")} style={{ ...s.champ, width: "90px" }} /></label>
        {rapport.periodicite === "mois" && (
          <label>Mois<br /><select {...champ("mois")}>{MOIS.map((m, i) => <option key={m} value={i + 1}>{m}</option>)}</select></label>
        )}
        {rapport.periodicite === "trimestre" && (
          <label>Trimestre<br /><select {...champ("trimestre")}>{[1, 2, 3, 4].map((n) => <option key={n} value={n}>T{n}</option>)}</select></label>
        )}
        {rapport.code === "mensuel-projet" && (
          <label>Projet<br />
            <select {...champ("projet")}>
              <option value="">Choisir…</option>
              {options.projets.map((p) => <option key={p.id} value={p.id}>{p.code} — {p.intitule}</option>)}
            </select>
          </label>
        )}
        {projetManquant
          ? <span style={s.note}>Choisissez le projet.</span>
          : <Link to={`/pilotage/rapports/${rapport.code}?${params}`} style={s.btnPrimaire}>Générer</Link>}
      </div>
      <p style={{ ...s.note, marginTop: "8px" }}>
        Le rapport s'ouvre en page imprimable, tiré des données du moment ; les parties sans donnée sont marquées « à compléter ».
      </p>
    </Carte>
  );
}
