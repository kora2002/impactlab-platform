import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import api from "../../services/api";
import { Carte, Etat, Ligne, Pastille } from "../conductor/ui";
import { TEINTES, dateFr, s, texte, useDonnees } from "../conductor/outils";
import { btnLigne, messageErreur } from "../planification/outils";
import { CHOIX, PRESENCES, RESULTATS, STATUTS_ACTION, STATUTS_REUNION, TYPES_RESOLUTION } from "./outils";

const TEINTE_CHOIX = { pour: TEINTES.vert, contre: TEINTES.rouge, abstention: TEINTES[""] };

// La séance d'un organe (M02 et M03) : présences, procurations, quorum, résolutions, votes, actions de suivi.
// Une fois la réunion clôturée, la page n'affiche plus que du texte : imprimée, c'est le procès-verbal.
export default function Reunion() {
  const { id } = useParams();
  const ressource = useDonnees(`gouvernance/reunions/${id}/`);
  const [erreur, setErreur] = useState("");

  // Toute modification passe par ici : on envoie, puis on recharge la séance recalculée par le serveur.
  const envoyer = (requete) => {
    setErreur("");
    requete.then(ressource.recharger).catch((err) => setErreur(messageErreur(err)));
  };
  return <Etat ressource={ressource}>{(seance) => <Seance r={seance} erreur={erreur} envoyer={envoyer} />}</Etat>;
}

