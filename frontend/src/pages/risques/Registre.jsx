import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import api from "../../services/api";
import { Carte, Etat } from "../conductor/ui";
import { dateFr, s, texte, useDonnees } from "../conductor/outils";
import { messageErreur } from "../planification/outils";
import { formLigne } from "../projets/outils";
import { Choix } from "../projets/ui";
import { NIVEAUX_REGISTRE, OBJET_DU_NIVEAU, ROUGE_RETARD, STATUTS_RISQUE, TENDANCES, objetDuRisque, options } from "./outils";
import { Cote } from "./ui";

const COLONNES = ["Réf.", "Risque", "Objet", "Catégorie", "Propriétaire", "Résiduel", "Tendance", "Prochaine revue"];
const sansVides = (objet) => Object.fromEntries(Object.entries(objet).filter(([, valeur]) => valeur));

// Registre des risques (M28-02) : liste filtrable avec la cotation courante de chacun, et création d'un risque.
export default function Registre({ peutEcrire }) {
  const [filtres, setFiltres] = useState({ categorie: "", niveau: "", statut: "actif" });
  const ressource = useDonnees("risques/risques/", sansVides(filtres));
  const categories = useDonnees("risques/categories/");
  const changer = (champ) => (valeur) => setFiltres({ ...filtres, [champ]: valeur });

  return (
    <div>
      {peutEcrire && <NouveauRisque categories={categories.data || []} />}
      <Carte>
        <div style={{ ...formLigne, marginBottom: "12px" }}>
          <label>Catégorie<br />
            <Choix valeur={filtres.categorie} vide="Toutes" libelle="Filtrer par catégorie" onChange={changer("categorie")}
              options={(categories.data || []).map((c) => [c.id, c.libelle])} />
          </label>
          <label>Niveau<br />
            <Choix valeur={filtres.niveau} vide="Tous" libelle="Filtrer par niveau" onChange={changer("niveau")} options={options(NIVEAUX_REGISTRE)} />
          </label>
          <label>Statut<br />
            <Choix valeur={filtres.statut} vide="Tous" libelle="Filtrer par statut" onChange={changer("statut")} options={options(STATUTS_RISQUE)} />
          </label>
        </div>
        <Etat ressource={ressource}>
          {(risques) => risques.length === 0 ? <div style={s.centre}>Aucun risque ne correspond à ces filtres.</div> : (
            <div style={{ overflowX: "auto" }}>
              <table style={s.table}>
                <thead><tr>{COLONNES.map((c) => <th key={c} style={s.th}>{c}</th>)}</tr></thead>
                <tbody>
                  {risques.map((r) => (
                    <tr key={r.id}>
                      <td style={s.td}><Link to={`/risques/${r.id}`} style={s.lien}>{r.reference}</Link></td>
                      <td style={{ ...s.td, minWidth: "220px" }}>
                        {r.intitule}
                        {r.etat.hors_appetence && <div style={{ fontSize: "12px", color: ROUGE_RETARD, fontWeight: 600 }}>Hors appétence (seuil {r.etat.seuil})</div>}
                      </td>
                      <td style={s.td}>{objetDuRisque(r)}</td>
                      <td style={s.td}>{r.categorie_libelle}</td>
                      <td style={s.td}>{texte(r.proprietaire_nom)}</td>
                      <td style={s.td}><Cote cotation={r.etat.residuel} /></td>
                      <td style={s.td}>{TENDANCES[r.etat.tendance] || "—"}</td>
                      <td style={{ ...s.td, whiteSpace: "nowrap", color: r.etat.revue_en_retard ? ROUGE_RETARD : undefined, fontWeight: r.etat.revue_en_retard ? 600 : undefined }}>
                        {r.etat.prochaine_revue ? dateFr(r.etat.prochaine_revue) : r.statut === "actif" ? "À évaluer" : "—"}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </Etat>
      </Carte>
    </div>
  );
}

const VIDE = { intitule: "", niveau: "organisation", programme: "", projet: "", bailleur: "", categorie: "", proprietaire: "" };

function NouveauRisque({ categories }) {
  const navigate = useNavigate();
  const [form, setForm] = useState(VIDE);
  const [erreur, setErreur] = useState("");
  const programmes = useDonnees("programmes/");
  const projets = useDonnees("projets/");
  const bailleurs = useDonnees("financements/bailleurs/");
  const intervenants = useDonnees("projets/intervenants/");
  const objet = OBJET_DU_NIVEAU[form.niveau];
  const listes = {
    programme: (programmes.data || []).map((p) => [p.id, p.nom]),
    projet: (projets.data || []).map((p) => [p.id, `${p.code} · ${p.intitule}`]),
    bailleur: (bailleurs.data || []).map((b) => [b.id, b.nom]),
  };
  const champ = (nom) => ({ valeur: form[nom], onChange: (valeur) => setForm({ ...form, [nom]: valeur }) });

  const creer = (e) => {
    e.preventDefault();
    setErreur("");
    // seul l'objet du niveau choisi part ; les champs vides partent à null
    const corps = { intitule: form.intitule, niveau: form.niveau, categorie: form.categorie, proprietaire: form.proprietaire || null };
    if (objet) corps[objet] = form[objet] || null;
    api.post("risques/risques/", corps)
      .then((res) => navigate(`/risques/${res.data.id}`))
      .catch((err) => setErreur(messageErreur(err)));
  };

  return (
    <Carte titre="Nouveau risque" style={{ marginBottom: "1rem" }}>
      {erreur && <div style={s.erreur}>{erreur}</div>}
      <form onSubmit={creer} style={formLigne}>
        <label>Intitulé<br />
          <input value={form.intitule} required onChange={(e) => setForm({ ...form, intitule: e.target.value })}
            placeholder="Retard de versement d'une tranche" style={{ ...s.champ, minWidth: "260px" }} />
        </label>
        <label>Niveau<br /><Choix {...champ("niveau")} libelle="Niveau du registre" options={options(NIVEAUX_REGISTRE)} /></label>
        {objet && (
          <label>{NIVEAUX_REGISTRE[form.niveau]}<br />
            <Choix {...champ(objet)} vide="Choisir…" libelle={NIVEAUX_REGISTRE[form.niveau]} options={listes[objet]} />
          </label>
        )}
        <label>Catégorie<br />
          <Choix {...champ("categorie")} vide="Choisir…" libelle="Catégorie" options={categories.filter((c) => c.active).map((c) => [c.id, c.libelle])} />
        </label>
        <label>Propriétaire<br />
          <Choix {...champ("proprietaire")} vide="—" libelle="Propriétaire du risque" options={(intervenants.data || []).map((p) => [p.id, p.nom])} />
        </label>
        <button type="submit" style={s.btnPrimaire}>Créer et ouvrir la fiche</button>
      </form>
    </Carte>
  );
}
