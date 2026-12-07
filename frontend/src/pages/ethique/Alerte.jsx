import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import api from "../../services/api";
import { Carte, Etat, Ligne, Pastille } from "../conductor/ui";
import { dateFr, s, telecharger, texte, useDonnees } from "../conductor/outils";
import { btnLigne, messageErreur } from "../planification/outils";
import { aujourdHui, formLigne } from "../projets/outils";
import { Choix, Tableau } from "../projets/ui";
import { CATEGORIES, FORMATS, MULTIPART, NIVEAUX, QUALITES_AUDITION, STATUTS, corpsMultipart, dateHeure } from "./outils";

// Fiche d'enquête d'une alerte (M21-02 à 04) : circuit et délais, mis en cause, auditions, pièces, échanges, journal.
const zone = { ...s.champ, width: "100%", boxSizing: "border-box" };

export default function Alerte() {
  const { id } = useParams();
  const ressource = useDonnees(`ethique/alertes/${id}/`);
  const [erreur, setErreur] = useState("");
  const envoyer = (requete) => requete.then(() => { setErreur(""); ressource.recharger(); return true; })
    .catch((err) => { setErreur(messageErreur(err)); return false; });
  const url = `ethique/alertes/${id}/`;
  return (
    <div>
      <Link to="/ethique?onglet=alertes" style={{ ...s.lien, fontSize: "13px" }}>← Registre des alertes</Link>
      <Etat ressource={ressource}>
        {(a) => (
          <>
            <div style={{ ...s.entete, marginTop: "8px" }}>
              <div>
                <h1 style={s.titre}>Alerte {a.numero}</h1>
                <p style={s.sousTitre}>{CATEGORIES[a.categorie]} · reçue le {dateFr(a.date_reception)}</p>
              </div>
              <div style={{ display: "flex", gap: "8px", alignItems: "center", flexWrap: "wrap" }}>
                <Pastille niveau={STATUTS[a.statut][1]}>{STATUTS[a.statut][0]}</Pastille>
                {a.echeance && <span style={s.note}>{a.echeance.libelle} : {dateFr(a.echeance.date)}</span>}
                {a.retard && <Pastille niveau="rouge">En retard</Pastille>}
              </div>
            </div>
            {erreur && <div style={s.erreur} role="alert">{erreur}</div>}
            <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(420px, 1fr))", gap: "1rem", alignItems: "start" }}>
              <div style={{ display: "grid", gap: "1rem" }}>
                <Carte titre="Signalement">
                  <p style={{ fontSize: "14px", whiteSpace: "pre-wrap" }}>{a.faits}</p>
                  <div style={{ marginTop: "10px" }}>
                    <Ligne libelle="Lieu">{texte(a.lieu)}</Ligne>
                    <Ligne libelle="Date des faits">{dateFr(a.date_faits)}</Ligne>
                    <Ligne libelle="Personnes citées">{texte(a.personnes_visees)}</Ligne>
                    <Ligne libelle="Lanceur d'alerte">{a.anonyme ? "Anonyme" : `${a.nom}${a.contact ? ` · ${a.contact}` : ""}`}</Ligne>
                  </div>
                </Carte>
                <Traitement alerte={a} url={url} envoyer={envoyer} />
                <MisEnCause alerte={a} url={url} envoyer={envoyer} />
              </div>
              <div style={{ display: "grid", gap: "1rem" }}>
                <Echanges alerte={a} url={url} envoyer={envoyer} />
                <Auditions alerte={a} url={url} envoyer={envoyer} />
                <Pieces alerte={a} url={url} envoyer={envoyer} setErreur={setErreur} />
                <Carte titre="Journal d'accès">
                  <Tableau vide="—" colonnes={["Date", "Compte", "Action"]} lignes={a.journal.map((j) => [dateHeure(j.date), j.compte_nom, j.action])} />
                </Carte>
              </div>
            </div>
          </>
        )}
      </Etat>
    </div>
  );
}

// ─── Circuit ──────────────────────────────────────────────────────────────────

