import { Etat } from "../conductor/ui";
import { dateFr, s, useDonnees } from "../conductor/outils";
import { valeur } from "./outils";

// Page publique « Notre impact » (M23-04), sans connexion : des totaux validés, lus à chaque visite, pour le site web.
const page = { minHeight: "100vh", background: "var(--fond)", padding: "2.5rem 1rem" };

export default function NotreImpact() {
  const ressource = useDonnees("pilotage/impact/");
  return (
    <div style={page}>
      <main style={{ maxWidth: "960px", margin: "0 auto", display: "grid", gap: "1.5rem" }}>
        <div>
          <p style={s.note}>IMPACT'LAB</p>
          <h1 style={s.titre}>Notre impact</h1>
          <p style={s.sousTitre}>
            Seuls des chiffres validés : les inscriptions validées par nos équipes et les enquêtes de suivi auxquelles les participants ont répondu.
          </p>
        </div>
        <Etat ressource={ressource}>
          {(d) => (
            <>
              <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(200px, 1fr))", gap: "1rem" }}>
                {d.chiffres.map((c) => (
                  <div key={c.libelle} style={s.carte}>
                    <div style={{ fontSize: "30px", fontWeight: 700, color: "var(--bleu)", fontVariantNumeric: "tabular-nums" }}>{valeur(c)}</div>
                    <div style={{ fontWeight: 500, color: "var(--texte)", marginTop: "4px" }}>{c.libelle}</div>
                    {c.note && <div style={s.note}>{c.note}</div>}
                  </div>
                ))}
              </div>
              <p style={s.note}>Chiffres mis à jour le {dateFr(d.mis_a_jour)}.</p>
            </>
          )}
        </Etat>
      </main>
    </div>
  );
}
