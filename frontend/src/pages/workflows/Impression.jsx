import { useState } from "react";
import { Link, useParams, useSearchParams } from "react-router-dom";
import { ArrowLeft, Printer } from "lucide-react";
import { Carte, Etat } from "../conductor/ui";
import { s, useDonnees } from "../conductor/outils";
import { ORGANISATION } from "../dons/outils";
import { formLigne } from "../projets/outils";
import { remplir } from "./outils";

// Modèle de document généré (M20-07) : pré-rempli avec la demande quand elle est donnée, champs restants à compléter, puis impression.
export default function Impression() {
  const { id } = useParams();
  const demande = useSearchParams()[0].get("demande");
  const modele = useDonnees(`workflows/modeles/${id}/`, demande ? { demande } : {});
  return (
    <div>
      <style>{"@media print { @page { size: A4 portrait; margin: 14mm; } }"}</style>
      <Link className="no-print" to={demande ? `/procedures/demandes/${demande}` : "/procedures?onglet=modeles"}
        style={{ ...s.lien, display: "inline-flex", alignItems: "center", gap: "6px", marginBottom: "1rem" }}>
        <ArrowLeft size={16} aria-hidden="true" /> {demande ? "Retour à la demande" : "Modèles de documents"}
      </Link>
      <Etat ressource={modele}>{(m) => <Document m={m} />}</Etat>
    </div>
  );
}

function Document({ m }) {
  const [valeurs, setValeurs] = useState(m.valeurs);
  return (
    <>
      <div className="no-print" style={{ marginBottom: "1rem" }}>
        <Carte titre="Champs à remplir">
          <div style={formLigne}>
            {m.champs.map((champ) => (
              <label key={champ}>{champ.replaceAll("_", " ")}<br />
                <input value={valeurs[champ] || ""} onChange={(e) => setValeurs({ ...valeurs, [champ]: e.target.value })} style={{ ...s.champ, minWidth: "180px" }} />
              </label>
            ))}
            <button type="button" onClick={() => window.print()} style={{ ...s.btnPrimaire, display: "inline-flex", alignItems: "center", gap: "6px" }}>
              <Printer size={16} aria-hidden="true" /> Imprimer
            </button>
          </div>
        </Carte>
      </div>
      <div style={papier}>
        <div style={{ display: "flex", justifyContent: "space-between", fontWeight: 700, fontSize: "15px", marginBottom: "16px" }}>
          <span>{ORGANISATION}</span>
          <span style={{ fontSize: "12px", fontWeight: 500 }}>{m.titre}{m.annexe && ` — ${m.annexe}`}</span>
        </div>
        <div style={{ whiteSpace: "pre-wrap" }}>{remplir(m.corps, valeurs)}</div>
      </div>
    </>
  );
}

const papier = { maxWidth: "760px", margin: "0 auto", background: "#fff", padding: "28px 32px", fontSize: "13px", lineHeight: 1.6, color: "#18181B", border: "1px solid var(--bordure)", borderRadius: "var(--rayon)" };