function Traitement({ alerte: a, url, envoyer }) {
  const [form, setForm] = useState({ texte: "", motif: "", conclusions: "", niveau: "", sanction: "", reponse: a.reponse, decision: "", recours: "", issue: "" });
  const zoneDe = (cle, props = {}) => <textarea rows={3} value={form[cle]} onChange={(e) => setForm({ ...form, [cle]: e.target.value })} style={zone} {...props} />;
  const agir = (action, corps) => envoyer(api.post(`${url}${action}/`, corps));
  const champ = (libelle, contenu) => <label style={{ display: "block", fontSize: "13px", color: "var(--texte-doux)" }}>{libelle}<br />{contenu}</label>;

  return (
    <Carte titre="Traitement">
      <div style={{ marginBottom: "10px" }}>
        {a.date_accuse && <Ligne libelle="Réception accusée">{dateFr(a.date_accuse)}</Ligne>}
        {a.date_recevabilite && <Ligne libelle="Recevabilité">{a.recevable ? "Recevable" : "Irrecevable"} le {dateFr(a.date_recevabilite)}{a.motif_recevabilite && ` — ${a.motif_recevabilite}`}</Ligne>}
        {a.date_conclusions && <Ligne libelle="Conclusions">{dateFr(a.date_conclusions)} — {a.niveau ? `niveau ${NIVEAUX[a.niveau]}` : "faits non établis"}</Ligne>}
        {a.conclusions && <p style={{ fontSize: "13.5px", whiteSpace: "pre-wrap", margin: "6px 0" }}>{a.conclusions}</p>}
        {a.sanction && <Ligne libelle="Sanction proposée">{a.sanction}</Ligne>}
        {a.reponse && <Ligne libelle="Réponse du mis en cause">{a.reponse}</Ligne>}
        {a.decision && <Ligne libelle={`Décision du ${dateFr(a.date_decision)}`}>{a.decision}</Ligne>}
        {a.recours && <Ligne libelle={`Recours du ${dateFr(a.date_recours)}`}>{a.recours}</Ligne>}
        {a.issue_recours && <Ligne libelle="Issue du recours">{a.issue_recours}</Ligne>}
        {a.date_cloture && <Ligne libelle="Close le">{dateFr(a.date_cloture)}</Ligne>}
      </div>
      <div style={{ display: "grid", gap: "10px" }}>
        {a.statut === "recue" && (
          <>
            {champ("Message au lanceur (facultatif, un message type part sinon)", zoneDe("texte"))}
            <div><button type="button" style={s.btnPrimaire} onClick={() => agir("accuser", { texte: form.texte })}>Accuser réception</button></div>
          </>
        )}
        {a.statut === "accusee" && (
          <>
            {champ("Motif (exigé pour une irrecevabilité)", zoneDe("motif", { rows: 2 }))}
            <div style={{ display: "flex", gap: "8px" }}>
              <button type="button" style={s.btnPrimaire} onClick={() => agir("statuer", { recevable: true, motif: form.motif })}>Recevable : ouvrir l'enquête</button>
              <button type="button" style={s.btnSecondaire} onClick={() => agir("statuer", { recevable: false, motif: form.motif })}>Irrecevable</button>
            </div>
          </>
        )}
        {a.statut === "enquete" && (
          <>
            {champ("Conclusions de l'enquête", zoneDe("conclusions", { rows: 4 }))}
            <div style={formLigne}>
              <label>Niveau de faute<br /><Choix valeur={form.niveau} vide="Faits non établis" libelle="Niveau de faute" options={Object.entries(NIVEAUX)} onChange={(niveau) => setForm({ ...form, niveau })} /></label>
              <label style={{ flex: 1 }}>Sanction proposée<br /><input value={form.sanction} onChange={(e) => setForm({ ...form, sanction: e.target.value })} style={zone} /></label>
            </div>
            <div><button type="button" style={s.btnPrimaire} onClick={() => agir("conclure", { conclusions: form.conclusions, niveau: form.niveau, sanction: form.sanction })}>Rendre les conclusions</button></div>
            <div style={s.note}>La personne mise en cause dispose ensuite de 10 jours ouvrés pour répondre.</div>
          </>
        )}
        {a.statut === "conclue" && (
          <>
            {champ("Réponse de la personne mise en cause", zoneDe("reponse", { rows: 2 }))}
            {champ("Décision", zoneDe("decision"))}
            <div><button type="button" style={s.btnPrimaire} onClick={() => agir("decider", { decision: form.decision, reponse: form.reponse })}>Décider</button></div>
          </>
        )}
        {a.statut === "decidee" && (
          <>
            {!a.date_recours && champ("Recours (15 jours ouvrés après la décision)", zoneDe("recours", { rows: 2 }))}
            {!a.date_recours && <div><button type="button" style={s.btnSecondaire} onClick={() => agir("recours", { recours: form.recours })}>Enregistrer le recours</button></div>}
            {a.date_recours && champ("Issue du recours", zoneDe("issue", { rows: 2 }))}
            <div><button type="button" style={s.btnPrimaire} onClick={() => agir("clore", { issue: form.issue })}>Clore l'alerte</button></div>
          </>
        )}
      </div>
    </Carte>
  );
}

