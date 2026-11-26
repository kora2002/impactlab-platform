import { useEffect, useState } from "react";
import { Building2, Download, Factory, FileSpreadsheet, FileText, RefreshCw, Upload } from "lucide-react";
import api from "../../services/api";
import Fenetre from "../../components/ui/Fenetre";
import MenuDeroulant from "../../components/ui/MenuDeroulant";
import { Etat, Pastille } from "../conductor/ui";
import { TEINTES, exporterCsv, pluriel, s, texte, useDonnees } from "../conductor/outils";

const MEMBRE_VIDE = { beneficiaire: "", role: "membre" };

/** Le niveau arrive en une phrase, « Score : 41.1/100 — Niveau 3 (Faible) » : le niveau en pastille colorée, le score en note. */
function Professionnalisation({ libelle }) {
  if (!libelle) return "—";
  const [score, niveau] = libelle.split(" — ");
  return (
    <>
      <Pastille niveau={libelle.includes("Élevé") ? "vert" : libelle.includes("Moyen") ? "orange" : "rouge"}>{niveau || score}</Pastille>
      {niveau && <div style={{ ...s.note, marginTop: "4px" }}>{score}</div>}
    </>
  );
}

export default function Structures() {
  const [filtreType, setFiltreType]       = useState("");
  const [message, setMessage]             = useState(null); // { niveau: "succes" | "erreur" | "avertissement", texte }
  const [synchro, setSynchro]             = useState(true); // la page se synchronise dès son ouverture
  const [structure, setStructure]         = useState(null); // la structure à laquelle on ajoute un membre
  const [beneficiaires, setBeneficiaires] = useState([]);
  const [formMembre, setFormMembre]       = useState(MEMBRE_VIDE);
  const [envoiMembre, setEnvoiMembre]     = useState(false);

  const ressource = useDonnees("structures/", filtreType ? { type: filtreType } : undefined);
  const structures = ressource.data || [];
  const { recharger } = ressource;

  // À l'ouverture, la page rapatrie les nouveautés d'ASSO-PRO et de SAGEO
  useEffect(() => {
    Promise.all([api.post("beneficiaires/import-asso-pro/"), api.post("beneficiaires/import-sageo/")])
      .then(([assoPro, sageo]) => {
        const nouvelles = (assoPro.data.importees || 0) + (sageo.data.importees || 0);
        if (nouvelles > 0) {
          setMessage({ niveau: "succes", texte: `${nouvelles} ${nouvelles > 1 ? "nouvelles structures importées" : "nouvelle structure importée"} automatiquement.` });
          recharger();
        }
      })
      .catch(() => setMessage({ niveau: "avertissement", texte: "La synchronisation avec ASSO-PRO et SAGEO n'a pas abouti : la liste peut ne pas être à jour." }))
      .finally(() => setSynchro(false));
  }, [recharger]);

  const importer = (quoi, url) => {
    if (!window.confirm(`Importer ${quoi} ?`)) return;
    api.post(url)
      .then((res) => { setMessage({ niveau: "succes", texte: res.data.message }); recharger(); })
      .catch(() => setMessage({ niveau: "erreur", texte: "L'import n'a pas abouti. Réessayez dans un instant." }));
  };

  const exporter = (liste, nom) => {
    if (!liste.length) { alert("Aucune structure à exporter."); return; }
    exporterCsv(`structures_${nom}.csv`, [
      ["Nom", "Type", "Secteur", "Source", "Niveau de professionnalisation", "Membres"],
      ...liste.map((st) => [st.nom, st.type_display, st.secteur, st.source_display, st.niveau_professionnalisation, st.nombre_membres]),
    ]);
  };

  const supprimer = (st) => {
    if (!window.confirm(`Supprimer ${st.nom} ? Cette action est irréversible.`)) return;
    api.delete(`structures/${st.id}/`)
      .then(recharger)
      .catch(() => setMessage({ niveau: "erreur", texte: "La suppression n'a pas abouti. Réessayez." }));
  };

  // ── Ajout d'un membre ──
  const ouvrirMembre = (st) => {
    setStructure(st);
    setFormMembre(MEMBRE_VIDE);
    setMessage(null);
    api.get("beneficiaires/")
      .then((res) => setBeneficiaires(res.data))
      .catch(() => setMessage({ niveau: "erreur", texte: "La liste des bénéficiaires n'a pas pu être chargée." }));
  };

  const ajouterMembre = async (e) => {
    e.preventDefault();
    setEnvoiMembre(true);
    try {
      await api.post(`structures/${structure.id}/membres/`, formMembre);
      setMessage({ niveau: "succes", texte: `Membre ajouté à ${structure.nom}.` });
      setStructure(null);
      recharger();
    } catch {
      setMessage({ niveau: "erreur", texte: "L'ajout du membre n'a pas abouti." });
    } finally {
      setEnvoiMembre(false);
    }
  };

  return (
    <div>
      <div style={s.entete}>
        <div>
          <h1 style={s.titre}>Structures</h1>
          <p style={s.sousTitre}>Associations, entreprises incubées et établissements scolaires</p>
          {synchro && (
            <p style={{ ...s.note, display: "flex", alignItems: "center", gap: "6px", marginTop: "4px" }} role="status">
              <RefreshCw size={13} aria-hidden="true" /> Synchronisation avec ASSO-PRO et SAGEO en cours…
            </p>
          )}
        </div>
        <div className="no-print" style={{ display: "flex", gap: "8px", flexWrap: "wrap" }}>
          <MenuDeroulant style={s.btnSecondaire} libelle={<><Download size={16} aria-hidden="true" /> Exporter</>}>
            <button onClick={() => exporter(structures, "impactlab")}>
              <FileSpreadsheet size={17} aria-hidden="true" /> La liste, pour le tableur
            </button>
            <button onClick={() => window.print()}>
              <FileText size={17} aria-hidden="true" /> La page affichée, en PDF
            </button>
            <div className="deroulant-titre">Par source</div>
            <button onClick={() => exporter(structures.filter((st) => st.source === "asso_pro"), "asso_pro")}>
              <Building2 size={17} aria-hidden="true" /> ASSO-PRO uniquement
            </button>
            <button onClick={() => exporter(structures.filter((st) => st.source === "sageo"), "sageo")}>
              <Factory size={17} aria-hidden="true" /> SAGEO uniquement
            </button>
          </MenuDeroulant>
          <MenuDeroulant style={s.btnPrimaire} libelle={<><Upload size={16} aria-hidden="true" /> Importer</>}>
            <button onClick={() => importer("les organisations depuis ASSO-PRO", "beneficiaires/import-asso-pro/")}>
              <Building2 size={17} aria-hidden="true" /> Depuis ASSO-PRO
            </button>
            <button onClick={() => importer("les entreprises depuis SAGEO", "beneficiaires/import-sageo/")}>
              <Factory size={17} aria-hidden="true" /> Depuis SAGEO
            </button>
          </MenuDeroulant>
        </div>
      </div>

      {message && <div style={s[message.niveau]} role={message.niveau === "erreur" ? "alert" : "status"}>{message.texte}</div>}

      {/* ── Filtre ── */}
      <div className="no-print" style={{ ...s.carte, display: "flex", gap: "10px", alignItems: "center", flexWrap: "wrap", marginBottom: "1rem" }}>
        <label htmlFor="filtre-type" style={{ ...s.label, marginBottom: 0 }}>Type de structure</label>
        <select id="filtre-type" value={filtreType} onChange={(e) => setFiltreType(e.target.value)} style={s.champ}>
          <option value="">Tous les types</option>
          <option value="association">Association</option>
          <option value="entreprise">Entreprise incubée</option>
          <option value="etablissement">Établissement scolaire</option>
        </select>
      </div>

      {/* ── Liste ── */}
      <div style={s.carte}>
        <Etat ressource={ressource}>
          {() => (structures.length === 0 ? (
            <div style={s.centre}>
              {filtreType
                ? "Aucune structure de ce type."
                : "Aucune structure pour l'instant. Importez-les depuis ASSO-PRO ou SAGEO pour commencer."}
            </div>
          ) : (
            <>
              <div style={s.titreCarte}>{pluriel(structures.length, "structure")}</div>
              <div style={{ overflowX: "auto" }}>
                <table style={s.table}>
                  <thead>
                    <tr>
                      {["Nom", "Type", "Source", "Secteur", "Professionnalisation", "Membres"].map((col) => (
                        <th key={col} style={s.th}>{col}</th>
                      ))}
                      <th style={s.th} className="no-print" aria-label="Actions" />
                    </tr>
                  </thead>
                  <tbody>
                    {structures.map((st) => (
                      <tr key={st.id}>
                        <td style={{ ...s.td, fontWeight: "600" }}>{st.nom}</td>
                        <td style={s.td}>{texte(st.type_display)}</td>
                        <td style={s.td}><Pastille>{st.source_display}</Pastille></td>
                        <td style={s.td}>{texte(st.secteur)}</td>
                        <td style={s.td}><Professionnalisation libelle={st.niveau_professionnalisation} /></td>
                        <td style={{ ...s.td, whiteSpace: "nowrap" }}>{pluriel(st.nombre_membres, "membre")}</td>
                        <td style={{ ...s.td, textAlign: "right", whiteSpace: "nowrap" }} className="no-print">
                          <button onClick={() => ouvrirMembre(st)} style={s.btnAction} aria-label={`Ajouter un membre à ${st.nom}`}>+ Membre</button>
                          <button onClick={() => supprimer(st)} style={{ ...s.btnAction, marginLeft: "6px", color: TEINTES.rouge.color }}>Supprimer</button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </>
          ))}
        </Etat>
      </div>

      {/* ── Ajout d'un membre ── */}
      {structure && (
        <Fenetre titre={`Ajouter un membre à ${structure.nom}`} onFermer={() => setStructure(null)} largeur="480px">
          {message?.niveau === "erreur" && <div style={s.erreur} role="alert">{message.texte}</div>}

          <form onSubmit={ajouterMembre}>
            <label htmlFor="membre-beneficiaire" style={s.label}>Bénéficiaire</label>
            <select
              id="membre-beneficiaire"
              required
              value={formMembre.beneficiaire}
              onChange={(e) => setFormMembre({ ...formMembre, beneficiaire: e.target.value })}
              style={{ ...s.champ, width: "100%", marginBottom: "1rem" }}
            >
              <option value="">Choisir une personne</option>
              {beneficiaires.map((b) => (
                <option key={b.id} value={b.id}>{b.nom_complet}</option>
              ))}
            </select>

            <label htmlFor="membre-role" style={s.label}>Rôle dans la structure</label>
            <select
              id="membre-role"
              required
              value={formMembre.role}
              onChange={(e) => setFormMembre({ ...formMembre, role: e.target.value })}
              style={{ ...s.champ, width: "100%" }}
            >
              <option value="membre">Membre</option>
              <option value="porteur">Porteur de projet</option>
              <option value="cofondateur">Co-fondateur</option>
              <option value="representant">Représentant</option>
            </select>

            <div style={{ display: "flex", gap: "8px", justifyContent: "flex-end", marginTop: "1.5rem" }}>
              <button type="button" onClick={() => setStructure(null)} style={s.btnSecondaire}>Annuler</button>
              <button type="submit" disabled={envoiMembre} style={s.btnPrimaire}>
                {envoiMembre ? "Ajout en cours…" : "Ajouter"}
              </button>
            </div>
          </form>
        </Fenetre>
      )}
    </div>
  );
}
