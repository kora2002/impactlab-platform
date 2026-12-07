import { useState } from "react";
import { CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { Carte, Etat } from "./ui";
import { BLEU_BARRE, dateFr, pct, s, useDonnees } from "./outils";

const INDICATEURS = {
  JP_ENREGISTRES: "JP enregistrés", JP_INSCRITS: "JP inscrits", JP_TERMINES: "JP terminés",
  JP1: "Taux d'enregistrement JP", JP3: "Taux d'achèvement", JP4: "JP en cours sous le seuil",
  JP5: "Inscrits non démarrés", JP6: "Taux d'attrition", JP7: "Part de femmes JP",
  JP8: "JP en situation de handicap", JL1: "Taux de déploiement JL", JL2: "Part de femmes JL déployées",
  JL3: "Achèvement de la formation JL", JL4: "JL actifs sur Conductor", JL5: "Anomalies de saisie",
  DQ1: "Doublons potentiels",
};
const EN_POURCENT = new Set(["JP1", "JP3", "JP6", "JP7", "JP8", "JL1", "JL2", "JL3", "JL4"]);

export default function Historique({ round }) {
  const ressource = useDonnees("conductor/historique/", { round });
  const [code, setCode] = useState("JP_ENREGISTRES");
  const afficher = (v) => (v === null || v === undefined ? "—" : EN_POURCENT.has(code) ? pct(v) : v);

  return (
    <Etat ressource={ressource}>
      {(releves) => {
        if (!releves.length) return <div style={s.centre}>Aucun relevé : l'historique se remplit à chaque import.</div>;
        const points = releves.map((r) => ({ date: dateFr(r.date), valeur: r[code] ?? null }));
        return (
          <Carte titre="Évolution d'un indicateur, relevé après relevé">
            <label style={{ fontSize: "13px", color: "#71717A" }}>
              Indicateur{" "}
              <select value={code} onChange={(e) => setCode(e.target.value)} style={s.champ}>
                {Object.entries(INDICATEURS).map(([c, libelle]) => <option key={c} value={c}>{libelle}</option>)}
              </select>
            </label>
            <div style={{ height: "300px", marginTop: "1rem" }}>
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={points} margin={{ top: 10, right: 20, bottom: 0, left: 0 }}>
                  <CartesianGrid stroke="#E4E4E7" />
                  <XAxis dataKey="date" fontSize={12} />
                  <YAxis fontSize={12} tickFormatter={(v) => (EN_POURCENT.has(code) ? pct(v, 0) : v)} />
                  <Tooltip formatter={(v) => [afficher(v), INDICATEURS[code]]} />
                  <Line type="monotone" dataKey="valeur" stroke={BLEU_BARRE} strokeWidth={2} dot={{ r: 4 }} isAnimationActive={false} />
                </LineChart>
              </ResponsiveContainer>
            </div>
            <table style={{ ...s.table, marginTop: "1rem" }}>
              <thead>
                <tr><th style={s.th}>Date du relevé</th><th style={s.th}>{INDICATEURS[code]}</th></tr>
              </thead>
              <tbody>
                {points.map((p) => (
                  <tr key={p.date}><td style={s.td}>{p.date}</td><td style={s.td}>{afficher(p.valeur)}</td></tr>
                ))}
              </tbody>
            </table>
          </Carte>
        );
      }}
    </Etat>
  );
}
