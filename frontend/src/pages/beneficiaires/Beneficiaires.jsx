import { useState } from "react";
import { Link } from "react-router-dom";
import { Building2, Download, FileSpreadsheet, FileText, Sprout, Upload } from "lucide-react";
import api from "../../services/api";
import Fenetre from "../../components/ui/Fenetre";
import MenuDeroulant from "../../components/ui/MenuDeroulant";
import Pagination from "../../components/ui/Pagination";
import useListePaginee, { TAILLE_PAGE } from "../../hooks/useListePaginee";
import { Etat, Pastille } from "../conductor/ui";
import { TEINTES, exporterCsv, pluriel, s, telecharger, texte } from "../conductor/outils";
// L'API renvoie le code du statut ; libellés repris du modèle Beneficiaire.StatutPro
const STATUTS_PRO = {
  etudiant: "Étudiant", demandeur_emploi: "Demandeur d'emploi", entrepreneur: "Entrepreneur",
  salarie: "Salarié", sans_emploi: "Sans emploi",
};

const exporter = (liste, nom) => exporterCsv(`beneficiaires_${nom}.csv`, [
  ["Nom complet", "Genre", "Téléphone", "Localité", "Statut pro", "Programmes"],
  ...liste.map((b) => [b.nom_complet, b.genre_display, b.telephone, b.localite, STATUTS_PRO[b.statut_pro] || b.statut_pro, b.nombre_programmes]),
]);

export default function Beneficiaires() {
  const [recherche, setRecherche]       = useState(""); // saisie en cours
  const [filtres, setFiltres]           = useState({}); // filtres appliqués : la liste se recharge quand ils changent
  const [importOuvert, setImportOuvert] = useState(false);
  const [fichierExcel, setFichierExcel] = useState(null);
  const [resultImport, setResultImport] = useState(null);
  const [envoiImport, setEnvoiImport]   = useState(false);

  const ressource = useListePaginee("beneficiaires/", { params: filtres });
  const beneficiaires = ressource.lignes;
  const filtresActifs = Boolean(filtres.recherche || filtres.genre);

  const filtrer = (nouveaux) => { setFiltres(nouveaux); ressource.setPage(1); };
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

  // ── Exports : la liste complète des bénéficiaires filtrés, pas seulement la page affichée ──
  const chargerTout = () => api.get("beneficiaires/", { params: filtres }).then((res) => res.data);

  const exporterTout = (nom) => chargerTout()
    .then((liste) => (liste.length ? exporter(liste, nom) : alert("Aucun bénéficiaire à exporter.")))
    .catch(() => alert("L'export n'a pas abouti. Réessayez."));

  const exporterProgramme = (nom, garder) => chargerTout()
    .then((liste) => {
      const selection = liste.filter(garder);
      if (selection.length) exporter(selection, nom);
      else alert("Aucun bénéficiaire pour ce programme.");
    })
    .catch(() => alert("L'export n'a pas abouti. Réessayez."));

  return (
    <div>
      <div style={s.entete}>
        <div>
          <h1 style={s.titre}>Bénéficiaires</h1>
          <p style={s.sousTitre}>Les personnes accompagnées par nos programmes</p>
        </div>
        <div className="no-print" style={{ display: "flex", gap: "8px", flexWrap: "wrap" }}>
          <MenuDeroulant style={s.btnSecondaire} libelle={<><Download size={16} aria-hidden="true" /> Exporter</>}>
            <button onClick={() => exporterTout("impactlab")}>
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
        <Etat ressource={{ chargement: ressource.chargement, erreur: ressource.erreur, data: beneficiaires, recharger: ressource.recharger }}>
          {() => (beneficiaires.length === 0 ? (
            <div style={s.centre}>
              {filtresActifs
                ? "Aucun bénéficiaire ne correspond à cette recherche."
                : "Aucun bénéficiaire pour l'instant. Importez un fichier Excel ou vos données ASSO-PRO pour commencer."}
            </div>
          ) : (
            <>
              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "baseline", gap: "1rem" }}>
                <div style={s.titreCarte}>{pluriel(ressource.total, "bénéficiaire")}</div>
                <div style={s.note}>Page {ressource.page} sur {ressource.pages}</div>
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
                    {beneficiaires.map((b) => (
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
                          <button onClick={() => supprimer(b)} style={{ ...s.btnAction, color: TEINTES.rouge.color }}>
                            Supprimer
                          </button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>

              <Pagination
                page={ressource.page}
                pages={ressource.pages}
                total={ressource.total}
                taille={TAILLE_PAGE}
                libelle="bénéficiaire"
                onChange={ressource.setPage}
              />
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
            <label htmlFor="fichier-excel" style={s.label}>Votre fichier</label>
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
};
