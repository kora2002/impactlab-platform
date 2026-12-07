import { useState } from "react";
import api from "../../services/api";
import { Carte, Etat, Pastille } from "../conductor/ui";
import { dateFr, s, texte, useDonnees } from "../conductor/outils";
import { btnLigne, messageErreur } from "../planification/outils";
import { NIVEAU_ALERTE, STATUTS_MANDAT } from "./outils";

const MANDAT_VIDE = { personne: "", fonction: "", est_president: false, date_debut: "", statut: "actif" };

// Organes, leurs règles statutaires et le registre des mandataires (M01).
export default function Organes() {
  const organes = useDonnees("gouvernance/organes/");
  const mandats = useDonnees("gouvernance/mandats/");
  const [erreur, setErreur] = useState("");
  const [nouveau, setNouveau] = useState({ code: "", nom: "" });

  const envoyer = (requete, ensuite = () => {}) => {
    setErreur("");
    requete.then(() => { organes.recharger(); mandats.recharger(); ensuite(); })
      .catch((err) => setErreur(messageErreur(err)));
  };
  const creerOrgane = (e) => {
    e.preventDefault();
    envoyer(api.post("gouvernance/organes/", nouveau), () => setNouveau({ code: "", nom: "" }));
  };

  return (
    <div>
      {erreur && <div style={s.erreur}>{erreur}</div>}
      <Etat ressource={organes}>
        {(liste) => liste.map((organe) => (
          <Carte key={organe.id} titre={`${organe.code} — ${organe.nom}`} style={{ marginBottom: "1rem" }}>
            <Regles organe={organe} envoyer={envoyer} />
            <RegistreMandats organe={organe} mandats={(mandats.data || []).filter((m) => m.organe === organe.id)} envoyer={envoyer} />
          </Carte>
        ))}
      </Etat>

      <Carte titre="Ajouter un comité (comité budgétaire, comité d'éthique…)">
        <form onSubmit={creerOrgane} style={styles.formulaire}>
          <label>Code<br /><input required maxLength={10} value={nouveau.code} placeholder="CB"
            onChange={(e) => setNouveau({ ...nouveau, code: e.target.value.toUpperCase() })} style={{ ...s.champ, width: "90px" }} /></label>
          <label>Nom<br /><input required value={nouveau.nom} placeholder="Comité budgétaire"
            onChange={(e) => setNouveau({ ...nouveau, nom: e.target.value })} style={{ ...s.champ, minWidth: "260px" }} /></label>
          <button type="submit" style={s.btnPrimaire}>Ajouter</button>
        </form>
      </Carte>
    </div>
  );
}

/** Règles de l'organe, modifiables : chaque champ est enregistré quand on le quitte. */
function Regles({ organe, envoyer }) {
  const modifier = (champ, valeur) => envoyer(api.patch(`gouvernance/organes/${organe.id}/`, { [champ]: valeur }));
  const nombre = (champ, libelle, facultatif) => (
    <label>{libelle}<br />
      <input key={String(organe[champ])} type="number" min={facultatif ? 0 : 1} defaultValue={organe[champ] ?? ""}
        style={{ ...s.champ, width: "70px", padding: "5px 8px" }}
        onBlur={(e) => {
          const valeur = e.target.value === "" ? null : Number(e.target.value);
          if (valeur !== organe[champ]) modifier(champ, valeur);
        }} />
    </label>
  );
  return (
    <div style={{ ...styles.formulaire, marginBottom: "1rem", paddingBottom: "1rem", borderBottom: "1px solid #E4E4E7" }}>
      {nombre("reunions_par_an", "Réunions par an", true)}
      <div>Quorum : part des membres<br />
        <span style={{ display: "inline-flex", alignItems: "center", gap: "4px" }}>
          {nombre("quorum_numerateur", "")} / {nombre("quorum_denominateur", "")}
          <label style={{ marginLeft: "6px" }}>
            <input type="checkbox" checked={organe.quorum_strict} onChange={(e) => modifier("quorum_strict", e.target.checked)} />{" "}
            strictement plus
          </label>
        </span>
      </div>
      <label>Majorité<br />
        <select value={organe.majorite} onChange={(e) => modifier("majorite", e.target.value)} style={{ ...s.champ, padding: "5px 8px" }}>
          <option value="exprimes">Plus de voix pour que contre</option>
          <option value="presents">Plus de la moitié des voix présentes ou représentées</option>
        </select>
      </label>
      {nombre("pouvoirs_max", "Voix par personne, la sienne comprise")}
      <label>
        <input type="checkbox" checked={organe.voix_preponderante} onChange={(e) => modifier("voix_preponderante", e.target.checked)} />{" "}
        Voix prépondérante du président
      </label>
      {nombre("duree_mandat", "Mandat (années)", true)}
    </div>
  );
}

