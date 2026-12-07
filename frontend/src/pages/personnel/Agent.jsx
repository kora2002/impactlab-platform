import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import api from "../../services/api";
import { Carte, Etat, Ligne } from "../conductor/ui";
import { dateFr, s, texte, useDonnees } from "../conductor/outils";
import { Saisie } from "../planification/Mab";
import { btnLigne, fcfa, messageErreur } from "../planification/outils";
import { aujourdHui, formLigne } from "../projets/outils";
import { Choix, Tableau } from "../projets/ui";
import { heures } from "../benevoles/outils";
import { Solde, Statut } from "./Personnel";
import { CONTRATS, SEXES, STATUTS_ABSENCE, STATUTS_FEUILLE, jours, moisFr, nomComplet } from "./outils";

const CHAMPS = [["prenom", "Prénom", "text"], ["nom", "Nom", "text"], ["date_naissance", "Date de naissance", "date"], ["email", "Courriel", "email"],
  ["telephone", "Téléphone", "text"], ["adresse", "Adresse", "text"], ["numero_cnps", "N° CNPS", "text"], ["entite", "Entité", "text"],
  ["date_entree", "Entrée le", "date"], ["date_sortie", "Sortie le", "date"], ["motif_sortie", "Motif de sortie", "text"], ["notes", "Notes", "text"]];

