import { useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import api from "../../services/api";
import { useAuth } from "../../contexts/useAuth";
import { Carte, Etat, Ligne, Pastille } from "../conductor/ui";
import { dateFr, s, useDonnees } from "../conductor/outils";
import { Saisie } from "../planification/Mab";
import { fcfa, messageErreur } from "../planification/outils";
import { ETATS_RECETTE, MODES, STATUTS, TEINTE_STATUT, nature } from "./outils";

// Fiche d'un don (M13-02) : détail, justificatif, contrôle éthique, recette liée, reçu et lettre de remerciement.
export default function Don() {
  const { id } = useParams();
  const navigate = useNavigate();
  const { utilisateur } = useAuth();
  const estDirection = utilisateur?.role === "direction";
  const ressource = useDonnees(`dons/dons/${id}/`);
  const [note, setNote] = useState("");
  const [message, setMessage] = useState({ erreur: "", succes: "" });
  const envoyer = (requete, succes = "") => {
    setMessage({ erreur: "", succes: "" });
    requete.then(() => { setMessage({ erreur: "", succes }); ressource.recharger(); })
      .catch((err) => setMessage({ erreur: messageErreur(err), succes: "" }));
  };
  const joindre = (e) => {
    const fichier = e.target.files[0];
    if (!fichier) return;
    const corps = new FormData();
    corps.append("justificatif", fichier);
    envoyer(api.patch(`dons/dons/${id}/`, corps), "Justificatif joint.");
  };
  const supprimer = () => {
    if (!window.confirm("Supprimer définitivement ce don encore à vérifier ?")) return;
    api.delete(`dons/dons/${id}/`).then(() => navigate("/dons")).catch((err) => setMessage({ erreur: messageErreur(err), succes: "" }));
  };
  return (
    <div>
      <Link to="/dons" style={s.lien}>← Dons et donateurs</Link>
      {message.erreur && <div style={s.erreur}>{message.erreur}</div>}
      {message.succes && <div style={s.succes}>{message.succes}</div>}
      <Etat ressource={ressource}>
        {(d) => (
          <div>
            <div style={s.entete}>
              <div>
                <h1 style={s.titre}>Don {d.numero}</h1>
                <p style={s.sousTitre}>
                  <Link to={`/dons/donateurs/${d.donateur}`} style={s.lien}>{d.donateur_nom}</Link> · {dateFr(d.date)} · <Pastille niveau={TEINTE_STATUT[d.statut]}>{STATUTS[d.statut]}</Pastille>
                </p>
              </div>
              {d.statut === "valide" && (
                <div style={{ display: "flex", gap: "8px" }}>
                  <Link to={`/dons/${d.id}/recu`} style={s.btnSecondaire}>Reçu</Link>
                  <Link to={`/dons/${d.id}/lettre`} style={s.btnSecondaire}>Lettre de remerciement</Link>
                </div>
              )}
            </div>
            <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(320px, 1fr))", gap: "1rem" }}>
              <Carte titre="Don">
                <Ligne libelle="Nature">{nature(d)}</Ligne>
                <Ligne libelle={d.forme === "nature" ? "Valorisation" : "Montant"}>{fcfa(d.montant)} FCFA</Ligne>
                {d.forme === "financier" && <Ligne libelle="Mode de paiement">{MODES[d.mode]}{d.recurrent ? " · récurrent" : ""}</Ligne>}
                <Ligne libelle="Affectation">{d.projet_code || d.programme_nom || "—"}</Ligne>
                <Ligne libelle="Description">
                  <Saisie key={d.description} type="text" valeur={d.description} largeur={220} peutEcrire libelle="Description"
                    onSauve={(v) => envoyer(api.patch(`dons/dons/${id}/`, { description: v }))} />
                </Ligne>
                <Ligne libelle="Justificatif">
                  {d.justificatif ? <a href={d.justificatif} target="_blank" rel="noreferrer" style={s.lien}>Ouvrir</a> : "—"}{" "}
                  <input type="file" aria-label="Joindre un justificatif" onChange={joindre} style={{ fontSize: "12px", maxWidth: "200px" }} />
                </Ligne>
              </Carte>
              <Carte titre="Contrôle et comptabilité">
                <Ligne libelle="Contrôle éthique">{d.controle_le ? `${STATUTS[d.statut]} le ${dateFr(d.controle_le)}` : d.statut === "a_verifier" ? "En attente de la Direction" : "Sous le seuil d'alerte"}</Ligne>
                {d.note_controle && <Ligne libelle="Note du contrôle">{d.note_controle}</Ligne>}
                <Ligne libelle="Recette">
                  {d.recette_reference ? <Link to="/finances/recettes" style={s.lien}>{d.recette_reference}</Link> : d.forme === "nature" ? "Aucune (don en nature)" : "—"}
                </Ligne>
                {d.situation_recette && <Ligne libelle="Encaissement">{ETATS_RECETTE[d.situation_recette.etat]} · {fcfa(d.situation_recette.encaisse)} FCFA reçus</Ligne>}
                {d.statut === "a_verifier" && (
                  <div style={{ marginTop: "12px" }}>
                    {estDirection && (
                      <div style={{ display: "flex", flexWrap: "wrap", gap: "8px", alignItems: "flex-end" }}>
                        <label style={{ fontSize: "13px" }}>Note (obligatoire pour un refus)<br />
                          <input value={note} onChange={(e) => setNote(e.target.value)} style={{ ...s.champ, minWidth: "240px" }} />
                        </label>
                        <button style={s.btnPrimaire} onClick={() => envoyer(api.post(`dons/dons/${id}/valider/`, { note }), "Don validé.")}>Valider</button>
                        <button style={s.btnSecondaire} onClick={() => envoyer(api.post(`dons/dons/${id}/refuser/`, { note }), "Don refusé.")}>Refuser</button>
                      </div>
                    )}
                    <button style={{ ...s.btnSecondaire, marginTop: "8px" }} onClick={supprimer}>Supprimer ce don</button>
                  </div>
                )}
              </Carte>
            </div>
          </div>
        )}
      </Etat>
    </div>
  );
}
