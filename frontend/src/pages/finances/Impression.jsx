import { Link, useParams } from "react-router-dom";
import { ArrowLeft, Printer } from "lucide-react";
import { Etat } from "../conductor/ui";
import { dateFr, s, useDonnees } from "../conductor/outils";
import { fcfa } from "../planification/outils";
import { ORGANISATION } from "../dons/outils";
import { MODELES, moisFr } from "./outils";

// Documents de décaissement à imprimer, d'après les modèles Word de l'organisation (liste dans MODELES).

export default function Impression() {
  const { id, modele } = useParams();
  const doc = useDonnees(`decaissements/requisitions/${id}/impression/`);
  const Modele = { requisition: FormulaireRequisition, demande: DemandeDecaissement, autorisation: AutorisationDecaissement }[modele]
    || FormulaireRequisition;

  return (
    <div>
      <style>{"@media print { @page { size: A4 portrait; margin: 14mm; } }"}</style>
      <div className="no-print" style={{ display: "flex", gap: "10px", alignItems: "center", flexWrap: "wrap", marginBottom: "1rem" }}>
        <Link to={`/finances/requisitions/${id}`} style={{ ...s.lien, display: "inline-flex", alignItems: "center", gap: "6px" }}>
          <ArrowLeft size={16} aria-hidden="true" /> Retour à la demande
        </Link>
        <nav aria-label="Document à imprimer" style={{ display: "flex", gap: "6px", flexWrap: "wrap", marginLeft: "auto" }}>
          {Object.entries(MODELES).map(([code, libelle]) => (
            <Link key={code} to={`/finances/requisitions/${id}/imprimer/${code}`} aria-current={code === modele ? "page" : undefined}
              style={{ ...s.btnSecondaire, ...(code === modele ? { borderColor: "var(--bleu)", color: "var(--bleu)" } : {}) }}>
              {libelle}
            </Link>
          ))}
        </nav>
        <button onClick={() => window.print()} style={{ ...s.btnPrimaire, display: "inline-flex", alignItems: "center", gap: "6px" }}>
          <Printer size={16} aria-hidden="true" /> Imprimer
        </button>
      </div>
      <Etat ressource={doc}>
        {(d) => (
          <>
            {!d.approuvee && (
              <p className="no-print" style={s.avertissement}>
                Demande au statut « {d.statut_libelle} » : les signatures des étapes non franchies restent à compléter à la main.
              </p>
            )}
            <div style={papier}><Modele d={d} /></div>
          </>
        )}
      </Etat>
    </div>
  );
}

// ─── Les trois modèles ────────────────────────────────────────────────────────

