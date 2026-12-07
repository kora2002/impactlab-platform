import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import api from "../../services/api";
import { Carte, Etat, Ligne, Pastille } from "../conductor/ui";
import { dateFr, s, useDonnees } from "../conductor/outils";
import { Saisie } from "../planification/Mab";
import { fcfa, messageErreur } from "../planification/outils";
import { aujourdHui } from "../projets/outils";
import { Choix, Tableau } from "../projets/ui";
import { CANAUX, STATUTS, TEINTE_STATUT, TYPES, nature, nomComplet } from "./outils";

const CHAMPS = [["email", "Courriel", "email"], ["telephone", "Téléphone", "text"], ["adresse", "Adresse", "text"], ["segment", "Segment", "text"], ["notes", "Notes", "text"]];

// Fiche d'un donateur (M13-01) : coordonnées, préférences, consentement, historique des dons et attestations annuelles.
export default function Donateur() {
  const { id } = useParams();
  const ressource = useDonnees(`dons/donateurs/${id}/`);
  const [erreur, setErreur] = useState("");
  const maj = (corps) => {
    setErreur("");
    api.patch(`dons/donateurs/${id}/`, corps).then(ressource.recharger).catch((err) => setErreur(messageErreur(err)));
  };
  return (
    <div>
      <Link to="/dons?onglet=donateurs" style={s.lien}>← Donateurs</Link>
      {erreur && <div style={s.erreur}>{erreur}</div>}
      <Etat ressource={ressource}>
        {(d) => (
          <div>
            <div style={s.entete}>
              <div>
                <h1 style={s.titre}>{nomComplet(d)}</h1>
                <p style={s.sousTitre}>{TYPES[d.type]}{d.representant ? ` · représenté par ${d.representant}` : ""}</p>
              </div>
            </div>
            <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(320px, 1fr))", gap: "1rem", marginBottom: "1rem" }}>
              <Carte titre="Coordonnées et préférences">
                {CHAMPS.map(([champ, libelle, type]) => (
                  <Ligne key={champ} libelle={libelle}>
                    <Saisie key={`${champ}${d[champ]}`} type={type} valeur={d[champ]} largeur={220} peutEcrire libelle={libelle} onSauve={(v) => maj({ [champ]: v })} />
                  </Ligne>
                ))}
                <Ligne libelle="Canal préféré">
                  <Choix valeur={d.canal} vide="—" libelle="Canal préféré" options={Object.entries(CANAUX)} onChange={(canal) => maj({ canal })} />
                </Ligne>
                <Ligne libelle="Accepte d'être contacté">
                  <label><input type="checkbox" checked={d.consentement}
                    onChange={(e) => maj({ consentement: e.target.checked, date_consentement: e.target.checked ? aujourdHui() : null })} />
                    {d.consentement && d.date_consentement ? ` depuis le ${dateFr(d.date_consentement)}` : ""}</label>
                </Ligne>
              </Carte>
              <Carte titre="Attestations annuelles">
                {d.annees.length ? d.annees.map((a) => (
                  <div key={a} style={{ padding: "4px 0" }}><Link to={`/dons/donateurs/${d.id}/attestation/${a}`} style={s.lien}>Attestation {a}</Link></div>
                )) : <div style={s.note}>Aucun don validé pour l'instant.</div>}
              </Carte>
            </div>
            <Carte titre="Historique des dons">
              <Tableau vide="Aucun don." colonnes={["N°", "Date", "Nature", "Montant (FCFA)", "Affectation", "Statut"]}
                lignes={d.dons.map((x) => [<Link key="n" to={`/dons/${x.id}`} style={s.lien}>{x.numero}</Link>, dateFr(x.date), nature(x), fcfa(x.montant),
                  x.projet_code || x.programme_nom || "—", <Pastille key="s" niveau={TEINTE_STATUT[x.statut]}>{STATUTS[x.statut]}</Pastille>])} />
            </Carte>
          </div>
        )}
      </Etat>
    </div>
  );
}