// ─── Mis en cause et mesures conservatoires ───────────────────────────────────

function MisEnCause({ alerte: a, url, envoyer }) {
  const comptes = useDonnees("ethique/comptes/");
  const [choisis, setChoisis] = useState(a.mis_en_cause);
  const [mesures, setMesures] = useState(a.mesures_conservatoires);
  const basculer = (idCompte) => setChoisis(choisis.includes(idCompte) ? choisis.filter((x) => x !== idCompte) : [...choisis, idCompte]);
  return (
    <Carte titre="Personnes mises en cause et mesures conservatoires">
      <Etat ressource={comptes}>
        {(liste) => (
          <div style={{ display: "flex", flexWrap: "wrap", gap: "6px 14px", fontSize: "13.5px", maxHeight: "160px", overflowY: "auto" }}>
            {liste.map((c) => (
              <label key={c.id} style={{ display: "flex", gap: "6px", alignItems: "center" }}>
                <input type="checkbox" checked={choisis.includes(c.id)} onChange={() => basculer(c.id)} />{c.nom}
              </label>
            ))}
          </div>
        )}
      </Etat>
      <label style={{ display: "block", marginTop: "10px", fontSize: "13px", color: "var(--texte-doux)" }}>Mesures conservatoires<br />
        <textarea rows={2} value={mesures} onChange={(e) => setMesures(e.target.value)} style={zone} placeholder="Suspension, changement d'affectation, protection du lanceur…" />
      </label>
      <div style={{ marginTop: "8px" }}>
        <button type="button" style={s.btnPrimaire} onClick={() => envoyer(api.patch(url, { mis_en_cause: choisis, mesures_conservatoires: mesures }))}>Enregistrer</button>
      </div>
      <div style={{ ...s.note, marginTop: "8px" }}>Un compte mis en cause perd l'accès à cette alerte, y compris s'il est habilité, et n'est plus prévenu de ses suites.</div>
    </Carte>
  );
}

// ─── Échanges, auditions, pièces ──────────────────────────────────────────────

function Echanges({ alerte: a, url, envoyer }) {
  const [message, setMessage] = useState("");
  return (
    <Carte titre="Échanges avec le lanceur">
      <div style={{ display: "grid", gap: "8px" }}>
        {!a.messages.length && <div style={s.note}>Aucun échange.</div>}
        {a.messages.map((m) => (
          <div key={m.id} style={{ padding: "8px 12px", borderRadius: "10px", background: m.auteur_nom ? "#EAF3FB" : "var(--muted)" }}>
            <div style={s.note}>{m.auteur_nom || "Lanceur d'alerte"} · {dateHeure(m.date)}</div>
            <div style={{ fontSize: "13.5px", whiteSpace: "pre-wrap" }}>{m.texte}</div>
          </div>
        ))}
      </div>
      {a.statut !== "close" && (
        <form style={{ marginTop: "10px", display: "grid", gap: "8px" }} onSubmit={(e) => {
          e.preventDefault();
          envoyer(api.post(`${url}messages/`, { texte: message })).then((ok) => ok && setMessage(""));
        }}>
          <textarea rows={2} required value={message} onChange={(e) => setMessage(e.target.value)} aria-label="Message au lanceur" style={zone} />
          <div><button type="submit" style={s.btnSecondaire}>Envoyer au lanceur</button></div>
          <div style={s.note}>Le lanceur lit ce message sur sa page de suivi, signé « Référent éthique » : votre nom ne lui est pas montré.</div>
        </form>
      )}
    </Carte>
  );
}

