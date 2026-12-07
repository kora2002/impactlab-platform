import { Fragment, useState } from "react";
import { Link } from "react-router-dom";
import { Carte, Etat } from "../conductor/ui";
import { dateFr, s, useDonnees } from "../conductor/outils";
import { aujourdHui, formLigne } from "../projets/outils";
import { Choix, Tableau } from "../projets/ui";
import { FOND_NIVEAU, MOUVEMENTS, ROUGE_RETARD } from "./outils";
import { Cote } from "./ui";

const sansVides = (objet) => Object.fromEntries(Object.entries(objet).filter(([, valeur]) => valeur));
const colonnes = { display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(320px, 1fr))", gap: "1rem", marginBottom: "1rem" };
const lien = (risque) => <Link to={`/risques/${risque.id}`} style={s.lien}>{risque.reference}</Link>;

// Cartographie (M28-04) : carte 5 × 5 à une date, comparaison avec une autre date, risques à porter à la Direction.
export default function Cartographie() {
  const [filtres, setFiltres] = useState({ date: aujourdHui(), comparer: "", projet: "", categorie: "" });
  const objet = sansVides({ projet: filtres.projet, categorie: filtres.categorie });
  const carte = useDonnees("risques/carte/", sansVides(filtres));
  const registre = useDonnees("risques/risques/", { ...objet, statut: "actif" });
  const categories = useDonnees("risques/categories/");
  const projets = useDonnees("projets/");
  const changer = (champ) => (valeur) => setFiltres({ ...filtres, [champ]: valeur });

  return (
    <div>
      <Carte style={{ marginBottom: "1rem" }}>
        <div style={formLigne}>
          <label>Carte au<br />
            <input type="date" value={filtres.date} required onChange={(e) => changer("date")(e.target.value)} style={s.champ} />
          </label>
          <label>Comparer au<br />
            <input type="date" value={filtres.comparer} onChange={(e) => changer("comparer")(e.target.value)} style={s.champ} />
          </label>
          <label>Projet<br />
            <Choix valeur={filtres.projet} vide="Tous" libelle="Filtrer par projet" onChange={changer("projet")}
              options={(projets.data || []).map((p) => [p.id, p.code])} />
          </label>
          <label>Catégorie<br />
            <Choix valeur={filtres.categorie} vide="Toutes" libelle="Filtrer par catégorie" onChange={changer("categorie")}
              options={(categories.data || []).map((c) => [c.id, c.libelle])} />
          </label>
        </div>
      </Carte>

      <div style={colonnes}>
        <Carte titre={`Risques actifs au ${dateFr(filtres.date)}, cotation résiduelle`}>
          <Etat ressource={carte}>{(d) => <Grille cellules={d.cellules} />}</Etat>
        </Carte>
        <Etat ressource={registre}>
          {(risques) => (
            <div>
              <Carte titre="À porter à la Direction" style={{ marginBottom: "1rem" }}>
                <Tableau colonnes={["Réf.", "Risque", "Résiduel", "Escalade"]} vide="Aucun risque élevé ou critique."
                  lignes={risques.filter((r) => r.etat.escalade)
                    .sort((a, b) => b.etat.residuel.score - a.etat.residuel.score)
                    .map((r) => [lien(r), r.intitule, <Cote key="c" cotation={r.etat.residuel} />, r.etat.escalade])} />
              </Carte>
              <Carte titre="Revues en retard ou hors appétence">
                <Tableau colonnes={["Réf.", "Risque", "Signalement"]} vide="Aucun signalement."
                  lignes={risques.filter((r) => r.etat.revue_en_retard || r.etat.hors_appetence).map((r) => [
                    lien(r), r.intitule,
                    <span key="s" style={{ color: ROUGE_RETARD, fontWeight: 600 }}>
                      {[r.etat.revue_en_retard && (r.etat.residuel ? `revue prévue le ${dateFr(r.etat.prochaine_revue)}` : "jamais évalué"),
                        r.etat.hors_appetence && `au-delà du seuil toléré (${r.etat.seuil})`].filter(Boolean).join(" · ")}
                    </span>,
                  ])} />
              </Carte>
            </div>
          )}
        </Etat>
      </div>

      {filtres.comparer && carte.data?.comparaison && (
        <Carte titre={`Évolution du ${dateFr(carte.data.comparaison_du)} au ${dateFr(carte.data.comparaison_au)}`}>
          <Tableau colonnes={["Réf.", "Risque", "Score avant", "Score après", "Mouvement"]} vide="Aucun score n'a changé."
            lignes={carte.data.comparaison.map((m) => [lien(m), m.intitule, m.avant ?? "—", m.apres ?? "—", MOUVEMENTS[m.mouvement]])} />
        </Carte>
      )}
    </div>
  );
}

/** Carte de chaleur : probabilité de 5 (en haut) à 1, impact de 1 à 5 ; chaque case liste ses risques. */
function Grille({ cellules }) {
  const axe = { fontSize: "12px", color: "#71717A", textAlign: "center", alignSelf: "center" };
  const total = cellules.reduce((somme, c) => somme + c.risques.length, 0);
  return (
    <div>
      <div style={{ display: "grid", gridTemplateColumns: "26px repeat(5, minmax(0, 1fr))", gap: "4px" }}>
        {[5, 4, 3, 2, 1].map((p) => (
          <Fragment key={p}>
            <div style={axe}>{p}</div>
            {cellules.filter((c) => c.probabilite === p).map((c) => (
              <div key={c.impact} title={`Probabilité ${p} × impact ${c.impact} = ${c.score}`}
                style={{ background: FOND_NIVEAU[c.niveau], borderRadius: "6px", minHeight: "62px", padding: "5px 6px", color: "#18181B" }}>
                <div style={{ fontSize: "11px", color: "#4a4a4a" }}>{c.score}</div>
                {c.risques.map((r) => (
                  <Link key={r.id} to={`/risques/${r.id}`} title={r.intitule}
                    style={{ display: "inline-block", fontSize: "12px", fontWeight: "700", color: "#18181B", marginRight: "6px" }}>
                    {r.reference}
                  </Link>
                ))}
              </div>
            ))}
          </Fragment>
        ))}
        <div />
        {[1, 2, 3, 4, 5].map((i) => <div key={i} style={axe}>{i}</div>)}
      </div>
      <div style={{ ...s.note, marginTop: "8px" }}>
        Probabilité en lignes, impact en colonnes. {total ? `${total} risque(s) coté(s) à cette date.` : "Aucun risque coté à cette date."}
      </div>
    </div>
  );
}
