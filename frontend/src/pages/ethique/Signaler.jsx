import { useState } from "react";
import { Link } from "react-router-dom";
import api from "../../services/api";
import { Carte } from "../conductor/ui";
import { dateFr, s } from "../conductor/outils";
import { messageErreur } from "../planification/outils";
import { CATEGORIES, FORMATS, MULTIPART, corpsMultipart, dateHeure, erreurPublique } from "./outils";

// Canal d'alerte public, sans connexion (M21-01) : dépôt d'un signalement, puis suivi avec le numéro et le code secret.
const page = { minHeight: "100vh", background: "var(--fond)", padding: "2.5rem 1rem" };
const largeur = { maxWidth: "720px", margin: "0 auto", display: "grid", gap: "1rem" };
const pleine = { ...s.champ, width: "100%", boxSizing: "border-box" };
const etiquette = { ...s.label, marginBottom: "4px" };

function Cadre({ titre, intro, children }) {
  return (
    <div style={page}>
      <main style={largeur}>
        <div>
          <p style={s.note}>IMPACT'LAB · Dispositif d'alerte confidentiel</p>
          <h1 style={s.titre}>{titre}</h1>
          {intro && <p style={s.sousTitre}>{intro}</p>}
        </div>
        {children}
      </main>
    </div>
  );
}

function Pieces({ onChange }) {
  return (
    <label style={{ display: "block" }}><span style={etiquette}>Pièces jointes (facultatif)</span>
      <input type="file" multiple accept={FORMATS} onChange={(e) => onChange([...e.target.files])} />
      <span style={{ ...s.note, display: "block", marginTop: "4px" }}>5 fichiers au plus, 10 Mo chacun : PDF, image, Word, texte, audio ou vidéo.</span>
    </label>
  );
}

const VIDE = { categorie: "", faits: "", lieu: "", date_faits: "", personnes_visees: "", anonyme: true, nom: "", contact: "" };

export function Signaler() {
  const [form, setForm] = useState(VIDE);
  const [fichiers, setFichiers] = useState([]);
  const [envoi, setEnvoi] = useState(false);
  const [erreur, setErreur] = useState("");
  const [recu, setRecu] = useState(null);
  const champ = (cle) => ({ value: form[cle], onChange: (e) => setForm({ ...form, [cle]: e.target.value }), style: pleine });

  const envoyer = (e) => {
    e.preventDefault();
    setEnvoi(true);
    api.post("ethique/signalements/", corpsMultipart(form, fichiers), MULTIPART)
      .then((r) => { setErreur(""); setRecu(r.data); })
      .catch((err) => setErreur(erreurPublique(err, messageErreur)))
      .finally(() => setEnvoi(false));
  };

  if (recu) {
    return (
      <Cadre titre="Signalement reçu">
        <Carte>
          <div style={s.avertissement} role="alert">Notez ces deux informations maintenant : le code secret ne pourra pas vous être renvoyé.</div>
          <p style={{ fontSize: "14px" }}>Numéro de suivi : <strong style={{ fontSize: "18px", letterSpacing: "0.04em" }}>{recu.numero}</strong></p>
          <p style={{ fontSize: "14px", marginTop: "8px" }}>Code secret : <strong style={{ fontSize: "18px", letterSpacing: "0.08em", fontFamily: "monospace" }}>{recu.code}</strong></p>
          <p style={{ ...s.note, marginTop: "12px" }}>Avec eux, vous suivez le traitement et échangez avec le référent éthique, sans donner votre identité. Accusé de réception sous 3 jours ouvrés.</p>
          <div style={{ marginTop: "12px" }}><Link to="/signaler/suivi" style={s.lien}>Suivre mon signalement →</Link></div>
        </Carte>
      </Cadre>
    );
  }

  return (
    <Cadre titre="Signaler un manquement"
      intro="Fraude, abus, harcèlement, conflit d'intérêts… Seuls le référent éthique et le comité d'éthique lisent votre signalement ; une personne que vous mettez en cause n'y a pas accès.">
      <Carte>
        {erreur && <div style={s.erreur} role="alert">{erreur}</div>}
        <form onSubmit={envoyer} style={{ display: "grid", gap: "14px" }}>
          <label><span style={etiquette}>De quoi s'agit-il ?</span>
            <select required {...champ("categorie")}>
              <option value="">Choisir…</option>
              {Object.entries(CATEGORIES).map(([cle, libelle]) => <option key={cle} value={cle}>{libelle}</option>)}
            </select>
          </label>
          <label><span style={etiquette}>Que s'est-il passé ?</span>
            <textarea required rows={6} maxLength={10000} placeholder="Les faits, le plus précisément possible : qui, quoi, comment." {...champ("faits")} />
          </label>
          <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(200px, 1fr))", gap: "12px" }}>
            <label><span style={etiquette}>Où ? (facultatif)</span><input {...champ("lieu")} /></label>
            <label><span style={etiquette}>Quand ? (facultatif)</span><input type="date" {...champ("date_faits")} /></label>
          </div>
          <label><span style={etiquette}>Personnes concernées (facultatif)</span>
            <textarea rows={2} maxLength={2000} placeholder="Noms ou fonctions des personnes en cause, des témoins." {...champ("personnes_visees")} />
          </label>
          <Pieces onChange={setFichiers} />
          <label style={{ display: "flex", gap: "8px", alignItems: "center", fontSize: "14px" }}>
            <input type="checkbox" checked={form.anonyme} onChange={(e) => setForm({ ...form, anonyme: e.target.checked })} />
            Je reste anonyme
          </label>
          {!form.anonyme && (
            <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(200px, 1fr))", gap: "12px" }}>
              <label><span style={etiquette}>Votre nom</span><input required {...champ("nom")} /></label>
              <label><span style={etiquette}>Téléphone ou courriel (facultatif)</span><input {...champ("contact")} /></label>
            </div>
          )}
          <div><button type="submit" disabled={envoi} style={s.btnPrimaire}>{envoi ? "Envoi…" : "Envoyer le signalement"}</button></div>
        </form>
      </Carte>
      <p style={s.note}>Déjà signalé ? <Link to="/signaler/suivi" style={s.lien}>Suivre mon signalement</Link> · <Link to="/login" style={s.lien}>Retour à la connexion</Link></p>
    </Cadre>
  );
}