const AUDITION = { date: aujourdHui(), personne: "", qualite: "temoin", compte_rendu: "" };

function Auditions({ alerte: a, url, envoyer }) {
  const [form, setForm] = useState(AUDITION);
  const ouverte = ["enquete", "conclue"].includes(a.statut);
  return (
    <Carte titre="Auditions">
      <Tableau vide="Aucune audition." colonnes={["Date", "Personne", "Qualité", "Compte rendu"]}
        lignes={a.auditions.map((x) => [dateFr(x.date), x.personne, QUALITES_AUDITION[x.qualite], <span key="c" style={{ whiteSpace: "pre-wrap" }}>{x.compte_rendu}</span>])} />
      {ouverte && (
        <form style={{ display: "grid", gap: "8px", marginTop: "10px" }} onSubmit={(e) => {
          e.preventDefault();
          envoyer(api.post(`${url}auditions/`, form)).then((ok) => ok && setForm(AUDITION));
        }}>
          <div style={formLigne}>
            <label>Date<br /><input type="date" required value={form.date} onChange={(e) => setForm({ ...form, date: e.target.value })} style={s.champ} /></label>
            <label>Personne<br /><input required value={form.personne} onChange={(e) => setForm({ ...form, personne: e.target.value })} style={s.champ} /></label>
            <label>Qualité<br /><Choix valeur={form.qualite} libelle="Qualité" options={Object.entries(QUALITES_AUDITION)} onChange={(qualite) => setForm({ ...form, qualite })} /></label>
          </div>
          <textarea rows={3} required placeholder="Compte rendu" value={form.compte_rendu} onChange={(e) => setForm({ ...form, compte_rendu: e.target.value })} aria-label="Compte rendu" style={zone} />
          <div><button type="submit" style={s.btnSecondaire}>Noter l'audition</button></div>
        </form>
      )}
    </Carte>
  );
}

function Pieces({ alerte: a, url, envoyer, setErreur }) {
  const [fichier, setFichier] = useState(null);
  const [libelle, setLibelle] = useState("");
  return (
    <Carte titre="Pièces et preuves">
      <Tableau vide="Aucune pièce." colonnes={["Pièce", "Versée par", "Le", ""]}
        lignes={a.pieces.map((p) => [p.libelle || p.nom, p.deposee_par_nom || "Lanceur d'alerte", dateHeure(p.date),
          <button key="t" type="button" style={btnLigne} onClick={() => telecharger(`ethique/pieces/${p.id}/`, p.nom).catch((err) => setErreur(messageErreur(err)))}>Télécharger</button>])} />
      {a.statut !== "close" && (
        <form style={{ ...formLigne, marginTop: "10px" }} onSubmit={(e) => {
          e.preventDefault();
          envoyer(api.post(`${url}pieces/`, corpsMultipart({ libelle, fichier }), MULTIPART)).then((ok) => { if (ok) { setLibelle(""); setFichier(null); e.target.reset(); } });
        }}>
          <label>Fichier<br /><input type="file" required accept={FORMATS} onChange={(e) => setFichier(e.target.files[0])} /></label>
          <label>Libellé<br /><input value={libelle} onChange={(e) => setLibelle(e.target.value)} style={s.champ} /></label>
          <button type="submit" style={s.btnSecondaire}>Verser au dossier</button>
        </form>
      )}
      <div style={{ ...s.note, marginTop: "8px" }}>Les pièces ne sont pas accessibles par lien : chaque téléchargement est inscrit au journal.</div>
    </Carte>
  );
}
