import { useState } from "react";
import { Link } from "react-router-dom";
import { Building2, Download, FileSpreadsheet, FileText, Sprout, Upload } from "lucide-react";
import api from "../../services/api";
import Fenetre from "../../components/ui/Fenetre";
import MenuDeroulant from "../../components/ui/MenuDeroulant";
import { Etat, Pastille } from "../conductor/ui";
import { TEINTES, s, telecharger, texte, useDonnees } from "../conductor/outils";
import { btnLigne } from "../planification/outils";

const PAR_PAGE = 15;
// L'API renvoie le code du statut ; libellés repris du modèle Beneficiaire.StatutPro
const STATUTS_PRO = {
  etudiant: "Étudiant", demandeur_emploi: "Demandeur d'emploi", entrepreneur: "Entrepreneur",
  salarie: "Salarié", sans_emploi: "Sans emploi",
};
const pluriel = (n, mot) => `${n} ${mot}${n > 1 ? "s" : ""}`;

/** Enregistre une liste de bénéficiaires dans un fichier que le tableur ouvre directement. */
function exporterCsv(liste, nom) {
  const lignes = [
    ["Nom complet", "Genre", "Téléphone", "Localité", "Statut pro", "Programmes"],
    ...liste.map((b) => [b.nom_complet, b.genre_display, b.telephone, b.localite, STATUTS_PRO[b.statut_pro] || b.statut_pro, b.nombre_programmes]),
  ];
  const csv = lignes.map((ligne) => ligne.map((v) => `"${String(v ?? "").replaceAll('"', '""')}"`).join(";")).join("\n");
  // Marque BOM en tête de fichier : sans elle, Excel affiche mal les accents
  const lien = document.createElement("a");
  lien.href = URL.createObjectURL(new Blob([String.fromCharCode(0xFEFF), csv], { type: "text/csv;charset=utf-8;" }));
  lien.download = `beneficiaires_${nom}.csv`;
  lien.click();
  URL.revokeObjectURL(lien.href);
}

