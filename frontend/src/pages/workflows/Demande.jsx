import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import { ArrowLeft } from "lucide-react";
import api from "../../services/api";
import { Carte, Etat, Ligne, Pastille } from "../conductor/ui";
import { dateFr, s, texte, useDonnees } from "../conductor/outils";
import { dateHeure } from "../ethique/outils";
import { fcfa } from "../planification/outils";
import { Choix, Tableau } from "../projets/ui";
import AideProcedure from "./AideProcedure";
import { DECISIONS, STATUTS_DEMANDE, useEnvoi } from "./outils";

// Fiche d'une demande du moteur : dossier, étapes signées, décision de l'étape en cours, document pré-rempli.
export default function Demande() {
  const { id } = useParams();
  const demande = useDonnees(`workflows/demandes/${id}/`);
  return (
    <div>
      <Link to="/procedures?onglet=demandes" style={{ ...s.lien, display: "inline-flex", alignItems: "center", gap: "6px", marginBottom: "1rem" }}>
        <ArrowLeft size={16} aria-hidden="true" /> Demandes
      </Link>
      <Etat ressource={demande}>{(d) => <Fiche d={d} recharger={demande.recharger} />}</Etat>
    </div>
  );
}

function Fiche({ d, recharger }) {
  const modeles = useDonnees("workflows/modeles/");
  const [modele, setModele] = useState("");
  const [commentaire, setCommentaire] = useState("");
  const [erreur, envoyer, envoi] = useEnvoi(() => { setCommentaire(""); recharger(); });
  // L'étape visée part avec la décision : l'API refuse si elle n'est plus en cours (second clic, autre signataire)
  const etape = d.validations.find((v) => v.decision === "attente")?.ordre;
  const decider = (decision) => envoyer(api.post(`workflows/demandes/${d.id}/${decision}/`, { etape, commentaire }));
  // Les commentaires laissés aux étapes, à la suite
  const remarques = d.validations.filter((v) => v.commentaire).map((v) => `${v.libelle} : ${v.commentaire}`).join(" · ");
  return (
    <>
      <div style={s.entete}>
        <div>
          <h1 style={s.titre}>{d.reference} — {d.objet}</h1>
          <p style={s.sousTitre}>{d.circuit_libelle} · <Pastille niveau={STATUTS_DEMANDE[d.statut][1]}>{STATUTS_DEMANDE[d.statut][0]}</Pastille></p>
        </div>
        <AideProcedure code={d.procedure_code} version={d.procedure} />
      </div>
      {erreur && <div style={s.erreur}>{erreur}</div>}
      <div style={{ display: "grid", gap: "1rem", gridTemplateColumns: "repeat(auto-fit, minmax(300px, 1fr))", alignItems: "start", marginBottom: "1rem" }}>
        <Carte titre="Dossier">
          <Ligne libelle="Demandeur">{d.demandeur_nom}</Ligne>
          <Ligne libelle="Déposée le">{dateHeure(d.created_at)}</Ligne>
          <Ligne libelle="Montant">{fcfa(d.montant)} FCFA</Ligne>
          <Ligne libelle="Procédure applicable">
            {d.procedure ? <Link to={`/procedures/manuel/${d.procedure_code}?version=${d.procedure}`} style={s.lien}>{d.procedure_libelle}</Link> : "—"}
          </Ligne>
          {d.cloturee_le && <Ligne libelle="Close le">{dateHeure(d.cloturee_le)}</Ligne>}
          <p style={{ whiteSpace: "pre-line", fontSize: "13.5px", marginBottom: 0 }}>{texte(d.description)}</p>
        </Carte>
        <Carte titre="Document à imprimer">
          <Etat ressource={modeles}>
            {(liste) => (
              <div style={{ display: "flex", gap: "8px", alignItems: "center", flexWrap: "wrap" }}>
                <Choix valeur={modele} vide="Choisir un modèle…" libelle="Modèle" options={liste.map((m) => [m.id, m.titre])} onChange={setModele} />
                {modele && <Link to={`/procedures/modeles/${modele}/imprimer?demande=${d.id}`} style={s.btnSecondaire}>Générer pré-rempli</Link>}
              </div>
            )}
          </Etat>
        </Carte>
      </div>
      <Carte titre="Circuit et signatures">
        <Tableau colonnes={["Étape", "Rôle", "Décision", "Par", "Le", "Échéance", "Empreinte SHA-256"]} vide=""
          lignes={d.validations.map((v) => [
            `${v.ordre}. ${v.libelle}`, v.role_libelle,
            <Pastille key="d" niveau={DECISIONS[v.decision][1]}>{DECISIONS[v.decision][0]}</Pastille>,
            v.auteur_nom ? `${v.auteur_nom}${v.pour_compte_de_nom ? ` pour ${v.pour_compte_de_nom}` : ""}` : "—",
            dateHeure(v.date),
            v.echeance ? <span key="e">{dateFr(v.echeance)}{v.en_retard && <> <Pastille niveau="rouge">En retard</Pastille></>}</span> : "—",
            v.decision === "attente" && !v.empreinte ? "—" : (
              <span key="h" title={v.empreinte} style={{ fontFamily: "monospace", fontSize: "12px" }}>
                {v.empreinte && `${v.empreinte.slice(0, 12)}… `}
                {v.signature_intacte ? <Pastille niveau="vert">Intacte</Pastille> : <Pastille niveau="rouge">Altérée</Pastille>}
              </span>
            ),
          ])} />
        {remarques && <p style={{ ...s.note, marginBottom: 0 }}>{remarques}</p>}
        {d.peut_decider && (
          <div style={{ display: "grid", gap: "8px", marginTop: "12px" }}>
            <textarea rows={2} value={commentaire} onChange={(e) => setCommentaire(e.target.value)} aria-label="Commentaire"
              placeholder="Commentaire (obligatoire pour un rejet)" style={{ ...s.champ, width: "100%" }} />
            <div style={{ display: "flex", gap: "8px" }}>
              <button type="button" style={s.btnPrimaire} disabled={envoi} onClick={() => decider("approuver")}>Approuver et signer</button>
              <button type="button" style={s.btnSecondaire} disabled={envoi} onClick={() => decider("rejeter")}>Rejeter</button>
            </div>
          </div>
        )}
        <p style={{ ...s.note, marginBottom: 0 }}>
          Signature simple : horodatage, identité du compte et empreinte du contenu validé, chaînée à l'étape précédente. Elle ne vaut pas signature
          électronique qualifiée.
        </p>
      </Carte>
    </>
  );
}