// Fiche d'un agent (M15) : dossier, contrats, pièces, congés, absences et feuilles. Direction en écriture, Finances et l'agent en lecture.
export default function Agent() {
  const { id } = useParams();
  const moi = useDonnees("personnel/moi/");
  const ressource = useDonnees(`personnel/agents/${id}/`);
  const [erreur, setErreur] = useState("");
  const direction = Boolean(moi.data?.direction);
  const envoyer = (requete) => {
    setErreur("");
    return requete.then(() => { ressource.recharger(); return true; }).catch((err) => { setErreur(messageErreur(err)); return false; });
  };
  const maj = (corps) => envoyer(api.patch(`personnel/agents/${id}/`, corps));
  return (
    <div>
      <Link to="/personnel" style={s.lien}>← Personnel</Link>
      {erreur && <div style={s.erreur}>{erreur}</div>}
      <Etat ressource={ressource}>
        {(a) => (
          <div>
            <div style={s.entete}>
              <div>
                <h1 style={s.titre}>{nomComplet(a)}</h1>
                <p style={s.sousTitre}>{a.matricule} · {a.entite}{a.contrats[0] ? ` · ${a.contrats[0].poste}` : ""}{a.date_sortie ? ` · sorti le ${dateFr(a.date_sortie)}` : ""}</p>
              </div>
            </div>
            <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(320px, 1fr))", gap: "1rem", marginBottom: "1rem" }}>
              <Carte titre="Dossier">
                {CHAMPS.map(([champ, libelle, type]) => (
                  <Ligne key={champ} libelle={libelle}>
                    <Saisie key={`${champ}${a[champ]}`} type={type} valeur={a[champ]} largeur={type === "date" ? 150 : 220} afficher={type === "date" ? dateFr : undefined}
                      peutEcrire={direction} libelle={libelle} onSauve={(v) => maj({ [champ]: v || (type === "date" ? null : "") })} />
                  </Ligne>
                ))}
                <Ligne libelle="Sexe">
                  <Choix valeur={a.sexe} vide="—" libelle="Sexe" peutEcrire={direction} options={Object.entries(SEXES)} onChange={(sexe) => maj({ sexe })} />
                </Ligne>
                <Ligne libelle="Supérieur">
                  {direction ? <ChoixSuperieur agent={a} onChange={(superieur) => maj({ superieur: superieur || null })} /> : texte(a.superieur_nom)}
                </Ligne>
                <Ligne libelle="Compte utilisateur">
                  {direction ? <ChoixCompte valeur={a.compte} onChange={(compte) => maj({ compte: compte || null })} /> : texte(a.compte_nom)}
                </Ligne>
              </Carte>
              <Carte titre="Congés">
                <Ligne libelle="Acquis">{jours(a.solde.acquis)}</Ligne>
                <Ligne libelle="Ajustements">{jours(a.solde.ajustements)}</Ligne>
                <Ligne libelle="Congés validés">{jours(a.solde.pris)}</Ligne>
                <Ligne libelle="Solde"><strong><Solde valeur={a.solde.solde} /></strong></Ligne>
                <div style={{ ...s.note, margin: "8px 0" }}>Acquis : jours par mois complet de service. Les ajustements portent la reprise de solde, l'ancienneté et les régularisations.</div>
                {direction && <AjoutAjustement agent={a.id} envoyer={envoyer} />}
                <Tableau vide="Aucun ajustement." colonnes={["Date", "Jours", "Motif", ""]}
                  lignes={a.ajustements.map((j) => [dateFr(j.date), jours(j.jours), j.motif,
                    direction && <button key="x" style={btnLigne} onClick={() => envoyer(api.delete(`personnel/ajustements/${j.id}/`))}>Supprimer</button>])} />
              </Carte>
            </div>
            <Carte titre="Contrats" style={{ marginBottom: "1rem" }}>
              {direction && <AjoutContrat agent={a.id} envoyer={envoyer} />}
              <Tableau vide="Aucun contrat." colonnes={["Type", "Poste", "Du", "Au", "Salaire brut mensuel (FCFA)", "Note", ""]}
                lignes={a.contrats.map((c) => [CONTRATS[c.type], c.poste, dateFr(c.debut), c.fin ? dateFr(c.fin) : "en cours", fcfa(c.salaire_brut), texte(c.note),
                  direction && <button key="x" style={btnLigne} onClick={() => envoyer(api.delete(`personnel/contrats/${c.id}/`))}>Supprimer</button>])} />
              <div style={{ ...s.note, marginTop: "8px" }}>Un avenant est un nouveau contrat : renseignez d'abord la fin du précédent.</div>
            </Carte>
            <Carte titre="Pièces administratives" style={{ marginBottom: "1rem" }}>
              {direction && <AjoutPiece agent={a.id} envoyer={envoyer} />}
              <Tableau vide="Aucune pièce." colonnes={["Pièce", "Ajoutée le", ""]}
                lignes={a.pieces.map((p) => [<a key="p" href={p.fichier} target="_blank" rel="noreferrer" style={s.lien}>{p.libelle}</a>, dateFr(p.date),
                  direction && <button key="x" style={btnLigne} onClick={() => envoyer(api.delete(`personnel/pieces/${p.id}/`))}>Supprimer</button>])} />
            </Carte>
            <Carte titre="Absences" style={{ marginBottom: "1rem" }}>
              <Tableau vide="Aucune absence." colonnes={["Absence", "Du", "Au", "Jours", "Statut", "Motif", "Décision"]}
                lignes={a.absences.map((x) => [x.type_libelle, dateFr(x.debut), dateFr(x.fin), x.jours, <Statut key="s" statut={x.statut} libelles={STATUTS_ABSENCE} />,
                  texte(x.motif), x.decide_le ? `${dateFr(x.decide_le)}${x.note ? ` : ${x.note}` : ""}` : "—"])} />
              <div style={{ ...s.note, marginTop: "8px" }}>Les demandes se font dans l'onglet <Link to="/personnel?onglet=absences" style={s.lien}>Congés et absences</Link>.</div>
            </Carte>
            <Carte titre="Feuilles de temps" style={{ marginBottom: "1rem" }}>
              <Tableau vide="Aucune feuille." colonnes={["Mois", "Statut", "Heures"]}
                lignes={a.feuilles.map((f) => [<Link key="m" to={`/personnel/feuilles/${f.id}`} style={s.lien}>{moisFr(f.mois)}</Link>,
                  <Statut key="s" statut={f.statut} libelles={STATUTS_FEUILLE} />, heures(f.heures)])} />
            </Carte>
            {a.equipe.length > 0 && (
              <Carte titre="Équipe">
                {a.equipe.map((m) => <div key={m.id}><Link to={`/personnel/${m.id}`} style={s.lien}>{m.nom}</Link></div>)}
              </Carte>
            )}
          </div>
        )}
      </Etat>
    </div>
  );
}

function ChoixSuperieur({ agent, onChange }) {
  const agents = useDonnees("personnel/agents/");
  return <Choix valeur={agent.superieur} vide="Aucun" libelle="Supérieur" options={(agents.data || []).filter((x) => x.id !== agent.id).map((x) => [x.id, nomComplet(x)])} onChange={onChange} />;
}

