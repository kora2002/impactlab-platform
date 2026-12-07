import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import api from "../../services/api";
import { useAuth } from "../../contexts/useAuth";
import { Carte, Etat, Ligne, Pastille } from "../conductor/ui";
import { dateFr, s, texte, useDonnees } from "../conductor/outils";
import { Saisie } from "../planification/Mab";
import { fcfa, messageErreur } from "../planification/outils";
import { formLigne } from "../projets/outils";
import { Choix, Tableau } from "../projets/ui";
import { Cnps, Depot, Fichier } from "./ui";
import { NIVEAU_MISSION, ROLES_FINANCES, ROLES_SUIVI, STATUTS_INTERVENANT, formulaire, note } from "./outils";

const CHAMPS = [["expertises", "Expertises", "text"], ["email", "Courriel", "email"], ["telephone", "Téléphone", "text"], ["adresse", "Adresse", "text"],
  ["references", "Références", "text"], ["tarif_presentiel", "Tarif jour présentiel (FCFA)", "number"], ["tarif_en_ligne", "Tarif jour en ligne (FCFA)", "number"],
  ["notes", "Notes", "text"]];

// Fiche d'un intervenant du vivier (M16) : profil, CV, attestation CNPS et missions.
export default function Intervenant() {
  const { id } = useParams();
  const { utilisateur } = useAuth();
  const role = utilisateur?.role;
  const peutSuivre = ROLES_SUIVI.includes(role);
  const peutPayer = ROLES_FINANCES.includes(role);
  const ressource = useDonnees(`consultants/intervenants/${id}/`);
  const [erreur, setErreur] = useState("");
  const envoyer = (requete) => {
    setErreur("");
    return requete.then(() => { ressource.recharger(); return true; }).catch((err) => { setErreur(messageErreur(err)); return false; });
  };
  const maj = (corps) => envoyer(api.patch(`consultants/intervenants/${id}/`, corps));
  return (
    <div>
      <Link to="/consultants" style={s.lien}>← Consultants</Link>
      {erreur && <div style={s.erreur}>{erreur}</div>}
      <Etat ressource={ressource}>
        {(i) => (
          <div>
            <div style={s.entete}>
              <div>
                <h1 style={s.titre}>{i.nom}</h1>
                <p style={s.sousTitre}>{i.statut_libelle}{i.actif ? "" : " · inactif"} · note moyenne {note(i.note_moyenne)}</p>
              </div>
            </div>
            <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(320px, 1fr))", gap: "1rem", marginBottom: "1rem" }}>
              <Carte titre="Profil">
                {CHAMPS.map(([champ, libelle, type]) => (
                  <Ligne key={champ} libelle={libelle}>
                    <Saisie key={`${champ}${i[champ]}`} type={type} valeur={i[champ]} largeur={type === "number" ? 130 : 220}
                      afficher={type === "number" ? fcfa : undefined} peutEcrire={peutSuivre} libelle={libelle}
                      onSauve={(v) => maj({ [champ]: v === "" && type === "number" ? null : v })} />
                  </Ligne>
                ))}
                <Ligne libelle="Statut">
                  <Choix valeur={i.statut} libelle="Statut" peutEcrire={peutSuivre} options={Object.entries(STATUTS_INTERVENANT)} onChange={(statut) => maj({ statut })} />
                </Ligne>
                <Ligne libelle="Dans le vivier">
                  <Choix valeur={String(i.actif)} libelle="Dans le vivier" peutEcrire={peutSuivre} options={[["true", "Actif"], ["false", "Inactif"]]}
                    onChange={(v) => maj({ actif: v === "true" })} />
                </Ligne>
                <Ligne libelle="Fournisseur">
                  {role === "direction" ? <LienFournisseur valeur={i.fournisseur} onChange={(fournisseur) => maj({ fournisseur: fournisseur || null })} /> : texte(i.fournisseur_nom)}
                </Ligne>
                <Ligne libelle="CV">
                  <Fichier url={i.cv} /> {peutSuivre && <Depot libelle="Déposer le CV" onFichier={(cv) => maj(formulaire({ cv }))} />}
                </Ligne>
              </Carte>
              <Carte titre="Régularité sociale (CNPS)">
                <Ligne libelle="Attestation"><Cnps intervenant={i} /></Ligne>
                <Ligne libelle="Pièce"><Fichier url={i.cnps_attestation} /></Ligne>
                {peutPayer && (
                  <div style={{ ...formLigne, marginTop: "10px" }}>
                    <label>Valable jusqu'au<br />
                      <Saisie key={i.cnps_validite} type="date" valeur={i.cnps_validite} largeur={150} afficher={dateFr} peutEcrire libelle="Fin de validité CNPS"
                        onSauve={(v) => envoyer(api.patch(`consultants/intervenants/${id}/cnps/`, { cnps_validite: v || null }))} />
                    </label>
                    <label>Attestation<br />
                      <Depot libelle="Déposer l'attestation CNPS" onFichier={(f) => envoyer(api.patch(`consultants/intervenants/${id}/cnps/`, formulaire({ cnps_attestation: f })))} />
                    </label>
                  </div>
                )}
                <div style={{ ...s.note, marginTop: "8px" }}>Sans attestation valide, aucun livrable de cet intervenant ne peut être rattaché à une réquisition de paiement.</div>
              </Carte>
            </div>
            <Carte titre="Missions">
              <Tableau vide="Aucune mission." colonnes={["Mission", "Projet", "Début", "Fin", "Honoraires (FCFA)", "Note", "Statut"]}
                lignes={i.missions.map((m) => [<Link key="m" to={`/consultants/missions/${m.id}`} style={s.lien}>{m.intitule}</Link>, texte(m.projet_code),
                  dateFr(m.debut), dateFr(m.fin), fcfa(m.honoraires), note(m.note), <Pastille key="s" niveau={NIVEAU_MISSION[m.statut]}>{m.statut_libelle}</Pastille>])} />
              {peutSuivre && <div style={{ ...s.note, marginTop: "8px" }}>Une nouvelle mission se crée dans l'onglet <Link to="/consultants?onglet=missions" style={s.lien}>Missions</Link>.</div>}
            </Carte>
          </div>
        )}
      </Etat>
    </div>
  );
}

// Le fichier fournisseurs n'est lisible que par la Direction et les Finances
function LienFournisseur({ valeur, onChange }) {
  const fournisseurs = useDonnees("decaissements/fournisseurs/");
  return <Choix valeur={valeur} vide="Aucun" libelle="Fournisseur" options={(fournisseurs.data || []).map((f) => [f.id, f.nom])} onChange={onChange} />;
}
