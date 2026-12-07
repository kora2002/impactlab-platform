import { useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import api from "../../services/api";
import { useAuth } from "../../contexts/useAuth";
import { Carte, Etat, Ligne, Pastille } from "../conductor/ui";
import { dateFr, s, useDonnees } from "../conductor/outils";
import { Saisie } from "../planification/Mab";
import { fcfa, messageErreur } from "../planification/outils";
import { aujourdHui, formLigne } from "../projets/outils";
import { Choix, Tableau } from "../projets/ui";
import { CATEGORIES, ETAPES, FINS, MODES, NATURES, ROLES_PAIEMENT, STATUTS, STATUTS_SANCTION, TEINTE_STATUT, TYPES, TYPES_SANCTION, nomComplet } from "./outils";

const ouiNon = (v) => (v === null || v === undefined ? "—" : v ? "Oui" : "Non");
const COORDONNEES = [["email", "Courriel", "email"], ["telephone", "Téléphone", "text"], ["adresse", "Adresse", "text"], ["competences", "Compétences", "text"]];

// Fiche d'un membre (M12-03) : identité, circuit d'admission, perte de qualité, paiements et sanctions.
export default function Membre() {
  const { id } = useParams();
  const navigate = useNavigate();
  const { utilisateur } = useAuth();
  const estDirection = utilisateur?.role === "direction";
  const peutPayer = ROLES_PAIEMENT.includes(utilisateur?.role);
  const ressource = useDonnees(`membres/membres/${id}/`);
  const [message, setMessage] = useState({ erreur: "", succes: "" });
  const envoyer = (requete, succes = "") => {
    setMessage({ erreur: "", succes: "" });
    return requete.then(() => { setMessage({ erreur: "", succes }); ressource.recharger(); return true; })
      .catch((err) => { setMessage({ erreur: messageErreur(err), succes: "" }); return false; });
  };
  const supprimer = () => {
    if (!window.confirm("Supprimer définitivement cette demande d'adhésion ?")) return;
    api.delete(`membres/membres/${id}/`).then(() => navigate("/membres")).catch((err) => setMessage({ erreur: messageErreur(err), succes: "" }));
  };
  return (
    <div>
      <Link to="/membres" style={s.lien}>← Membres et cotisations</Link>
      {message.erreur && <div style={s.erreur}>{message.erreur}</div>}
      {message.succes && <div style={s.succes}>{message.succes}</div>}
      <Etat ressource={ressource}>
        {(m) => (
          <div>
            <div style={s.entete}>
              <div>
                <h1 style={s.titre}>{nomComplet(m)}</h1>
                <p style={s.sousTitre}>
                  {m.numero ? `${m.numero} · ` : ""}{TYPES[m.type]} · {CATEGORIES[m.categorie]} · <Pastille niveau={TEINTE_STATUT[m.statut]}>{STATUTS[m.statut]}</Pastille>
                </p>
              </div>
            </div>
            <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(320px, 1fr))", gap: "1rem", marginBottom: "1rem" }}>
              <Carte titre="Fiche">
                {m.type === "morale" && <Ligne libelle="Représentant">{m.representant || "—"}</Ligne>}
                {COORDONNEES.map(([champ, libelle, type]) => (
                  <Ligne key={champ} libelle={libelle}>
                    <Saisie key={`${champ}${m[champ]}`} type={type} valeur={m[champ]} largeur={220} peutEcrire={estDirection} libelle={libelle}
                      onSauve={(v) => envoyer(api.patch(`membres/membres/${id}/`, { [champ]: v }))} />
                  </Ligne>
                ))}
                <Ligne libelle="Demande reçue le">{dateFr(m.date_demande)}</Ligne>
                <Ligne libelle="Membre depuis le">{dateFr(m.date_adhesion)}</Ligne>
                {m.date_fin && <Ligne libelle={`${STATUTS[m.statut]} le`}>{dateFr(m.date_fin)}{m.motif_fin ? ` — ${m.motif_fin}` : ""}</Ligne>}
              </Carte>
              <Carte titre="Situation aujourd'hui">
                <Ligne libelle="Avis du Bureau exécutif">{m.avis_be ? (m.avis_be === "favorable" ? "Favorable" : "Défavorable") : "—"}</Ligne>
                <Ligne libelle="À jour de cotisation">{ouiNon(m.a_jour)}</Ligne>
                <Ligne libelle="Suspendu">{ouiNon(m.suspendu)}</Ligne>
                <Ligne libelle="Peut voter à l'AG">{ouiNon(m.votant)}</Ligne>
                {estDirection && <Actions m={m} envoyer={envoyer} supprimer={supprimer} />}
              </Carte>
            </div>
            <Paiements key={m.statut} m={m} peutPayer={peutPayer} envoyer={envoyer} />
            <Carte titre="Sanctions">
              <Tableau vide="Aucune sanction." colonnes={["Sanction", "Saisine", "Motif", "Statut", "Décision"]}
                lignes={m.sanctions.map((x) => [TYPES_SANCTION[x.type], dateFr(x.date_saisine), x.motif, STATUTS_SANCTION[x.statut],
                  x.date_decision ? `${dateFr(x.date_decision)}${x.fin_suspension ? ` → ${dateFr(x.fin_suspension)}` : ""}` : "—"])} />
              {estDirection && <div style={{ ...s.note, marginTop: "8px" }}>Les sanctions se saisissent et se prononcent depuis l'onglet <Link to="/membres?onglet=sanctions" style={s.lien}>Sanctions</Link>.</div>}
            </Carte>
          </div>
        )}
      </Etat>
    </div>
  );
}

function Actions({ m, envoyer, supprimer }) {
  const [fin, setFin] = useState({ nature: "demission", date: aujourdHui(), motif: "" });
  const etapes = ETAPES.filter(([, , depart]) => depart === m.statut);
  const action = (nom, corps) => envoyer(api.post(`membres/membres/${m.id}/${nom}/`, corps));
  return (
    <div style={{ marginTop: "12px" }}>
      {(etapes.length > 0 || ["demande", "verifiee", "avis_be"].includes(m.statut)) && (
        <div style={{ display: "flex", flexWrap: "wrap", gap: "8px" }}>
          {etapes.map(([nom, libelle, , corps]) => (
            <button key={libelle} style={s.btnPrimaire} onClick={() => action(nom, corps)}>{libelle}</button>
          ))}
          {["demande", "verifiee", "avis_be"].includes(m.statut) && <button style={s.btnSecondaire} onClick={() => action("refuser", {})}>Refuser la demande</button>}
          {m.statut === "demande" && <button style={s.btnSecondaire} onClick={supprimer}>Supprimer la demande</button>}
        </div>
      )}
      {m.statut === "agreee" && <div style={{ ...s.note, marginTop: "8px" }}>L'activation attribue le numéro de membre ; elle suppose le droit d'adhésion payé.</div>}
      {m.statut === "actif" && (
        <form style={{ ...formLigne, marginTop: "8px" }} onSubmit={(e) => { e.preventDefault(); action("fin", fin); }}>
          <label>Fin de qualité<br /><Choix valeur={fin.nature} libelle="Nature de la fin" options={Object.entries(FINS)} onChange={(nature) => setFin({ ...fin, nature })} /></label>
          <label>Le<br /><input type="date" required value={fin.date} onChange={(e) => setFin({ ...fin, date: e.target.value })} style={s.champ} /></label>
          <label>Motif<br /><input value={fin.motif} onChange={(e) => setFin({ ...fin, motif: e.target.value })} style={s.champ} /></label>
          <button type="submit" style={s.btnSecondaire}>Enregistrer</button>
        </form>
      )}
    </div>
  );
}

function Paiements({ m, peutPayer, envoyer }) {
  const vide = { nature: m.statut === "actif" ? "cotisation" : "adhesion", annee: new Date().getFullYear(), montant: "", date: aujourdHui(), mode: "mobile_money", reference: "" };
  const [form, setForm] = useState(vide);
  const enregistrer = (e) => {
    e.preventDefault();
    envoyer(api.post("membres/paiements/", { ...form, membre: m.id }), "Paiement enregistré.").then((ok) => { if (ok) setForm(vide); });
  };
  return (
    <Carte titre="Paiements" style={{ marginBottom: "1rem" }}>
      {peutPayer && !["refusee", "demission", "deces", "radiation"].includes(m.statut) && (
        <form onSubmit={enregistrer} style={{ ...formLigne, marginBottom: "12px" }}>
          <label>Nature<br /><Choix valeur={form.nature} libelle="Nature" options={Object.entries(NATURES)} onChange={(nature) => setForm({ ...form, nature })} /></label>
          <label>Année<br /><input type="number" required value={form.annee} onChange={(e) => setForm({ ...form, annee: e.target.value })} style={{ ...s.champ, width: "90px" }} /></label>
          <label>Montant (FCFA)<br /><input type="number" min="1" required value={form.montant} onChange={(e) => setForm({ ...form, montant: e.target.value })} style={{ ...s.champ, width: "120px" }} /></label>
          <label>Date<br /><input type="date" required value={form.date} onChange={(e) => setForm({ ...form, date: e.target.value })} style={s.champ} /></label>
          <label>Mode<br /><Choix valeur={form.mode} libelle="Mode de paiement" options={Object.entries(MODES)} onChange={(mode) => setForm({ ...form, mode })} /></label>
          <label>Référence<br /><input value={form.reference} onChange={(e) => setForm({ ...form, reference: e.target.value })} style={s.champ} /></label>
          <button type="submit" style={s.btnPrimaire}>Enregistrer</button>
        </form>
      )}
      <Tableau vide="Aucun paiement." colonnes={["Reçu", "Nature", "Année", "Montant (FCFA)", "Date", "Mode", "Référence"]}
        lignes={m.paiements.map((p) => [p.numero_recu, NATURES[p.nature], p.annee, fcfa(p.montant), dateFr(p.date), MODES[p.mode], p.reference || "—"])} />
    </Carte>
  );
}
