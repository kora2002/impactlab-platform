import { useRef } from "react";
import { Link, useParams } from "react-router-dom";
import { Etat } from "../conductor/ui";
import { dateFr, s, useDonnees } from "../conductor/outils";
import { fcfa } from "../planification/outils";

const papier = { maxWidth: "760px", margin: "0 auto", background: "#fff", padding: "32px", fontSize: "13.5px", lineHeight: 1.6, color: "#18181B" };
const cellule = { border: "1px solid #18181B", padding: "4px 6px", textAlign: "left", verticalAlign: "top" };
const nombre = { ...cellule, textAlign: "right", whiteSpace: "nowrap" };

// Proposition mise en page (M29-08) : impression ou PDF par le navigateur, fichier pour Word.
export default function ImpressionProposition() {
  const { id } = useParams();
  const ressource = useDonnees(`propositions/propositions/${id}/`);
  const page = useRef(null);
  const pourWord = (reference) => {
    // shortcut: Word ouvre un document HTML enregistré en .doc ; passer à un vrai .docx si un bailleur impose son gabarit
    const html = `<html><head><meta charset="utf-8"><title>${reference}</title></head><body style="font-family:Calibri,Arial,sans-serif">${page.current.innerHTML}</body></html>`;
    const lien = document.createElement("a");
    lien.href = URL.createObjectURL(new Blob(["﻿", html], { type: "application/msword" }));
    lien.download = `${reference}.doc`;
    lien.click();
    URL.revokeObjectURL(lien.href);
  };
  return (
    <Etat ressource={ressource}>
      {(p) => (
        <div>
          <style>{"@media print { @page { size: A4 portrait; margin: 18mm; } }"}</style>
          <div className="no-print" style={{ display: "flex", gap: "10px", alignItems: "center", marginBottom: "1rem", flexWrap: "wrap" }}>
            <Link to={`/propositions/${p.id}`} style={s.lien}>← Retour à la proposition</Link>
            <button type="button" onClick={() => window.print()} style={s.btnPrimaire}>Imprimer ou enregistrer en PDF</button>
            <button type="button" onClick={() => pourWord(p.reference)} style={s.btnSecondaire}>Télécharger pour Word</button>
            {!["validee", "soumise", "retenue", "rejetee"].includes(p.statut) && <span style={s.avertissement}>Version de travail : la proposition n'est pas encore validée par la DE.</span>}
          </div>
          <div ref={page} style={papier}>
            <p style={{ fontWeight: 700, fontSize: "16px", margin: 0 }}>IMPACT'LAB</p>
            <h1 style={{ fontSize: "20px", margin: "20px 0 4px" }}>{p.intitule}</h1>
            <p style={{ margin: "0 0 4px" }}>{p.type_libelle} présentée à {p.bailleur_nom}{p.appel ? `, appel ${p.appel}` : ""}</p>
            <p style={{ margin: "0 0 16px", color: "#3F3F46" }}>
              Référence {p.reference}{p.debut_prevu ? ` · du ${dateFr(p.debut_prevu)}` : ""}{p.fin_prevue ? ` au ${dateFr(p.fin_prevue)}` : ""}
              {p.date_soumission ? ` · soumise le ${dateFr(p.date_soumission)}` : ""}
            </p>
            {p.sections.map((sec) => (
              <section key={sec.id} style={{ marginBottom: "16px" }}>
                <h2 style={{ fontSize: "15px", margin: "0 0 6px" }}>{sec.ordre}. {sec.titre}</h2>
                <div style={{ whiteSpace: "pre-wrap" }}>{sec.texte}</div>
              </section>
            ))}
            <h2 style={{ fontSize: "15px", margin: "20px 0 6px" }}>Budget (FCFA)</h2>
            <table style={{ width: "100%", borderCollapse: "collapse", fontSize: "12.5px" }}>
              <thead>
                <tr>{["Catégorie", "Libellé", "Activité", "Quantité", "Coût unitaire", "Montant", "Cofinancé"].map((t) => <th key={t} style={cellule}>{t}</th>)}</tr>
              </thead>
              <tbody>
                {p.lignes.map((l) => (
                  <tr key={l.id}>
                    <td style={cellule}>{l.categorie_libelle}</td><td style={cellule}>{l.libelle}</td><td style={cellule}>{l.activite}</td>
                    <td style={nombre}>{`${Number(l.quantite).toLocaleString("fr-FR")} ${l.unite}`.trim()}</td>
                    <td style={nombre}>{fcfa(l.cout_unitaire)}</td><td style={nombre}>{fcfa(l.montant)}</td><td style={nombre}>{fcfa(l.cofinance)}</td>
                  </tr>
                ))}
                {[["Coûts directs", p.budget.directs], [`Frais indirects (${Number(p.taux_indirects).toLocaleString("fr-FR")} %)`, p.budget.indirects], ["Total", p.budget.total],
                  ["Cofinancement", p.budget.cofinancement], ["Montant demandé au bailleur", p.budget.demande]].map(([libelle, montant]) => (
                  <tr key={libelle}><td colSpan={5} style={{ ...cellule, fontWeight: 600 }}>{libelle}</td><td style={{ ...nombre, fontWeight: 600 }}>{fcfa(montant)}</td><td style={cellule} /></tr>
                ))}
              </tbody>
            </table>
            {p.budget.en_devise && (
              <p style={{ marginTop: "8px" }}>
                Soit un total de {p.budget.en_devise.total.toLocaleString("fr-FR", { minimumFractionDigits: 2 })} {p.devise}, dont{" "}
                {p.budget.en_devise.demande.toLocaleString("fr-FR", { minimumFractionDigits: 2 })} {p.devise} demandés au bailleur (1 {p.devise} = {p.taux_change} FCFA).
              </p>
            )}
          </div>
        </div>
      )}
    </Etat>
  );
}
