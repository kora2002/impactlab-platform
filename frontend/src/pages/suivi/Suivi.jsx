import { useEffect, useState } from "react";
import api from "../../services/api";
import Pagination from "../../components/ui/Pagination";
import useListePaginee, { TAILLE_PAGE } from "../../hooks/useListePaginee";

// ─── Constantes ───────────────────────────────────────────────────────────────

const FORM_VIDE = {
  beneficiaire: "",
  programme: "",
  jalon: "",
  statut_insertion: "",
  notes: "",
};

const STATUT_COLORS = {
  emploi_salarie:  { background: "#ECFDF5", color: "#065F46" },
  entrepreneuriat: { background: "#E6F1FB", color: "#1F75BE" },
  formation:       { background: "#FEF9EC", color: "#92400E" },
  sans_solution:   { background: "#FEF2F2", color: "#B91C1C" },
  non_repondu:     { background: "#E4E4E7", color: "#71717A" },
};

// ─── Composant principal ───────────────────────────────────────────────────────

export default function Suivi() {
  const [parite, setParite]               = useState(null);
  const [beneficiaires, setBeneficiaires] = useState([]);
  const [programmes, setProgrammes]       = useState([]);
  const [showModal, setShowModal]         = useState(false);
  const [envoi, setEnvoi]                 = useState(false);
  const [erreur, setErreur]               = useState("");
  const [succes, setSucces]               = useState("");
  const [filtreJalon, setFiltreJalon]     = useState("");
  const [form, setForm]                   = useState(FORM_VIDE);

  // ── Liste paginée par le serveur, indicateur de parité et listes de référence ──
  const ressource = useListePaginee("suivi/", { params: filtreJalon ? { jalon: filtreJalon } : undefined });

  const charger = () => {
    Promise.all([
      api.get("suivi/parite/"),
      api.get("beneficiaires/"),
      api.get("programmes/"),
    ]).then(([p, b, pr]) => {
      setParite(p.data);
      setBeneficiaires(b.data);
      setProgrammes(pr.data);
    }).catch(() => {});
  };

  useEffect(() => { charger(); }, []);

  // ── Filtre jalon ──
  const handleFiltreJalon = (e) => {
    setFiltreJalon(e.target.value);
    ressource.setPage(1);
  };

  // ── Formulaire ──
  const handleSubmit = async (e) => {
    e.preventDefault();
    setEnvoi(true);
    setErreur("");
    try {
      await api.post("suivi/", form);
      setSucces("Suivi enregistré avec succès.");
      setShowModal(false);
      setForm(FORM_VIDE);
      ressource.recharger();
    } catch {
      setErreur("Erreur. Ce suivi existe peut-être déjà pour ce bénéficiaire et ce jalon.");
    } finally {
      setEnvoi(false);
    }
  };

  // ── Suppression ──
  const handleSupprimer = (sv) => {
    if (window.confirm(`Supprimer ce suivi de ${sv.beneficiaire_nom} ?`)) {
      api.delete(`suivi/${sv.id}/`).then(ressource.recharger);
    }
  };

  // ── Rendu ──
  return (
    <div>

      {/* ── EN-TÊTE ── */}
      <div style={s.header}>
        <div>
          <h1 style={s.titre}>Suivi Insertion</h1>
          <p style={s.sousTitre}>Suivi à 3, 6 et 12 mois après le programme</p>
        </div>
        <button onClick={() => { setShowModal(true); setErreur(""); setSucces(""); }} style={s.btnPrimary}>
          + Nouveau suivi
        </button>
      </div>

      {/* ── INDICATEUR DE PARITÉ ── */}
      {parite && (
        <div style={s.pariteGrid}>
          <div style={s.pariteCard}>
            <div style={s.pariteValue}>{parite.total_beneficiaires}</div>
            <div style={s.pariteLabel}>Total bénéficiaires</div>
          </div>
          <div style={s.pariteCard}>
            <div style={s.pariteValue}>{parite.nombre_femmes}</div>
            <div style={s.pariteLabel}>Femmes</div>
          </div>
          <div style={s.pariteCard}>
            <div style={{ ...s.pariteValue, color: parite.atteint ? "#065F46" : "#B91C1C" }}>
              {parite.taux_parite}%
            </div>
            <div style={s.pariteLabel}>Taux de parité</div>
          </div>
          <div style={s.pariteCard}>
            <div style={{ ...s.pariteValue, color: parite.atteint ? "#065F46" : "#B91C1C", fontSize: "16px" }}>
              {parite.atteint ? "✅ Atteint" : "⚠ Non atteint"}
            </div>
            <div style={s.pariteLabel}>Objectif 43%</div>
          </div>
        </div>
      )}

      {/* ── MESSAGE SUCCÈS ── */}
      {succes && <div style={s.alertSuccess}>✅ {succes}</div>}

      {/* ── FILTRE ── */}
      <div style={{ ...s.card, marginBottom: "1rem", display: "flex", gap: "12px", alignItems: "center" }}>
        <label style={s.label}>Filtrer par jalon :</label>
        <select value={filtreJalon} onChange={handleFiltreJalon} style={s.select}>
          <option value="">Tous les jalons</option>
          <option value="3_mois">3 mois</option>
          <option value="6_mois">6 mois</option>
          <option value="12_mois">12 mois</option>
        </select>
      </div>

      {/* ── TABLEAU ── */}
      <div style={s.card}>
        <div style={s.cardTitle}>{ressource.total} suivi(s)</div>

        {ressource.chargement ? (
          <div style={s.center}>Chargement...</div>
        ) : ressource.erreur ? (
          <div style={s.center}>{ressource.erreur}</div>
        ) : ressource.lignes.length === 0 ? (
          <div style={s.center}>Aucun suivi enregistré.</div>
        ) : (
          <table style={s.table}>
            <thead>
              <tr>
                {["Bénéficiaire", "Programme", "Jalon", "Statut insertion", "Date", "Notes", "Actions"].map((col) => (
                  <th key={col} style={s.th}>{col}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {ressource.lignes.map((sv) => (
                <tr key={sv.id} style={s.tr}>
                  <td style={{ ...s.td, fontWeight: "500" }}>{sv.beneficiaire_nom}</td>
                  <td style={s.td}>{sv.programme_nom}</td>
                  <td style={s.td}>
                    <span style={s.badgeJalon}>{sv.jalon_display}</span>
                  </td>
                  <td style={s.td}>
                    <span style={{ ...s.badge, ...(STATUT_COLORS[sv.statut_insertion] || {}) }}>
                      {sv.statut_display}
                    </span>
                  </td>
                  <td style={s.td}>{new Date(sv.date_suivi).toLocaleDateString("fr-FR")}</td>
                  <td style={s.td}>{sv.notes || "—"}</td>
                  <td style={s.td}>
                    <button onClick={() => handleSupprimer(sv)} style={s.btnSupprimer}>
                      Supprimer
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
        <Pagination
          page={ressource.page}
          pages={ressource.pages}
          total={ressource.total}
          taille={TAILLE_PAGE}
          libelle="suivi"
          onChange={ressource.setPage}
          className="mt-3"
        />
      </div>

      {/* ── MODAL NOUVEAU SUIVI ── */}
      {showModal && (
        <div style={s.overlay}>
          <div style={{ ...s.modal, maxWidth: "500px" }}>
            <div style={s.modalHeader}>
              <h2 style={s.modalTitre}>Nouveau suivi d'insertion</h2>
              <button onClick={() => setShowModal(false)} style={s.btnClose}>✕</button>
            </div>

            {erreur && <div style={s.alertError}>{erreur}</div>}

            <form onSubmit={handleSubmit}>
              <div style={s.formGrid}>

                <div>
                  <label style={s.label}>Bénéficiaire *</label>
                  <select value={form.beneficiaire} onChange={(e) => setForm({ ...form, beneficiaire: e.target.value })} required style={s.input}>
                    <option value="">Sélectionner</option>
                    {beneficiaires.map((b) => <option key={b.id} value={b.id}>{b.nom_complet}</option>)}
                  </select>
                </div>

                <div>
                  <label style={s.label}>Programme *</label>
                  <select value={form.programme} onChange={(e) => setForm({ ...form, programme: e.target.value })} required style={s.input}>
                    <option value="">Sélectionner</option>
                    {programmes.map((p) => <option key={p.id} value={p.id}>{p.nom}</option>)}
                  </select>
                </div>

                <div>
                  <label style={s.label}>Jalon *</label>
                  <select value={form.jalon} onChange={(e) => setForm({ ...form, jalon: e.target.value })} required style={s.input}>
                    <option value="">Sélectionner</option>
                    <option value="3_mois">Suivi 3 mois</option>
                    <option value="6_mois">Suivi 6 mois</option>
                    <option value="12_mois">Suivi 12 mois</option>
                  </select>
                </div>

                <div>
                  <label style={s.label}>Statut d'insertion *</label>
                  <select value={form.statut_insertion} onChange={(e) => setForm({ ...form, statut_insertion: e.target.value })} required style={s.input}>
                    <option value="">Sélectionner</option>
                    <option value="emploi_salarie">Emploi salarié</option>
                    <option value="entrepreneuriat">Entrepreneuriat</option>
                    <option value="formation">Formation continue</option>
                    <option value="sans_solution">Sans solution</option>
                    <option value="non_repondu">Non répondu</option>
                  </select>
                </div>

                <div style={{ gridColumn: "1 / -1" }}>
                  <label style={s.label}>Notes</label>
                  <textarea
                    value={form.notes}
                    onChange={(e) => setForm({ ...form, notes: e.target.value })}
                    rows={3}
                    placeholder="Observations, commentaires..."
                    style={{ ...s.input, resize: "vertical" }}
                  />
                </div>
              </div>

              <div style={s.modalFooter}>
                <button type="button" onClick={() => setShowModal(false)} style={s.btnSecondary}>Annuler</button>
                <button type="submit" disabled={envoi} style={{ ...s.btnPrimary, opacity: envoi ? 0.7 : 1 }}>
                  {envoi ? "Enregistrement..." : "Enregistrer"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}

// ─── Styles ───────────────────────────────────────────────────────────────────

const s = {
  header:      { display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "1.5rem" },
  titre:       { fontSize: "22px", fontWeight: "700", color: "#18181B" },
  sousTitre:   { fontSize: "13px", color: "#71717A", marginTop: "4px" },
  card:        { background: "#fff", borderRadius: "12px", padding: "1.25rem", border: "1px solid #E4E4E7" },
  cardTitle:   { fontWeight: "600", fontSize: "14px", marginBottom: "1rem" },
  center:      { padding: "2rem", textAlign: "center", color: "#71717A" },
  pariteGrid:  { display: "grid", gridTemplateColumns: "repeat(4, 1fr)", gap: "1rem", marginBottom: "1rem" },
  pariteCard:  { background: "#fff", borderRadius: "12px", padding: "1.25rem", border: "1px solid #E4E4E7", textAlign: "center" },
  pariteValue: { fontSize: "24px", fontWeight: "700", color: "#1F75BE", marginBottom: "4px" },
  pariteLabel: { fontSize: "12px", color: "#71717A" },
  table:       { width: "100%", borderCollapse: "collapse" },
  th:          { textAlign: "left", padding: "10px 12px", fontSize: "12px", fontWeight: "600", color: "#71717A", borderBottom: "2px solid #E4E4E7", textTransform: "uppercase" },
  tr:          { borderBottom: "1px solid #F4F4F5" },
  td:          { padding: "12px", fontSize: "13px", color: "#3F3F46", verticalAlign: "middle" },
  badge:       { padding: "3px 10px", borderRadius: "20px", fontSize: "12px", fontWeight: "600" },
  badgeJalon:  { padding: "3px 10px", borderRadius: "20px", fontSize: "12px", fontWeight: "600", background: "#EEF5F7", color: "#1F75BE" },
  select:      { padding: "10px 14px", borderRadius: "8px", border: "1.5px solid #E4E4E7", fontSize: "14px", background: "#fafafa" },
  btnPrimary:   { padding: "10px 18px", background: "#1F75BE", color: "#fff", borderRadius: "8px", fontWeight: "600", fontSize: "14px", border: "none", cursor: "pointer" },
  btnSecondary: { padding: "10px 18px", background: "#E4E4E7", color: "#3F3F46", borderRadius: "8px", fontWeight: "600", fontSize: "14px", border: "none", cursor: "pointer" },
  btnSupprimer: { padding: "6px 12px", background: "#FEF2F2", color: "#B91C1C", borderRadius: "8px", fontSize: "12px", border: "none", cursor: "pointer" },
  btnClose:     { background: "none", border: "none", fontSize: "20px", cursor: "pointer", color: "#71717A" },
  alertSuccess: { background: "#ECFDF5", color: "#065F46", padding: "10px 14px", borderRadius: "8px", marginBottom: "1rem", fontSize: "13px" },
  alertError:   { background: "#FEF2F2", color: "#B91C1C", padding: "10px 14px", borderRadius: "8px", marginBottom: "1rem", fontSize: "13px" },
  overlay:      { position: "fixed", inset: 0, background: "rgba(0,0,0,0.5)", display: "flex", alignItems: "center", justifyContent: "center", zIndex: 1000 },
  modal:        { background: "#fff", borderRadius: "16px", padding: "2rem", width: "100%", maxWidth: "600px", maxHeight: "90vh", overflowY: "auto" },
  modalHeader:  { display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "1.5rem" },
  modalTitre:   { fontSize: "18px", fontWeight: "700" },
  modalFooter:  { display: "flex", gap: "12px", justifyContent: "flex-end", marginTop: "1.5rem" },
  formGrid:     { display: "grid", gridTemplateColumns: "1fr 1fr", gap: "1rem" },
  label:        { display: "block", fontSize: "13px", fontWeight: "500", color: "#3F3F46", marginBottom: "6px" },
  input:        { width: "100%", padding: "10px 14px", borderRadius: "8px", border: "1.5px solid #E4E4E7", fontSize: "14px", background: "#fafafa" },
};