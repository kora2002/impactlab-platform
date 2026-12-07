import { useState } from "react";
import api from "../../services/api";
import { Carte, Etat, Ligne } from "../conductor/ui";
import { dateFr, s, useDonnees } from "../conductor/outils";
import { Saisie } from "../planification/Mab";
import { messageErreur } from "../planification/outils";
import { formLigne } from "../projets/outils";
import { Choix, Tableau } from "../projets/ui";

const VIDE = { version: "", date_approbation: "", resolution: "", texte: "" };
const colonnes = { display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(320px, 1fr))", gap: "1rem", marginBottom: "1rem" };
// Code technique d'une catégorie tiré de son libellé : « Santé & sécurité » → « sante-securite »
const codeDe = (libelle) => libelle.normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase()
  .replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "").slice(0, 30);

// Politique de gestion des risques et appétence par catégorie (M28-01), taxonomie (M28-02). Écriture : Direction.
export default function Politique({ estDirection }) {
  const politiques = useDonnees("risques/politiques/");
  const categories = useDonnees("risques/categories/");
  const resolutions = useDonnees("risques/resolutions/");
  const [erreur, setErreur] = useState("");

  const envoyer = (requete) => {
    setErreur("");
    return requete
      .then(() => { politiques.recharger(); categories.recharger(); return true; })
      .catch((err) => { setErreur(messageErreur(err)); return false; });
  };

  return (
    <div>
      {erreur && <div style={s.erreur}>{erreur}</div>}
      <Etat ressource={politiques}>
        {(versions) => {
          const enVigueur = versions[0];
          return (
            <div>
              <div style={colonnes}>
                <Carte titre="Politique en vigueur">
                  {!enVigueur ? <div style={s.note}>Aucune politique enregistrée : aucun seuil d'appétence ne s'applique.</div> : (
                    <div>
                      <Ligne libelle="Version">{enVigueur.version}</Ligne>
                      <Ligne libelle="Approuvée le">{dateFr(enVigueur.date_approbation)}</Ligne>
                      <Ligne libelle="Résolution du CA">{enVigueur.resolution_numero || "—"}</Ligne>
                      {enVigueur.texte && <p style={{ ...s.note, marginTop: "10px", whiteSpace: "pre-wrap" }}>{enVigueur.texte}</p>}
                    </div>
                  )}
                  {versions.length > 1 && (
                    <div style={{ ...s.note, marginTop: "12px" }}>
                      Versions précédentes : {versions.slice(1).map((v) => `${v.version} (${dateFr(v.date_approbation)})`).join(", ")}
                    </div>
                  )}
                </Carte>
                {estDirection && (
                  <NouvelleVersion enVigueur={enVigueur} resolutions={resolutions.data || []} envoyer={envoyer} />
                )}
              </div>

              <Carte titre="Appétence : score résiduel maximal toléré par catégorie">
                <Etat ressource={categories}>
                  {(liste) => (
                    <Tableau vide="Aucune catégorie." colonnes={["Catégorie", "Seuil toléré (1 à 25)", "Active"]}
                      lignes={liste.map((c) => {
                        const seuil = enVigueur?.seuils.find((x) => x.categorie === c.id)?.score_max;
                        return [
                          <Saisie key={`l${c.libelle}`} type="text" valeur={c.libelle} largeur={280} peutEcrire={estDirection}
                            libelle="Libellé de la catégorie" onSauve={(libelle) => libelle.trim() && envoyer(api.patch(`risques/categories/${c.id}/`, { libelle }))} />,
                          enVigueur ? (
                            <Saisie key={`s${seuil}`} valeur={seuil} largeur={80} peutEcrire={estDirection} libelle={`Seuil — ${c.libelle}`}
                              onSauve={(score_max) => envoyer(api.post("risques/seuils/", { politique: enVigueur.id, categorie: c.id, score_max }))} />
                          ) : "—",
                          estDirection ? (
                            <input key="a" type="checkbox" checked={c.active} aria-label={`Catégorie active — ${c.libelle}`}
                              onChange={(e) => envoyer(api.patch(`risques/categories/${c.id}/`, { active: e.target.checked }))} />
                          ) : (c.active ? "Oui" : "Non"),
                        ];
                      })} />
                  )}
                </Etat>
                {estDirection && <NouvelleCategorie envoyer={envoyer} />}
                <div style={{ ...s.note, marginTop: "10px" }}>
                  Un risque dont le score résiduel dépasse le seuil de sa catégorie est signalé hors appétence. Sans seuil, rien n'est signalé.
                </div>
              </Carte>
            </div>
          );
        }}
      </Etat>
    </div>
  );
}

/** Nouvelle version de la politique : elle reprend les seuils de la version en vigueur, modifiables ensuite. */
function NouvelleVersion({ enVigueur, resolutions, envoyer }) {
  const [form, setForm] = useState(VIDE);
  const creer = (e) => {
    e.preventDefault();
    envoyer(api.post("risques/politiques/", { ...form, resolution: form.resolution || null }).then((res) =>
      Promise.all((enVigueur?.seuils || []).map((seuil) =>
        api.post("risques/seuils/", { politique: res.data.id, categorie: seuil.categorie, score_max: seuil.score_max })))))
      .then((ok) => { if (ok) setForm(VIDE); });
  };
  return (
    <Carte titre="Enregistrer une nouvelle version">
      <form onSubmit={creer} style={formLigne}>
        <label>Version<br /><input required value={form.version} onChange={(e) => setForm({ ...form, version: e.target.value })} placeholder="2027-1" style={{ ...s.champ, width: "120px" }} /></label>
        <label>Approuvée le<br /><input type="date" required value={form.date_approbation} onChange={(e) => setForm({ ...form, date_approbation: e.target.value })} style={s.champ} /></label>
        <label>Résolution du CA<br />
          <Choix valeur={form.resolution} vide="—" libelle="Résolution du CA" onChange={(resolution) => setForm({ ...form, resolution })}
            options={resolutions.map((r) => [r.id, `${r.numero} · ${r.libelle}`])} />
        </label>
        <label style={{ flexBasis: "100%" }}>Résumé de la politique<br />
          <textarea rows={3} value={form.texte} onChange={(e) => setForm({ ...form, texte: e.target.value })}
            style={{ ...s.champ, width: "100%", fontFamily: "inherit" }} />
        </label>
        <button type="submit" style={s.btnPrimaire}>Enregistrer la version</button>
      </form>
    </Carte>
  );
}

function NouvelleCategorie({ envoyer }) {
  const [libelle, setLibelle] = useState("");
  const ajouter = (e) => {
    e.preventDefault();
    envoyer(api.post("risques/categories/", { libelle, code: codeDe(libelle), ordre: 99 })).then((ok) => { if (ok) setLibelle(""); });
  };
  return (
    <form onSubmit={ajouter} style={{ ...formLigne, marginTop: "12px" }}>
      <label>Nouvelle catégorie<br /><input required value={libelle} onChange={(e) => setLibelle(e.target.value)} style={{ ...s.champ, minWidth: "240px" }} /></label>
      <button type="submit" style={s.btnSecondaire}>Ajouter</button>
    </form>
  );
}
