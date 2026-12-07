import { useState } from "react";
import { Carte, Etat, TableJP } from "./ui";
import { s, useDonnees } from "./outils";

const STATUTS = ["Terminé", "En cours", "Non démarré", "Abandon"];

export default function JeunesPairs({ round }) {
  const [saisie, setSaisie] = useState("");
  const [filtres, setFiltres] = useState({ q: "", statut: "", alerte: "", page: 1 });
  const ressource = useDonnees("conductor/jp/", { round, ...filtres });

  const filtrer = (changement) => setFiltres({ ...filtres, ...changement, page: 1 });

  return (
    <div>
      <form onSubmit={(e) => { e.preventDefault(); filtrer({ q: saisie }); }}
        style={{ display: "flex", gap: "10px", marginBottom: "1rem", flexWrap: "wrap", alignItems: "center" }}>
        <input value={saisie} onChange={(e) => setSaisie(e.target.value)} placeholder="Rechercher un nom…"
          aria-label="Rechercher un Jeune Pair par nom" style={{ ...s.champ, minWidth: "240px" }} />
        <button type="submit" style={s.btnPrimaire}>Rechercher</button>
        <select value={filtres.statut} onChange={(e) => filtrer({ statut: e.target.value })}
          aria-label="Filtrer par statut" style={s.champ}>
          <option value="">Tous les statuts</option>
          {STATUTS.map((statut) => <option key={statut}>{statut}</option>)}
        </select>
        <label style={{ fontSize: "13px", color: "#71717A" }}>
          <input type="checkbox" checked={filtres.alerte === "1"}
            onChange={(e) => filtrer({ alerte: e.target.checked ? "1" : "" })} />{" "}
          Avec alerte ou doublon
        </label>
      </form>

      <Etat ressource={ressource}>
        {(page) => {
          const dernierePage = Math.max(1, Math.ceil(page.total / page.par_page));
          return (
            <Carte titre={`${page.total} fiches — un JP présent dans deux cohortes a une ligne par cohorte`}>
              <div style={{ overflowX: "auto" }}><TableJP jps={page.resultats} avecJL /></div>
              {dernierePage > 1 && (
                <div style={{ display: "flex", justifyContent: "center", alignItems: "center", gap: "12px", marginTop: "1rem", fontSize: "13px" }}>
                  <button disabled={page.page <= 1} style={s.btnSecondaire}
                    onClick={() => setFiltres({ ...filtres, page: page.page - 1 })}>← Précédent</button>
                  Page {page.page} sur {dernierePage}
                  <button disabled={page.page >= dernierePage} style={s.btnSecondaire}
                    onClick={() => setFiltres({ ...filtres, page: page.page + 1 })}>Suivant →</button>
                </div>
              )}
            </Carte>
          );
        }}
      </Etat>
    </div>
  );
}