export default function Beneficiaires() {
  const [recherche, setRecherche]       = useState(""); // saisie en cours
  const [filtres, setFiltres]           = useState({}); // filtres appliqués : la liste se recharge quand ils changent
  const [page, setPage]                 = useState(1);
  const [importOuvert, setImportOuvert] = useState(false);
  const [fichierExcel, setFichierExcel] = useState(null);
  const [resultImport, setResultImport] = useState(null);
  const [envoiImport, setEnvoiImport]   = useState(false);

  const ressource = useDonnees("beneficiaires/", filtres);
  const beneficiaires = ressource.data || [];
  const filtresActifs = Boolean(filtres.recherche || filtres.genre);

  const filtrer = (nouveaux) => { setFiltres(nouveaux); setPage(1); };
  const reinitialiser = () => { setRecherche(""); filtrer({}); };

  const supprimer = (b) => {
    if (!window.confirm(`Supprimer ${b.nom_complet} ? Cette action est irréversible.`)) return;
    api.delete(`beneficiaires/${b.id}/`)
      .then(ressource.recharger)
      .catch(() => alert("La suppression n'a pas abouti. Réessayez."));
  };

  // ── Imports ──
  const importerExcel = async (e) => {
    e.preventDefault();
    if (!fichierExcel) return;
    setEnvoiImport(true);
    setResultImport(null);
    try {
      const formData = new FormData();
      formData.append("fichier", fichierExcel);
      const res = await api.post("beneficiaires/import-excel/", formData, {
        headers: { "Content-Type": "multipart/form-data" },
      });
      setResultImport(res.data);
      ressource.recharger();
    } catch {
      setResultImport({ erreurs: ["L'import n'a pas abouti. Vérifiez le fichier, puis réessayez."], crees: 0 });
    } finally {
      setEnvoiImport(false);
    }
  };

  const importerAssoPro = () => {
    api.post("beneficiaires/import-asso-pro/")
      .then((res) => { alert(res.data.message || res.data.erreur); ressource.recharger(); })
      .catch(() => alert("L'import depuis ASSO-PRO n'a pas abouti."));
  };

  const importerIGBS = () => {
    if (!window.confirm("Importer les porteurs de projets IGBS comme bénéficiaires ?")) return;
    api.post("beneficiaires/import-igbs/")
      .then((res) => { alert(res.data.message); ressource.recharger(); })
      .catch(() => alert("L'import depuis IGBS n'a pas abouti."));
  };

  // ── Exports ──
  const exporterProgramme = (nom, garder) => {
    const liste = beneficiaires.filter(garder);
    if (liste.length) exporterCsv(liste, nom);
    else alert("Aucun bénéficiaire pour ce programme.");
  };

  // ── Pagination ──
  const totalPages = Math.ceil(beneficiaires.length / PAR_PAGE) || 1;
  const pageCourante = Math.min(page, totalPages); // après une suppression, la dernière page peut avoir disparu
  const debut = (pageCourante - 1) * PAR_PAGE;

  return (
    <div>
      <div style={s.entete}>
        <div>
          <h1 style={s.titre}>Bénéficiaires</h1>
          <p style={s.sousTitre}>Les personnes accompagnées par nos programmes</p>
        </div>
        <div className="no-print" style={{ display: "flex", gap: "8px", flexWrap: "wrap" }}>
          <MenuDeroulant style={s.btnSecondaire} libelle={<><Download size={16} aria-hidden="true" /> Exporter</>}>
            <button onClick={() => exporterCsv(beneficiaires, "impactlab")}>
              <FileSpreadsheet size={17} aria-hidden="true" /> La liste, pour le tableur
            </button>
            <button onClick={() => window.print()}>
              <FileText size={17} aria-hidden="true" /> La page affichée, en PDF
            </button>
            <div className="deroulant-titre">Par programme</div>
            <button onClick={() => exporterProgramme("igbs", (b) => b.statut_pro === "entrepreneur")}>
              <Sprout size={17} aria-hidden="true" /> Porteurs IGBS
            </button>
            <button onClick={() => exporterProgramme("asso_pro", (b) => b.nombre_programmes > 0)}>
              <Building2 size={17} aria-hidden="true" /> Bénéficiaires ASSO-PRO
            </button>
          </MenuDeroulant>
          <MenuDeroulant style={s.btnPrimaire} libelle={<><Upload size={16} aria-hidden="true" /> Importer</>}>
            <button onClick={() => { setResultImport(null); setImportOuvert(true); }}>
              <FileSpreadsheet size={17} aria-hidden="true" /> Depuis un fichier Excel
            </button>
            <button onClick={importerAssoPro}>
              <Building2 size={17} aria-hidden="true" /> Depuis ASSO-PRO
            </button>
            <button onClick={importerIGBS}>
              <Sprout size={17} aria-hidden="true" /> Depuis IGBS
            </button>
          </MenuDeroulant>
        </div>
      </div>

      {/* ── Recherche ── */}
      <form
        className="no-print"
        onSubmit={(e) => { e.preventDefault(); filtrer({ ...filtres, recherche: recherche || undefined }); }}
        style={{ ...s.carte, display: "flex", gap: "8px", alignItems: "center", flexWrap: "wrap", marginBottom: "1rem" }}
      >
        <input
          type="search"
          aria-label="Rechercher un bénéficiaire"
          placeholder="Nom, téléphone ou localité"
          value={recherche}
          onChange={(e) => setRecherche(e.target.value)}
          style={{ ...s.champ, flex: 1, minWidth: "200px" }}
        />
        <select
          aria-label="Genre"
          value={filtres.genre || ""}
          onChange={(e) => filtrer({ ...filtres, genre: e.target.value || undefined })}
          style={s.champ}
        >
          <option value="">Tous les genres</option>
          <option value="homme">Homme</option>
          <option value="femme">Femme</option>
        </select>
        <button type="submit" style={s.btnSecondaire}>Rechercher</button>
        {filtresActifs && <button type="button" onClick={reinitialiser} style={s.btnSecondaire}>Effacer les filtres</button>}
      </form>

      {/* ── Liste ── */}
      <div style={s.carte}>
        <Etat ressource={ressource}>
          {() => (beneficiaires.length === 0 ? (
            <div style={s.centre}>
              {filtresActifs
                ? "Aucun bénéficiaire ne correspond à cette recherche."
                : "Aucun bénéficiaire pour l'instant. Importez un fichier Excel ou vos données ASSO-PRO pour commencer."}
            </div>
          ) : (
            <>
              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "baseline", gap: "1rem" }}>
                <div style={s.titreCarte}>{pluriel(beneficiaires.length, "bénéficiaire")}</div>
                <div style={s.note}>Page {pageCourante} sur {totalPages}</div>
              </div>

              <div style={{ overflowX: "auto" }}>
                <table style={s.table}>
                  <thead>
                    <tr>
                      {["Nom complet", "Genre", "Téléphone", "Localité", "Statut pro", "Programmes"].map((col) => (
                        <th key={col} style={s.th}>{col}</th>
                      ))}
                      <th style={s.th} className="no-print" aria-label="Actions" />
                    </tr>
                  </thead>
                  <tbody>
                    {beneficiaires.slice(debut, debut + PAR_PAGE).map((b) => (
                      <tr key={b.id}>
                        <td style={s.td}>
                          <Link to={`/beneficiaires/${b.id}`} style={{ display: "flex", alignItems: "center", gap: "10px" }}>
                            <span style={styles.avatar} aria-hidden="true">{b.nom_complet?.charAt(0).toUpperCase()}</span>
                            <span style={s.lien}>{b.nom_complet}</span>
                          </Link>
                        </td>
                        <td style={s.td}>{texte(b.genre_display)}</td>
                        <td style={s.td}>{texte(b.telephone)}</td>
                        <td style={s.td}>{texte(b.localite)}</td>
                        <td style={s.td}>{texte(STATUTS_PRO[b.statut_pro] || b.statut_pro)}</td>
                        <td style={s.td}><Pastille>{pluriel(b.nombre_programmes, "programme")}</Pastille></td>
                        <td style={{ ...s.td, textAlign: "right" }} className="no-print">
                          <button onClick={() => supprimer(b)} style={{ ...btnLigne, marginLeft: 0, padding: "4px 9px", fontSize: "12px", color: TEINTES.rouge.color }}>
                            Supprimer
                          </button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>

              {totalPages > 1 && (
                <div className="no-print" style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: "8px", flexWrap: "wrap", marginTop: "1rem" }}>
                  <div style={s.note}>
                    {debut + 1} à {Math.min(debut + PAR_PAGE, beneficiaires.length)} sur {beneficiaires.length}
                  </div>
                  <div style={{ display: "flex", gap: "6px", alignItems: "center" }}>
                    <button onClick={() => setPage(pageCourante - 1)} disabled={pageCourante === 1} style={styles.btnPage(false)}>Précédent</button>
                    {Array.from({ length: totalPages }, (_, i) => i + 1)
                      .filter((p) => p === 1 || p === totalPages || Math.abs(p - pageCourante) <= 1)
                      .map((p, i, visibles) => (
                        <span key={p} style={{ display: "flex", gap: "6px", alignItems: "center" }}>
                          {i > 0 && visibles[i - 1] !== p - 1 && <span style={s.note}>…</span>}
                          <button onClick={() => setPage(p)} aria-current={p === pageCourante ? "page" : undefined} style={styles.btnPage(p === pageCourante)}>{p}</button>
                        </span>
                      ))}
                    <button onClick={() => setPage(pageCourante + 1)} disabled={pageCourante === totalPages} style={styles.btnPage(false)}>Suivant</button>
                  </div>
                </div>
              )}
            </>
          ))}
        </Etat>
      </div>

      {/* ── Import d'un fichier Excel ── */}
      {importOuvert && (
        <Fenetre titre="Importer un fichier Excel" onFermer={() => setImportOuvert(false)}>
          <p style={{ ...s.sousTitre, marginTop: 0, marginBottom: "12px" }}>Partez du modèle pour que les colonnes soient reconnues.</p>
          <button
            type="button"
            onClick={() => telecharger("beneficiaires/modele-excel/", "modele_beneficiaires.xlsx").catch(() => alert("Le modèle n'a pas pu être téléchargé."))}
            style={{ ...s.btnSecondaire, display: "inline-flex", alignItems: "center", gap: "8px", marginBottom: "1.25rem" }}
          >
            <Download size={16} aria-hidden="true" /> Télécharger le modèle
          </button>

          <form onSubmit={importerExcel}>
            <label htmlFor="fichier-excel" style={styles.label}>Votre fichier</label>
            <input
              id="fichier-excel"
              type="file"
              accept=".xlsx,.xls"
              required
              onChange={(e) => setFichierExcel(e.target.files[0])}
              style={{ ...s.champ, width: "100%" }}
            />

            {resultImport && (
              <div style={{ marginTop: "1rem" }} role="status">
                <div style={resultImport.crees ? s.succes : s.avertissement}>
                  {resultImport.crees
                    ? `${pluriel(resultImport.crees, "bénéficiaire")} importé${resultImport.crees > 1 ? "s" : ""}.`
                    : "Aucun bénéficiaire importé."}
                </div>
                {resultImport.erreurs?.length > 0 && (
                  <div style={{ ...s.erreur, marginBottom: 0 }}>
                    <strong>À corriger dans le fichier :</strong>
                    <ul style={{ marginTop: "6px", paddingLeft: "18px" }}>
                      {resultImport.erreurs.map((erreur, i) => <li key={i}>{erreur}</li>)}
                    </ul>
                  </div>
                )}
              </div>
            )}

            <div style={{ display: "flex", gap: "8px", justifyContent: "flex-end", marginTop: "1.5rem" }}>
              <button type="button" onClick={() => setImportOuvert(false)} style={s.btnSecondaire}>Fermer</button>
              <button type="submit" disabled={envoiImport} style={s.btnPrimaire}>
                {envoiImport ? "Import en cours…" : "Importer"}
              </button>
            </div>
          </form>
        </Fenetre>
      )}
    </div>
  );
}

const styles = {
  avatar: {
    width: "30px", height: "30px", borderRadius: "50%", background: "var(--bleu-pale)", color: "var(--bleu-fonce)",
    display: "flex", alignItems: "center", justifyContent: "center", fontWeight: "700", fontSize: "12.5px", flexShrink: 0,
  },
  label: { display: "block", fontSize: "13.5px", fontWeight: "600", color: "var(--texte)", marginBottom: "6px" },
  btnPage: (actif) => ({
    ...s.btnSecondaire, padding: "7px 12px",
    ...(actif && { background: "var(--bleu)", color: "#fff", border: "1px solid var(--bleu)" }),
  }),
};