function FormulaireRequisition({ d }) {
  const { demande, verification, approbation } = d.signataires;
  return (
    <>
      <Titre>Formulaire de réquisition</Titre>
      <Champ libelle="Référence du dossier">{d.reference}</Champ>
      <EnTeteProjet d={d} />
      <Champ libelle="Nature / objet de la dépense">{d.objet}</Champ>
      <Champ libelle="Justification">{d.justification || "—"}</Champ>
      <TableauDemande d={d} />
      <Champ libelle="Montant total à réquisitionner">{fcfa(d.total)} XOF</Champ>
      <Champ libelle="Montant en lettres">{d.total_lettres}</Champ>
      <p style={{ margin: "8px 0 16px" }}>
        <strong>Pièces jointes/prévues :</strong>{" "}
        {["Bons de caisse", "Factures/reçus", "État de paiement", "Ordre/rapport de mission"].map((piece) => <Case key={piece}>{piece}</Case>)}
        <Case>Autres : ................</Case>
      </p>
      <table style={tableau}>
        <thead><tr>{["NOM", "SIGNATURE", "DATE"].map((t) => <th key={t} style={th}>{t}</th>)}</tr></thead>
        <tbody>
          {[["Demandé par", demande], ["Vérifié par", verification], ["Approuvé par", approbation]].map(([qui, sig]) => (
            <tr key={qui}>
              <td style={{ ...td, width: "45%" }}><strong>{qui} :</strong> {sig?.nom || ""}</td>
              <td style={{ ...td, height: "48px" }} />
              <td style={{ ...td, width: "20%" }}>{sig ? dateFr(sig.date) : ""}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </>
  );
}

function DemandeDecaissement({ d }) {
  const { demande, verification, approbation, decaissement } = d.signataires;
  return (
    <>
      <Titre>Demande et autorisation de décaissement de fonds</Titre>
      <SousTitre>Demande de décaissement</SousTitre>
      <Champ libelle="Référence du dossier">{d.reference}</Champ>
      <EnTeteProjet d={d} />
      <Champ libelle="Nature de la dépense">{d.activite || "—"}</Champ>
      <Champ libelle="Objet">{d.objet}</Champ>
      <TableauDemande d={d} />
      <Champ libelle="Montant total demandé">{fcfa(d.total)} XOF</Champ>
      <Champ libelle="Montant en lettres">{d.total_lettres}</Champ>
      <p style={{ margin: "6px 0" }}>
        <strong>Mode de paiement :</strong>{" "}
        <Case cochee={d.mode_paiement === "especes"}>Caisse</Case>
        <Case cochee={d.mode_paiement === "virement"}>Virement</Case>
        <Case>Mobile Money</Case>
        <Case cochee={d.mode_paiement === "cheque"}>Chèque</Case>
      </p>
      <p style={{ margin: "6px 0 14px" }}>
        <strong>Pièces à joindre selon le cas :</strong> bons de caisse, factures/reçus, état de paiement, ordre/rapport de mission ou preuve de service fait.
      </p>
      <Signatures cases={[["Demandée par", demande], ["Vérifiée par", verification]]} />
      <SousTitre>Autorisation de décaissement</SousTitre>
      <Signatures cases={[["Approuvée par", approbation], ["Décaissée par", decaissement]]} />
    </>
  );
}

function AutorisationDecaissement({ d }) {
  const { demande, verification, approbation, decaissement } = d.signataires;
  return (
    <>
      <Titre reference={`Ref : ${d.autorisation}`}>Autorisation de décaissement</Titre>
      <table style={tableau}>
        <tbody>
          <tr>
            <td style={td}><strong>Date de demande :</strong> {dateFr(d.date_demande)}</td>
            <td style={td}><strong>Motif de la demande :</strong> {d.objet}</td>
          </tr>
          <tr>
            <td style={td}><strong>Service/Projet demandeur :</strong> {d.projet}{d.activite ? ` · ${d.activite}` : ""}</td>
            <td style={td}><strong>MONTANT :</strong> {fcfa(d.total)} FCFA</td>
          </tr>
        </tbody>
      </table>
      <SousTitre>Détails des dépenses</SousTitre>
      <table style={tableau}>
        <thead>
          <tr>{["N°", "Nature de la dépense", "Quantité", "Prix unitaire", "Montant (FCFA)", "Justificatif de la dépense"].map((t) => <th key={t} style={th}>{t}</th>)}</tr>
        </thead>
        <tbody>
          {d.lignes.map((l, i) => (
            <tr key={i}>
              <td style={{ ...td, textAlign: "center" }}>{i + 1}</td>
              <td style={td}>{l.designation}</td>
              <td style={{ ...td, textAlign: "right" }}>{l.nb_mois > 1 ? `${l.quantite} × ${l.nb_mois} mois` : l.quantite}</td>
              <td style={{ ...td, textAlign: "right" }}>{fcfa(l.prix_unitaire)}</td>
              <td style={{ ...td, textAlign: "right" }}>{fcfa(l.montant)}</td>
              <td style={td} />
            </tr>
          ))}
          <tr>
            <td colSpan={4} style={{ ...td, fontWeight: 700 }}>MONTANT TOTAL (F CFA)</td>
            <td style={{ ...td, textAlign: "right", fontWeight: 700 }}>{fcfa(d.total)}</td>
            <td style={td} />
          </tr>
        </tbody>
      </table>
      <p style={{ margin: "4px 0 14px", fontSize: "12.5px" }}>Arrêtée à la somme de : {d.total_lettres}.</p>
      <Signatures cases={[["Demandé par", demande], ["Vérifié par", verification]]} />
      <Signatures cases={[["Approuvé par", approbation], ["Décaissée par", decaissement]]} />
    </>
  );
}

// ─── Morceaux communs ─────────────────────────────────────────────────────────

function Titre({ reference, children }) {
  return (
    <>
      <div style={{ display: "flex", justifyContent: "space-between", gap: "12px", fontWeight: 700, fontSize: "15px" }}>
        <span>{ORGANISATION}</span>
        {reference && <span style={{ fontSize: "13px", fontWeight: 600 }}>{reference}</span>}
      </div>
      <h1 style={{ fontSize: "18px", fontWeight: 700, textAlign: "center", textTransform: "uppercase", margin: "14px 0 18px" }}>{children}</h1>
    </>
  );
}

function SousTitre({ children }) {
  return <h2 style={{ fontSize: "14px", fontWeight: 700, textDecoration: "underline", margin: "16px 0 8px" }}>{children}</h2>;
}

function Champ({ libelle, children }) {
  return <p style={{ margin: "3px 0" }}><strong>{libelle} :</strong> {children}</p>;
}

function EnTeteProjet({ d }) {
  return (
    <>
      <Champ libelle="Projet">{d.projet}</Champ>
      <Champ libelle="Bailleur">{d.bailleurs.join(", ") || "—"}</Champ>
      <Champ libelle="Ligne budgétaire">{d.lignes_budgetaires.join(" ; ") || "à imputer par les finances"}</Champ>
    </>
  );
}

/** Case à cocher imprimée : cochée d'après les données, sinon à cocher à la main. */
function Case({ cochee = false, children }) {
  return <span style={{ marginRight: "14px", whiteSpace: "nowrap" }}>{cochee ? "☒" : "☐"} {children}</span>;
}

function TableauDemande({ d }) {
  return (
    <table style={{ ...tableau, margin: "12px 0" }}>
      <thead><tr>{["Date", "Référence", "Désignation", "Montant (FCFA)"].map((t) => <th key={t} style={th}>{t}</th>)}</tr></thead>
      <tbody>
        {d.lignes.map((l, i) => (
          <tr key={i}>
            <td style={td}>{moisFr(l.premier_mois.slice(0, 7))}</td>
            <td style={td}>{d.reference}</td>
            <td style={td}>{l.designation}{l.quantite > 1 || l.nb_mois > 1 ? ` (${l.quantite} × ${fcfa(l.prix_unitaire)}${l.nb_mois > 1 ? ` × ${l.nb_mois} mois` : ""})` : ""}</td>
            <td style={{ ...td, textAlign: "right" }}>{fcfa(l.montant)} XOF</td>
          </tr>
        ))}
        <tr>
          <td colSpan={3} style={{ ...td, fontWeight: 700 }}>TOTAL</td>
          <td style={{ ...td, textAlign: "right", fontWeight: 700 }}>{fcfa(d.total)} XOF</td>
        </tr>
      </tbody>
    </table>
  );
}

/** Cases de signature côte à côte : nom et fonction tirés du circuit, la signature à la main. */
function Signatures({ cases }) {
  return (
    <table style={{ ...tableau, tableLayout: "fixed", marginBottom: "12px" }}>
      <thead><tr>{cases.map(([titre]) => <th key={titre} style={th}>{titre}</th>)}</tr></thead>
      <tbody>
        <tr>
          {cases.map(([titre, sig]) => (
            <td key={titre} style={{ ...td, verticalAlign: "top", lineHeight: 1.7 }}>
              <div>Nom et prénoms : {sig?.nom || ""}</div>
              <div>Fonction : {sig?.fonction || ""}</div>
              <div>Date : {sig ? dateFr(sig.date) : ""}</div>
              <div>Signature :</div>
              <div style={{ height: "48px" }} />
            </td>
          ))}
        </tr>
      </tbody>
    </table>
  );
}

const papier = { maxWidth: "760px", margin: "0 auto", background: "#fff", padding: "28px 32px", fontSize: "13px", lineHeight: 1.5, color: "#18181B", border: "1px solid var(--bordure)", borderRadius: "var(--rayon)" };
const tableau = { width: "100%", borderCollapse: "collapse" };
const th = { border: "1px solid #18181B", padding: "6px 8px", fontSize: "12px", fontWeight: 700, textAlign: "left", background: "#F4F4F5" };
const td = { border: "1px solid #18181B", padding: "6px 8px", fontSize: "12.5px", verticalAlign: "middle" };