function ChoixCompte({ valeur, onChange }) {
  const comptes = useDonnees("users/");
  const nom = (u) => [u.first_name, u.last_name].filter(Boolean).join(" ") || u.username;
  return <Choix valeur={valeur} vide="Aucun" libelle="Compte utilisateur" options={(comptes.data || []).map((u) => [u.id, nom(u)])} onChange={onChange} />;
}

function AjoutContrat({ agent, envoyer }) {
  const vide = { type: "cdd", poste: "", debut: aujourdHui(), fin: "", salaire_brut: "", note: "" };
  const [form, setForm] = useState(vide);
  const champ = (nom) => (e) => setForm({ ...form, [nom]: e.target.value });
  const ajouter = (e) => {
    e.preventDefault();
    envoyer(api.post("personnel/contrats/", { ...form, agent, fin: form.fin || null })).then((ok) => { if (ok) setForm(vide); });
  };
  return (
    <form onSubmit={ajouter} style={{ ...formLigne, marginBottom: "12px" }}>
      <label>Type<br /><Choix valeur={form.type} libelle="Type de contrat" options={Object.entries(CONTRATS)} onChange={(type) => setForm({ ...form, type })} /></label>
      <label>Poste<br /><input required value={form.poste} onChange={champ("poste")} style={s.champ} /></label>
      <label>Début<br /><input type="date" required value={form.debut} onChange={champ("debut")} style={s.champ} /></label>
      <label>Fin<br /><input type="date" value={form.fin} onChange={champ("fin")} style={s.champ} /></label>
      <label>Salaire brut mensuel (FCFA)<br /><input type="number" required min="0" value={form.salaire_brut} onChange={champ("salaire_brut")} style={{ ...s.champ, width: "130px" }} /></label>
      <label>Note<br /><input value={form.note} onChange={champ("note")} style={s.champ} /></label>
      <button type="submit" style={s.btnPrimaire}>Ajouter</button>
    </form>
  );
}

function AjoutPiece({ agent, envoyer }) {
  const [libelle, setLibelle] = useState("");
  const [fichier, setFichier] = useState(null);
  const ajouter = (e) => {
    e.preventDefault();
    const formulaire = e.target;
    const corps = new FormData();
    corps.append("agent", agent);
    corps.append("libelle", libelle);
    corps.append("fichier", fichier);
    envoyer(api.post("personnel/pieces/", corps)).then((ok) => { if (ok) { setLibelle(""); setFichier(null); formulaire.reset(); } });
  };
  return (
    <form onSubmit={ajouter} style={{ ...formLigne, marginBottom: "12px" }}>
      <label>Libellé<br /><input required value={libelle} onChange={(e) => setLibelle(e.target.value)} placeholder="Fiche de poste, CNI, diplôme…" style={s.champ} /></label>
      <label>Fichier<br /><input type="file" required aria-label="Fichier" onChange={(e) => setFichier(e.target.files[0] || null)} style={{ fontSize: "12px" }} /></label>
      <button type="submit" style={s.btnPrimaire}>Ajouter</button>
    </form>
  );
}

function AjoutAjustement({ agent, envoyer }) {
  const vide = { date: aujourdHui(), jours: "", motif: "" };
  const [form, setForm] = useState(vide);
  const ajouter = (e) => {
    e.preventDefault();
    envoyer(api.post("personnel/ajustements/", { ...form, agent })).then((ok) => { if (ok) setForm(vide); });
  };
  return (
    <form onSubmit={ajouter} style={{ ...formLigne, marginBottom: "12px" }}>
      <label>Date<br /><input type="date" required value={form.date} onChange={(e) => setForm({ ...form, date: e.target.value })} style={s.champ} /></label>
      <label>Jours (+ ou −)<br /><input type="number" required step="0.5" value={form.jours} onChange={(e) => setForm({ ...form, jours: e.target.value })} style={{ ...s.champ, width: "90px" }} /></label>
      <label>Motif<br /><input required value={form.motif} onChange={(e) => setForm({ ...form, motif: e.target.value })} style={s.champ} /></label>
      <button type="submit" style={s.btnPrimaire}>Ajuster</button>
    </form>
  );
}