export function SuiviSignalement() {
  const [acces, setAcces] = useState({ numero: "", code: "" });
  const [suivi, setSuivi] = useState(null);
  const [texte, setTexte] = useState("");
  const [fichiers, setFichiers] = useState([]);
  const [erreur, setErreur] = useState("");
  const echec = (err) => setErreur(erreurPublique(err, messageErreur));

  const ouvrir = (e) => {
    e.preventDefault();
    api.post("ethique/signalements/suivi/", acces).then((r) => { setErreur(""); setSuivi(r.data); }).catch(echec);
  };
  const repondre = (e) => {
    e.preventDefault();
    api.post("ethique/signalements/message/", corpsMultipart({ ...acces, texte }, fichiers), MULTIPART)
      .then((r) => { setErreur(""); setSuivi(r.data); setTexte(""); setFichiers([]); e.target.reset(); }).catch(echec);
  };

  return (
    <Cadre titre="Suivre mon signalement" intro="Le numéro et le code secret vous ont été donnés à l'envoi du signalement.">
      {erreur && <div style={s.erreur} role="alert">{erreur}</div>}
      {!suivi ? (
        <Carte>
          <form onSubmit={ouvrir} style={{ display: "grid", gap: "12px" }}>
            <label><span style={etiquette}>Numéro de suivi</span>
              <input required placeholder="AL-2026-001" value={acces.numero} onChange={(e) => setAcces({ ...acces, numero: e.target.value })} style={pleine} /></label>
            <label><span style={etiquette}>Code secret</span>
              <input required autoComplete="off" value={acces.code} onChange={(e) => setAcces({ ...acces, code: e.target.value })} style={{ ...pleine, fontFamily: "monospace" }} /></label>
            <div><button type="submit" style={s.btnPrimaire}>Ouvrir</button></div>
          </form>
        </Carte>
      ) : (
        <>
          <Carte titre={`Signalement ${suivi.numero}`}>
            <p style={{ fontSize: "14px" }}>{suivi.categorie}, reçu le {dateFr(suivi.date_reception)}. État : <strong>{suivi.statut}</strong>.</p>
            {suivi.pieces > 0 && <p style={{ ...s.note, marginTop: "4px" }}>{suivi.pieces} pièce(s) transmise(s).</p>}
          </Carte>
          <Carte titre="Échanges avec le référent éthique">
            {!suivi.messages.length && <p style={s.note}>Aucun message pour l'instant.</p>}
            <div style={{ display: "grid", gap: "8px" }}>
              {suivi.messages.map((m, i) => (
                <div key={i} style={{ padding: "10px 12px", borderRadius: "10px", background: m.de_lanceur ? "var(--muted)" : "#EAF3FB", justifySelf: m.de_lanceur ? "end" : "start", maxWidth: "85%" }}>
                  <div style={s.note}>{m.de_lanceur ? "Vous" : "Référent éthique"} · {dateHeure(m.date)}</div>
                  <div style={{ fontSize: "14px", whiteSpace: "pre-wrap", marginTop: "2px" }}>{m.texte}</div>
                </div>
              ))}
            </div>
            {!suivi.close ? (
              <form onSubmit={repondre} style={{ display: "grid", gap: "10px", marginTop: "14px" }}>
                <label><span style={etiquette}>Votre message</span>
                  <textarea rows={3} maxLength={10000} value={texte} onChange={(e) => setTexte(e.target.value)} style={pleine} /></label>
                <Pieces onChange={setFichiers} />
                <div><button type="submit" style={s.btnPrimaire}>Envoyer</button></div>
              </form>
            ) : <p style={{ ...s.note, marginTop: "12px" }}>Ce signalement est clos.</p>}
          </Carte>
        </>
      )}
      <p style={s.note}><Link to="/signaler" style={s.lien}>Faire un nouveau signalement</Link> · <Link to="/login" style={s.lien}>Retour à la connexion</Link></p>
    </Cadre>
  );
}
