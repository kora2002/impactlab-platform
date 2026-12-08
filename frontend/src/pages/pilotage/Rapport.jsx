import { useParams, useSearchParams } from "react-router-dom";
import { Etat } from "../conductor/ui";
import { dateFr, s, useDonnees } from "../conductor/outils";
import { Document } from "../dons/Documents";
import { Tableau } from "../projets/ui";
import { cellule, valeur } from "./outils";

// Rapports standards (M23-02) : les chiffres des tableaux de bord sur la période, les parties à rédiger marquées « à compléter ».
const titre = { fontSize: "15px", fontWeight: 600, margin: "22px 0 8px" };
const discret = { fontSize: "12.5px", color: "#52525B" };

export default function RapportPilotage() {
  const { code } = useParams();
  const [params] = useSearchParams();
  const ressource = useDonnees(`pilotage/rapports/${code}/`, Object.fromEntries(params));
  return (
    <Etat ressource={ressource}>
      {(r) => (
        <Document retour="/pilotage" titre={r.titre}>
          <p>Période : {r.periode}.{r.echeance && ` À remettre au plus tard le ${dateFr(r.echeance)}.`}</p>
          <p style={{ ...s.avertissement, marginTop: "8px" }}>{r.avertissement}</p>
          {r.sections.map((section, i) => <Section key={i} section={section} />)}
        </Document>
      )}
    </Etat>
  );
}

function Section({ section }) {
  const vide = section.a_completer || !(section.chiffres?.length || section.alertes?.length || section.lignes?.length);
  return (
    <section style={{ breakInside: "avoid" }}>
      <h2 style={titre}>{section.titre}</h2>
      {vide ? (
        <p style={{ ...discret, fontStyle: "italic" }}>À compléter.{section.note ? ` ${section.note}` : ""}</p>
      ) : (
        <>
          {section.note && <p style={discret}>{section.note}</p>}
          {section.chiffres.length > 0 && (
            <Tableau vide="" colonnes={["Chiffre clé", "Valeur"]}
              lignes={section.chiffres.map((c) => [c.note ? `${c.libelle} (${c.note})` : c.libelle, valeur(c)])} />
          )}
          {section.alertes.length > 0 && (
            <>
              <p style={{ margin: "10px 0 4px", fontWeight: 500 }}>Points d'attention</p>
              <ul style={{ margin: 0, paddingLeft: "18px" }}>{section.alertes.map((a, i) => <li key={i}>{a}</li>)}</ul>
            </>
          )}
          {section.lignes.length > 0 && (
            <div style={{ marginTop: "8px" }}>
              <Tableau vide="" colonnes={section.colonnes} lignes={section.lignes.map((l) => l.map(cellule))} />
            </div>
          )}
        </>
      )}
    </section>
  );
}
