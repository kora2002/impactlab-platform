import { useState } from "react";
import api from "../../services/api";
import Fenetre from "../../components/ui/Fenetre";
import { Pastille } from "../conductor/ui";
import { s } from "../conductor/outils";
import { messageErreur } from "../planification/outils";
import { formLigne } from "../projets/outils";
import { Choix } from "../projets/ui";
import { EMPLOIS, ETATS, STATUTS, VAGUES } from "./outils";

export const EtatEnquete = ({ etat }) => <Pastille niveau={ETATS[etat][1]}>{ETATS[etat][0]}</Pastille>;

const nombre = (v) => (v === "" || v === null || v === undefined ? null : Number(v));
const OUI_NON = [["oui", "Oui"], ["non", "Non"]];

// Saisie d'une enquête de suivi : statut, puis la grille fixe quand elle est répondue (M26-01).
export function SaisieEnquete({ enquete, nom, onFermer, onEnregistre }) {
  const [form, setForm] = useState({
    statut: enquete.statut === "a_faire" ? "repondue" : enquete.statut, date_reponse: enquete.date_reponse || "",
    emploi: enquete.emploi || "", revenu_mensuel: enquete.revenu_mensuel ?? "",
    entreprise_active: enquete.entreprise_active === null ? "" : enquete.entreprise_active ? "oui" : "non",
    emplois_crees: enquete.emplois_crees ?? "", financements_leves: enquete.financements_leves ?? "", commentaire: enquete.commentaire || "",
  });
  const [erreur, setErreur] = useState("");
  const champ = (cle) => ({ value: form[cle], onChange: (e) => setForm({ ...form, [cle]: e.target.value }) });
  const enregistrer = (e) => {
    e.preventDefault();
    api.patch(`mesure-impact/enquetes/${enquete.id}/`, {
      ...form, date_reponse: form.date_reponse || null, revenu_mensuel: nombre(form.revenu_mensuel),
      entreprise_active: form.entreprise_active === "" ? null : form.entreprise_active === "oui",
      emplois_crees: nombre(form.emplois_crees), financements_leves: nombre(form.financements_leves),
    }).then(() => { onEnregistre(); onFermer(); }).catch((err) => setErreur(messageErreur(err)));
  };
  const repondue = form.statut === "repondue";
  return (
    <Fenetre titre={`Enquête ${VAGUES[enquete.vague].toLowerCase()} — ${nom}`} onFermer={onFermer}>
      {erreur && <div style={s.erreur}>{erreur}</div>}
      <form onSubmit={enregistrer} style={{ display: "grid", gap: "10px" }}>
        <div style={formLigne}>
          <label>Statut<br /><Choix valeur={form.statut} libelle="Statut de l'enquête" options={Object.entries(STATUTS)} onChange={(statut) => setForm({ ...form, statut })} /></label>
          <label>Date<br /><input type="date" {...champ("date_reponse")} style={s.champ} /></label>
        </div>
        {repondue && (
          <>
            <div style={formLigne}>
              <label>Situation d'emploi<br /><Choix valeur={form.emploi} vide="Choisir…" libelle="Situation d'emploi" options={Object.entries(EMPLOIS)} onChange={(emploi) => setForm({ ...form, emploi })} /></label>
              <label>Revenu mensuel (FCFA)<br /><input type="number" min="0" {...champ("revenu_mensuel")} style={{ ...s.champ, width: "140px" }} /></label>
            </div>
            <div style={formLigne}>
              <label>Entreprise active<br /><Choix valeur={form.entreprise_active} vide="Sans objet" libelle="Entreprise active" options={OUI_NON} onChange={(entreprise_active) => setForm({ ...form, entreprise_active })} /></label>
              <label>Emplois créés<br /><input type="number" min="0" {...champ("emplois_crees")} style={{ ...s.champ, width: "100px" }} /></label>
              <label>Financements levés (FCFA)<br /><input type="number" min="0" {...champ("financements_leves")} style={{ ...s.champ, width: "140px" }} /></label>
            </div>
          </>
        )}
        <label>Commentaire<br /><textarea rows={2} {...champ("commentaire")} style={{ ...s.champ, width: "100%" }} /></label>
        <div style={s.note}>Sans date, la date du jour est retenue. Une enquête non répondue ne garde pas la grille.</div>
        <div><button type="submit" style={s.btnPrimaire}>Enregistrer</button></div>
      </form>
    </Fenetre>
  );
}
