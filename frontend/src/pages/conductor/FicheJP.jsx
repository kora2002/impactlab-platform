import { Link, useParams } from "react-router-dom";
import { Barre, Carte, Etat, Ligne, Pastille } from "./ui";
import { dateFr, ouiNon, pct, s, texte, useDonnees } from "./outils";

const NIVEAU_STATUT = { "Terminé": "vert", "En cours": "orange", "Non démarré": "rouge", "Abandon": "" };

// Fiche individuelle d'un Jeune Pair (section 6.2 du cahier des charges).
export default function FicheJP() {
  const { id } = useParams();
  const ressource = useDonnees(`conductor/jp/${id}/`);
  return <Etat ressource={ressource}>{(fiche) => <Fiche f={fiche} />}</Etat>;
}

function Fiche({ f }) {
  const { identite, parcours, presence } = f;
  const suivies = presence.seances.filter((seance) => seance.present).length;

  return (
    <div>
      <div className="no-print" style={{ marginBottom: "10px" }}>
        <Link to={`/conductor?onglet=jp&round=${encodeURIComponent(f.round)}`} style={s.lien}>← Jeunes Pairs</Link>
      </div>

      <div style={s.bandeau}>
        <div>
          <div style={{ fontWeight: "700", fontSize: "16px" }}>FICHE JEUNE PAIR · {identite.nom}</div>
          <div style={{ fontSize: "12px", opacity: 0.85 }}>{f.round} · relevé du {dateFr(f.date_ref)}</div>
        </div>
        <button onClick={() => window.print()} style={s.btnSecondaire} className="no-print">Imprimer / PDF</button>
      </div>

      <div style={s.grille(3)}>
        <Carte titre="Identité">
          <Ligne libelle="Genre">{texte(identite.genre)}</Ligne>
          <Ligne libelle="Âge">{texte(identite.age)}</Ligne>
          <Ligne libelle="Date de naissance">{dateFr(identite.date_naissance)}</Ligne>
          {identite.telephone !== null && <Ligne libelle="Téléphone">{texte(identite.telephone)}</Ligne>}
          {identite.email !== null && <Ligne libelle="E-mail">{texte(identite.email)}</Ligne>}
          <Ligne libelle="Consentement">{ouiNon(identite.consentement)}</Ligne>
          <Ligne libelle="PDH · déplacé · réfugié · rural">
            {ouiNon(identite.pdh)} · {ouiNon(identite.deplace)} · {ouiNon(identite.refugie)} · {ouiNon(identite.rural)}
          </Ligne>
          <Ligne libelle="Enfants">{texte(identite.nb_enfants)}</Ligne>
        </Carte>

        <Carte titre="Parcours">
          <Ligne libelle="Jeune Leader">
            {parcours.jl_id
              ? <Link to={`/conductor/jl/${parcours.jl_id}`} style={s.lien}>{parcours.jeune_leader}</Link>
              : texte(parcours.jeune_leader)}
          </Ligne>
          <Ligne libelle="Classe · cohorte">{texte(parcours.classe)} · {texte(parcours.cohorte)}</Ligne>
          <Ligne libelle="Organisation">{texte(parcours.organisation)}</Ligne>
          <Ligne libelle="Enregistré le">{dateFr(parcours.date_enregistrement)}</Ligne>
          <Ligne libelle="Statut"><Pastille niveau={NIVEAU_STATUT[parcours.statut]}>{parcours.statut}</Pastille></Ligne>
          <Ligne libelle="Statut dans Conductor">{texte(parcours.statut_conductor)}</Ligne>
          {parcours.motif_abandon && <Ligne libelle="Motif d'abandon">{parcours.motif_abandon}</Ligne>}
        </Carte>

        <Carte titre="Présence">
          <div style={{ fontSize: "24px", fontWeight: "700", color: "#1F3A5F" }}>{pct(presence.taux)}</div>
          <div style={{ margin: "10px 0" }}><Barre taux={presence.taux} repere={presence.seuil} hauteur={14} /></div>
          <div style={s.note}>Le trait rouge marque le seuil de {pct(presence.seuil, 0)}.</div>
          <div style={{ marginTop: "12px" }}>
            {f.alertes.length === 0 && <Pastille niveau="vert">Aucune alerte</Pastille>}
            {f.alertes.map((a) => (
              <div key={a.libelle} style={{ marginTop: "4px" }}><Pastille niveau={a.niveau}>{a.libelle}</Pastille></div>
            ))}
          </div>
        </Carte>
      </div>

      <div style={s.grille(2)}>
        <Carte titre={`Séances suivies : ${suivies} sur ${presence.seances.length}`}>
          {presence.seances.length === 0
            ? <div style={s.note}>Aucune séance : présence quotidienne non importée ou JP jamais venu.</div>
            : (
              <table style={s.table}>
                <thead>
                  <tr>{["Date", "Présent", "Module"].map((c) => <th key={c} style={s.th}>{c}</th>)}</tr>
                </thead>
                <tbody>
                  {presence.seances.map((seance, i) => (
                    <tr key={i}>
                      <td style={s.td}>{dateFr(seance.date)}</td>
                      <td style={s.td}><Pastille niveau={seance.present ? "vert" : "rouge"}>{ouiNon(seance.present)}</Pastille></td>
                      <td style={s.td}>{texte(seance.module)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
        </Carte>

        <Carte titre="Doublons potentiels">
          {f.doublons.length === 0
            ? <div style={s.note}>Aucun doublon.</div>
            : f.doublons.map((d, i) => (
              <div key={i} style={{ fontSize: "13px", padding: "6px 0", borderBottom: "1px solid #f5f5f5" }}>
                <Pastille niveau={d.probabilite >= 0.99 ? "rouge" : "orange"}>{pct(d.probabilite, 0)}</Pastille>{" "}
                <strong>{d.nom}</strong> — JL : {texte(d.jeune_leader)}, {texte(d.organisation)}, présence {pct(d.pct_presence, 0)}
                <div style={s.note}>Groupe {d.groupe} · {texte(d.type_correspondance)}</div>
              </div>
            ))}
        </Carte>
      </div>
    </div>
  );
}