function RegistreMandats({ organe, mandats, envoyer }) {
  const [form, setForm] = useState(MANDAT_VIDE);
  const ajouter = (e) => {
    e.preventDefault();
    envoyer(api.post("gouvernance/mandats/", { ...form, organe: organe.id }), () => setForm(MANDAT_VIDE));
  };
  const champ = (nom) => ({ value: form[nom], onChange: (e) => setForm({ ...form, [nom]: e.target.value }) });

  return (
    <div>
      {mandats.length === 0 ? <div style={{ ...s.note, marginBottom: "10px" }}>Aucun mandataire enregistré.</div> : (
        <table style={{ ...s.table, marginBottom: "12px" }}>
          <thead>
            <tr>{["Personne", "Fonction", "Début", "Échéance", "Statut", ""].map((c, i) => <th key={i} style={s.th}>{c}</th>)}</tr>
          </thead>
          <tbody>
            {mandats.map((mandat) => (
              <tr key={mandat.id}>
                <td style={{ ...s.td, fontWeight: "600" }}>
                  {mandat.personne}{mandat.est_president && <> <Pastille niveau="vert">Président</Pastille></>}
                </td>
                <td style={s.td}>{texte(mandat.fonction)}</td>
                <td style={s.td}>{dateFr(mandat.date_debut)}</td>
                <td style={s.td}>
                  {dateFr(mandat.date_fin)}{" "}
                  {mandat.alerte && <Pastille niveau={NIVEAU_ALERTE[mandat.alerte]}>{mandat.alerte}</Pastille>}
                </td>
                <td style={s.td}>
                  <select value={mandat.statut} aria-label={`Statut du mandat de ${mandat.personne}`}
                    onChange={(e) => envoyer(api.patch(`gouvernance/mandats/${mandat.id}/`, { statut: e.target.value }))}
                    style={{ ...s.champ, padding: "4px 6px" }}>
                    {Object.entries(STATUTS_MANDAT).map(([code, libelle]) => <option key={code} value={code}>{libelle}</option>)}
                  </select>
                </td>
                <td style={s.td}>
                  <button style={btnLigne} onClick={() => window.confirm(`Supprimer le mandat de ${mandat.personne} ?`)
                    && envoyer(api.delete(`gouvernance/mandats/${mandat.id}/`))}>Supprimer</button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
      <form onSubmit={ajouter} style={styles.formulaire}>
        <label>Personne<br /><input required {...champ("personne")} style={{ ...s.champ, minWidth: "200px" }} /></label>
        <label>Fonction<br /><input {...champ("fonction")} placeholder="Administrateur" style={{ ...s.champ, width: "170px" }} /></label>
        <label>Début du mandat<br /><input required type="date" {...champ("date_debut")} style={s.champ} /></label>
        <label>Statut<br />
          <select {...champ("statut")} style={s.champ}>
            <option value="actif">Actif</option>
            <option value="provisoire">Provisoire, à ratifier</option>
          </select>
        </label>
        <label>
          <input type="checkbox" checked={form.est_president} onChange={(e) => setForm({ ...form, est_president: e.target.checked })} />{" "}
          Préside l'organe
        </label>
        <button type="submit" style={s.btnSecondaire}>Ajouter le mandataire</button>
      </form>
      {organe.duree_mandat && (
        <div style={{ ...s.note, marginTop: "6px" }}>L'échéance est calculée : début + {organe.duree_mandat} ans.</div>
      )}
    </div>
  );
}

const styles = {
  formulaire: { display: "flex", gap: "14px", flexWrap: "wrap", alignItems: "end", fontSize: "13px", color: "#71717A" },
};