function Seance({ r, erreur, envoyer }) {
  const url = `gouvernance/reunions/${r.id}/`;
  const cloturee = r.statut === "tenue";
  const quorum = r.presences;
  const modifier = (champ) => (valeur) => envoyer(api.patch(url, { [champ]: valeur }));
  const changerStatut = (statut) => {
    const message = "Clôturer la réunion ? Les présences, les votes et les résolutions ne pourront plus être modifiés.";
    if (statut !== "tenue" || window.confirm(message)) envoyer(api.patch(url, { statut }));
  };

  return (
    <div>
      <div className="no-print" style={{ marginBottom: "10px" }}>
        <Link to="/gouvernance?onglet=reunions" style={s.lien}>← Réunions</Link>
      </div>

      <div style={s.bandeau}>
        <div>
          <div style={{ fontWeight: "700", fontSize: "16px" }}>
            {cloturee ? "PROCÈS-VERBAL" : "SÉANCE"} · {r.organe_nom}
          </div>
          <div style={{ fontSize: "12px", opacity: 0.85 }}>
            Réunion {r.type_libelle.toLowerCase()} du {dateFr(r.date)}{r.lieu ? ` · ${r.lieu}` : ""}
          </div>
        </div>
        <div className="no-print" style={{ display: "flex", gap: "10px", alignItems: "center" }}>
          <select value={r.statut} aria-label="Statut de la réunion" onChange={(e) => changerStatut(e.target.value)} style={s.champ}>
            {Object.entries(STATUTS_REUNION).map(([code, libelle]) => <option key={code} value={code}>{libelle}</option>)}
          </select>
          <button onClick={() => window.print()} style={s.btnSecondaire}>Imprimer le PV</button>
        </div>
      </div>
      {erreur && <div style={s.erreur}>{erreur}</div>}

      <div style={s.grille(2)}>
        <Carte titre="Séance">
          <Ligne libelle="Président de séance">
            <Texte key={r.president_seance} valeur={r.president_seance} verrouille={cloturee} libelle="Président de séance" onSauve={modifier("president_seance")} />
          </Ligne>
          <Ligne libelle="Secrétaire de séance">
            <Texte key={r.secretaire_seance} valeur={r.secretaire_seance} verrouille={cloturee} libelle="Secrétaire de séance" onSauve={modifier("secretaire_seance")} />
          </Ligne>
          <div style={{ ...s.titreCarte, marginTop: "12px" }}>Ordre du jour</div>
          <Texte key={r.ordre_du_jour} valeur={r.ordre_du_jour} verrouille={cloturee} libelle="Ordre du jour" lignes={5} onSauve={modifier("ordre_du_jour")} />
        </Carte>

        <Carte titre="Quorum">
          <Pastille niveau={quorum.quorum_atteint ? "vert" : "rouge"}>
            {quorum.quorum_atteint ? "Quorum atteint" : "Quorum non atteint : les votes sont bloqués"}
          </Pastille>
          <div style={{ fontSize: "24px", fontWeight: "700", color: "#1F75BE", margin: "10px 0 4px" }}>
            {quorum.voix} voix sur {quorum.membres} membres
          </div>
          <div style={s.note}>Il en faut {quorum.voix_requises} pour délibérer.</div>
          <div style={{ marginTop: "10px" }}>
            <Ligne libelle="Présents">{quorum.presents}</Ligne>
            <Ligne libelle="Représentés par un présent">{quorum.representes}</Ligne>
            <Ligne libelle="Excusés">{quorum.excuses}</Ligne>
            <Ligne libelle="Voix par personne, la sienne comprise">{r.pouvoirs_max}</Ligne>
          </div>
        </Carte>
      </div>

      <Carte titre="Présences et procurations" style={{ marginBottom: "1rem" }}>
        {r.participations.length === 0
          ? <div style={s.note}>Aucun mandataire n'était enregistré pour cet organe à la création de la réunion.</div>
          : <Presences r={r} cloturee={cloturee} envoyer={envoyer} />}
      </Carte>

      <Carte titre={`Résolutions (${r.resolutions.length})`} style={{ marginBottom: "1rem" }}>
        {r.resolutions.length === 0 && <div style={s.note}>Aucune résolution pour l'instant.</div>}
        {r.resolutions.map((resolution) => (
          <Resolution key={resolution.id} resolution={resolution} r={r} cloturee={cloturee} envoyer={envoyer} />
        ))}
        {!cloturee && <NouvelleResolution reunion={r.id} envoyer={envoyer} />}
      </Carte>

      <Carte titre="Notes de séance">
        <Texte key={r.proces_verbal} valeur={r.proces_verbal} verrouille={cloturee} libelle="Notes de séance" lignes={6} onSauve={modifier("proces_verbal")} />
      </Carte>
    </div>
  );
}

function Presences({ r, cloturee, envoyer }) {
  const presents = r.participations.filter((p) => p.presence === "present");
  const pointer = (p, corps) => envoyer(api.patch(`gouvernance/participations/${p.id}/`, corps));
  const procurations = r.pouvoirs_max > 1;

  return (
    <table style={s.table}>
      <thead>
        <tr>
          {["Membre", "Présence", ...(procurations ? ["Donne pouvoir à"] : []), "Voix"].map((c) => <th key={c} style={s.th}>{c}</th>)}
        </tr>
      </thead>
      <tbody>
        {r.participations.map((p) => (
          <tr key={p.id}>
            <td style={s.td}>
              <strong>{p.personne}</strong>{p.est_president && <> <Pastille niveau="vert">Président</Pastille></>}
              {p.fonction && <div style={s.note}>{p.fonction}</div>}
            </td>
            <td style={s.td}>
              {cloturee ? PRESENCES[p.presence] : (
                <select value={p.presence === "represente" ? "" : p.presence} aria-label={`Présence de ${p.personne}`}
                  onChange={(e) => pointer(p, { presence: e.target.value })} style={{ ...s.champ, padding: "4px 6px" }}>
                  {p.presence === "represente" && <option value="">Représenté</option>}
                  {["non_pointe", "present", "excuse", "absent"].map((code) => <option key={code} value={code}>{PRESENCES[code]}</option>)}
                </select>
              )}
            </td>
            {procurations && (
              <td style={s.td}>
                {cloturee ? texte(p.represente_par_nom) : (
                  <select value={p.represente_par || ""} aria-label={`Pouvoir de ${p.personne}`} disabled={p.presence === "present"}
                    onChange={(e) => pointer(p, e.target.value
                      ? { presence: "represente", represente_par: Number(e.target.value) }
                      : { presence: "non_pointe" })}
                    style={{ ...s.champ, padding: "4px 6px" }}>
                    <option value="">—</option>
                    {presents.filter((m) => m.id !== p.id).map((m) => <option key={m.id} value={m.id}>{m.personne}</option>)}
                    {p.represente_par && !presents.some((m) => m.id === p.represente_par) && (
                      <option value={p.represente_par}>{p.represente_par_nom} (plus présent)</option>
                    )}
                  </select>
                )}
              </td>
            )}
            <td style={s.td}>
              {p.a_une_voix
                ? (p.pouvoirs_portes ? `1 + ${p.pouvoirs_portes} pouvoir(s)` : "1")
                : p.presence === "represente" ? <Pastille niveau="orange">Pouvoir sans mandataire présent</Pastille> : "—"}
            </td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

function Resolution({ resolution, r, cloturee, envoyer }) {
  const [niveau, libelle] = RESULTATS[resolution.statut];
  const votants = r.participations.filter((p) => p.a_une_voix);
  const url = `gouvernance/resolutions/${resolution.id}/`;
  // recliquer sur son choix le retire
  const voter = (p, choix) => envoyer(api.post(`${url}votes/`, {
    participation: p.id, choix: resolution.votes[p.id] === choix ? "" : choix,
  }));

  return (
    <div style={{ borderBottom: "1px solid #E4E4E7", padding: "12px 0" }}>
      <div style={{ display: "flex", justifyContent: "space-between", gap: "10px", flexWrap: "wrap", alignItems: "center" }}>
        <div style={{ fontSize: "14px" }}>
          <strong>{resolution.numero}</strong> · {resolution.libelle} <span style={s.note}>({resolution.type_libelle})</span>
        </div>
        <div>
          <Pastille niveau={niveau}>{libelle}</Pastille>{" "}
          <span style={{ fontSize: "13px" }}>{resolution.pour} pour · {resolution.contre} contre · {resolution.abstention} abstention(s)</span>
          {!cloturee && (
            <button className="no-print" style={btnLigne}
              onClick={() => window.confirm(`Supprimer la résolution ${resolution.numero} ?`) && envoyer(api.delete(url))}>
              Supprimer
            </button>
          )}
        </div>
      </div>
      {resolution.departage && (
        <div style={{ ...s.note, marginTop: "4px" }}>Égalité des voix : la voix prépondérante du président a départagé.</div>
      )}

      <div style={{ margin: "8px 0" }}>
        <Texte key={resolution.texte} valeur={resolution.texte} verrouille={cloturee} libelle={`Texte de la résolution ${resolution.numero}`}
          lignes={2} onSauve={(valeur) => envoyer(api.patch(url, { texte: valeur }))} />
      </div>

      {cloturee ? (
        <div style={{ fontSize: "13px" }}>
          {Object.entries(CHOIX).map(([code, nom]) => (
            <div key={code}>
              {nom} : {r.participations.filter((p) => resolution.votes[p.id] === code).map((p) => p.personne).join(", ") || "—"}
            </div>
          ))}
        </div>
      ) : (
        <div className="no-print" style={{ display: "flex", flexWrap: "wrap", gap: "6px 18px" }}>
          {votants.map((p) => (
            <span key={p.id} style={{ fontSize: "13px" }}>
              {p.personne}
              {Object.entries(CHOIX).map(([code, nom]) => {
                const choisi = resolution.votes[p.id] === code;
                return (
                  <button key={code} disabled={!r.presences.quorum_atteint} aria-pressed={choisi}
                    aria-label={`${nom} — ${p.personne} — ${resolution.numero}`} onClick={() => voter(p, code)}
                    style={{ ...btnLigne, ...(choisi ? { ...TEINTE_CHOIX[code], borderColor: TEINTE_CHOIX[code].color } : {}) }}>
                    {nom}
                  </button>
                );
              })}
            </span>
          ))}
        </div>
      )}

      <Actions resolution={resolution} envoyer={envoyer} />
    </div>
  );
}

/** Actions de suivi d'une décision : elles vivent après la clôture de la réunion. */
function Actions({ resolution, envoyer }) {
  const [form, setForm] = useState({ libelle: "", responsable: "", echeance: "" });
  const ajouter = (e) => {
    e.preventDefault();
    envoyer(api.post("gouvernance/actions/", { ...form, echeance: form.echeance || null, resolution: resolution.id }));
    setForm({ libelle: "", responsable: "", echeance: "" });
  };
  const champ = (nom) => ({ value: form[nom], onChange: (e) => setForm({ ...form, [nom]: e.target.value }) });

  return (
    <div style={{ marginTop: "10px" }}>
      {resolution.actions.map((action) => (
        <div key={action.id} style={{ fontSize: "13px", padding: "3px 0" }}>
          → {action.libelle}{action.responsable ? ` — ${action.responsable}` : ""}
          {action.echeance && <> · {action.en_retard ? <Pastille niveau="rouge">En retard · {dateFr(action.echeance)}</Pastille> : dateFr(action.echeance)}</>}
          {" "}<Pastille niveau={action.statut === "realisee" ? "vert" : ""}>{STATUTS_ACTION[action.statut]}</Pastille>
        </div>
      ))}
      <form onSubmit={ajouter} className="no-print" style={{ display: "flex", gap: "8px", flexWrap: "wrap", marginTop: "6px" }}>
        <input required {...champ("libelle")} placeholder="Action de suivi" aria-label={`Action de suivi de ${resolution.numero}`} style={{ ...s.champ, minWidth: "240px", padding: "5px 8px" }} />
        <input {...champ("responsable")} placeholder="Responsable" aria-label="Responsable" style={{ ...s.champ, width: "150px", padding: "5px 8px" }} />
        <input type="date" {...champ("echeance")} aria-label="Échéance" style={{ ...s.champ, padding: "5px 8px" }} />
        <button type="submit" style={btnLigne}>Ajouter l'action</button>
      </form>
    </div>
  );
}

function NouvelleResolution({ reunion, envoyer }) {
  const [form, setForm] = useState({ type: "autre", libelle: "" });
  const creer = (e) => {
    e.preventDefault();
    envoyer(api.post("gouvernance/resolutions/", { ...form, reunion }));
    setForm({ type: "autre", libelle: "" });
  };
  return (
    <form onSubmit={creer} className="no-print" style={{ display: "flex", gap: "10px", flexWrap: "wrap", marginTop: "12px" }}>
      <select value={form.type} aria-label="Type de résolution" onChange={(e) => setForm({ ...form, type: e.target.value })} style={s.champ}>
        {Object.entries(TYPES_RESOLUTION).map(([code, libelle]) => <option key={code} value={code}>{libelle}</option>)}
      </select>
      <input required value={form.libelle} placeholder="Objet de la résolution" aria-label="Objet de la résolution"
        onChange={(e) => setForm({ ...form, libelle: e.target.value })} style={{ ...s.champ, minWidth: "320px" }} />
      <button type="submit" style={s.btnPrimaire}>Ajouter la résolution</button>
    </form>
  );
}

/** Champ de la séance : texte seul une fois la réunion clôturée, sinon saisie enregistrée en quittant le champ. */
function Texte({ valeur, verrouille, onSauve, libelle, lignes }) {
  if (verrouille) return <div style={{ whiteSpace: "pre-wrap", fontSize: "13px", fontWeight: "400", textAlign: "left" }}>{texte(valeur)}</div>;
  const props = {
    defaultValue: valeur, "aria-label": libelle, placeholder: libelle,
    style: { ...s.champ, width: "100%", padding: "6px 8px", fontFamily: "inherit" },
    onBlur: (e) => { if (e.target.value !== valeur) onSauve(e.target.value); },
  };
  return lignes ? <textarea rows={lignes} {...props} /> : <input {...props} />;
}
