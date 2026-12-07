import { Link, useParams } from "react-router-dom";
import { Etat } from "../conductor/ui";
import { dateFr, s, useDonnees } from "../conductor/outils";
import { fcfa } from "../planification/outils";
import { aujourdHui } from "../projets/outils";
import { Tableau } from "../projets/ui";
import { MODES, ORGANISATION, nature, nomComplet } from "./outils";

// Reçu, lettre de remerciement et attestation annuelle (M13-04) : pages à imprimer, comme le procès-verbal de réunion.
const papier = { maxWidth: "720px", margin: "0 auto", background: "#fff", padding: "32px", fontSize: "14px", lineHeight: 1.6, color: "#18181B" };

export function Document({ retour, titre, children }) {
  return (
    <div>
      <style>{"@media print { @page { size: A4 portrait; margin: 18mm; } }"}</style>
      <div className="no-print" style={{ display: "flex", gap: "10px", alignItems: "center", marginBottom: "1rem" }}>
        <Link to={retour} style={s.lien}>← Retour</Link>
        <button onClick={() => window.print()} style={s.btnSecondaire}>Imprimer</button>
      </div>
      <div style={papier}>
        <div style={{ fontWeight: 700, fontSize: "18px" }}>{ORGANISATION}</div>
        <h1 style={{ fontSize: "20px", margin: "24px 0 16px" }}>{titre}</h1>
        {children}
        <p style={{ marginTop: "32px" }}>Fait le {dateFr(aujourdHui())}.</p>
        <p style={{ marginTop: "8px" }}>Le représentant légal</p>
        <div style={{ height: "70px", borderBottom: "1px solid #71717A", width: "240px" }} />
      </div>
    </div>
  );
}

const destinataire = (d) => [nomComplet(d), d.representant && `à l'attention de ${d.representant}`, d.adresse].filter(Boolean);
const affectation = (don) => (don.projet_code ? `projet ${don.projet_code}` : don.programme_nom ? `programme ${don.programme_nom}` : "");

function AvecDon({ Contenu }) {
  const { id } = useParams();
  const don = useDonnees(`dons/dons/${id}/`);
  return (
    <Etat ressource={don}>
      {(d) => d.statut !== "valide"
        ? <div style={s.erreur}>Seul un don validé donne lieu à un reçu ou à une lettre de remerciement.</div>
        : <AvecDonateur don={d} Contenu={Contenu} />}
    </Etat>
  );
}

function AvecDonateur({ don, Contenu }) {
  const donateur = useDonnees(`dons/donateurs/${don.donateur}/`);
  return <Etat ressource={donateur}>{(personne) => <Contenu don={don} donateur={personne} />}</Etat>;
}

function ContenuRecu({ don, donateur }) {
  return (
    <Document retour={`/dons/${don.id}`} titre={`Reçu de don n° ${don.numero}`}>
      <p>Reçu de : <strong>{destinataire(donateur).join(", ")}</strong></p>
      <p>Date du don : {dateFr(don.date)}</p>
      <p>Nature : {nature(don)}{don.description ? ` — ${don.description}` : ""}</p>
      <p>{don.forme === "nature" ? "Valorisation" : "Montant"} : <strong>{fcfa(don.montant)} FCFA</strong>{don.forme === "financier" ? `, par ${MODES[don.mode]?.toLowerCase()}` : ""}</p>
      {affectation(don) && <p>Affectation : {affectation(don)}</p>}
      <p>{ORGANISATION} atteste avoir reçu ce don et en remercie son auteur.</p>
    </Document>
  );
}

function ContenuLettre({ don, donateur }) {
  return (
    <Document retour={`/dons/${don.id}`} titre="Lettre de remerciement">
      <p>{destinataire(donateur).map((ligne) => <span key={ligne}>{ligne}<br /></span>)}</p>
      <p>Madame, Monsieur,</p>
      <p>
        Nous avons bien reçu votre {don.forme === "nature" ? "don en nature" : "don"} du {dateFr(don.date)}, d'{don.forme === "nature" ? "une valeur" : "un montant"} de {fcfa(don.montant)} FCFA{affectation(don) && ` au profit du ${affectation(don)}`},
        enregistré sous le numéro {don.numero}. Toute l'équipe d'{ORGANISATION} vous en remercie chaleureusement.
      </p>
      <p>Votre soutien nous aide à accompagner les jeunes et les structures que nous servons. Nous vous rendrons compte de l'usage de ce don.</p>
      <p>Nous vous prions d'agréer, Madame, Monsieur, l'expression de notre profonde gratitude.</p>
    </Document>
  );
}

export const Recu = () => <AvecDon Contenu={ContenuRecu} />;
export const Lettre = () => <AvecDon Contenu={ContenuLettre} />;

export function Attestation() {
  const { id, annee } = useParams();
  const ressource = useDonnees(`dons/attestation/${id}/${annee}/`);
  return (
    <Etat ressource={ressource}>
      {(a) => (
        <Document retour={`/dons/donateurs/${id}`} titre={`Attestation annuelle des dons — ${annee}`}>
          <p>{ORGANISATION} atteste avoir reçu de <strong>{destinataire(a.donateur).join(", ")}</strong>, au cours de l'année {annee}, les dons suivants :</p>
          <Tableau vide="Aucun don validé cette année." colonnes={["N°", "Date", "Nature", "Montant (FCFA)"]}
            lignes={a.dons.map((d) => [d.numero, dateFr(d.date), nature(d), fcfa(d.montant)])} />
          <p style={{ marginTop: "16px" }}>
            Total des dons financiers : <strong>{fcfa(a.financier)} FCFA</strong>. Total des dons en nature (valorisation) : <strong>{fcfa(a.nature)} FCFA</strong>.
          </p>
        </Document>
      )}
    </Etat>
  );
}
