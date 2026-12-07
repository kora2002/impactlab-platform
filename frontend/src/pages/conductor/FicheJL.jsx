import { Link, useNavigate, useParams } from "react-router-dom";
import { CartesianGrid, Line, LineChart, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { Barre, BarreEmpilee, Carte, Etat, Ligne, Pastille, TableJP } from "./ui";
import { BLEU_BARRE, dateFr, ouiNon, pct, s, texte, useDonnees } from "./outils";

// Fiche individuelle d'un Jeune Leader (section 6.1 et maquette de l'annexe C du cahier des charges).
export default function FicheJL() {
  const { id } = useParams();
  const ressource = useDonnees(`conductor/jl/${id}/`);
  return <Etat ressource={ressource}>{(fiche) => <Fiche f={fiche} />}</Etat>;
}

const points = (ecart) => (ecart === null ? "" : `${ecart >= 0 ? "+" : "−"}${Math.abs(ecart * 100).toFixed(1).replace(".", ",")} pts`);

function Fiche({ f }) {
  const navigate = useNavigate();
  const liste = useDonnees("conductor/jl/", { round: f.round });
  const { identite, formation, activite, resultats: r, comparaison, profil } = f;
  const autres = (liste.data || []).filter((jl) => jl.id !== f.id);
  const part = (nombre) => (profil.inscrits ? nombre / profil.inscrits : 0);

  return (
    <div>
      <div className="no-print" style={{ marginBottom: "10px" }}>
        <Link to={`/conductor?onglet=jl&round=${encodeURIComponent(f.round)}`} style={s.lien}>← Classement des Jeunes Leaders</Link>
      </div>

      <div style={s.bandeau}>
        <div>
          <div style={{ fontWeight: "700", fontSize: "16px" }}>FICHE JEUNE LEADER · {f.round}</div>
          <div style={{ fontSize: "12px", opacity: 0.85 }}>Relevé du {dateFr(f.date_ref)}</div>
        </div>
        <div style={{ display: "flex", gap: "10px", alignItems: "center" }}>
          <select value={f.id} onChange={(e) => navigate(`/conductor/jl/${e.target.value}`)}
            aria-label="Choisir un Jeune Leader" style={{ ...s.champ, minWidth: "240px" }}>
            <option value={f.id}>{identite.nom}</option>
            {autres.map((jl) => <option key={jl.id} value={jl.id}>{jl.nom}</option>)}
          </select>
          <button onClick={() => window.print()} style={s.btnSecondaire} className="no-print">Imprimer / PDF</button>
        </div>
      </div>

      <div style={s.grille(3)}>
        <Carte titre="Identité">
          <Ligne libelle="Nom">{identite.nom}</Ligne>
          <Ligne libelle="Statut">{texte(identite.statut)}</Ligne>
          {identite.email !== null && <Ligne libelle="E-mail">{texte(identite.email)}</Ligne>}
          <Ligne libelle="Genre · PDH">{texte(identite.genre)} · {ouiNon(identite.pdh)}</Ligne>
          <Ligne libelle="Organisation hôte">{texte(identite.organisation_hote)}</Ligne>
          <Ligne libelle="Classes">{identite.classes.join(", ") || "—"}</Ligne>
          <Ligne libelle="Cohortes">{identite.cohortes.join(", ") || "—"}</Ligne>
          <Ligne libelle="Code de conduite · Protection · Contrat">
            {ouiNon(identite.code_conduite)} · {ouiNon(identite.protection_enfant)} · {ouiNon(identite.contrat_jl)}
          </Ligne>
        </Carte>

        <Carte titre="Activité Conductor">
          <Ligne libelle="Dernière utilisation">{dateFr(activite.derniere_utilisation)}</Ligne>
          <Ligne libelle="Dernière connexion">{dateFr(activite.derniere_connexion)}</Ligne>
          <Ligne libelle="Jours écoulés">
            {activite.couleur
              ? <Pastille niveau={activite.couleur}>{activite.jours === null ? "Jamais connecté" : `${activite.jours} jours`}</Pastille>
              : "—"}
          </Ligne>
          <Ligne libelle="État dans Conductor">{texte(activite.libelle)}</Ligne>
        </Carte>

        <Carte titre="Formation du JL">
          <div style={{ fontSize: "24px", fontWeight: "700", color: "#1F75BE" }}>{pct(formation.formation)}</div>
          <div style={{ margin: "8px 0" }}><Barre taux={formation.formation} hauteur={14} /></div>
          <Ligne libelle="Modules terminés / prévus">
            {formation.modules_total ? `${formation.modules_faits ?? 0} / ${formation.modules_total}` : "—"}
          </Ligne>
          <Ligne libelle="En cours · non commencés">{texte(formation.nb_en_cours)} · {texte(formation.nb_non_commences)}</Ligne>
          {formation.formation !== null && formation.formation < 0.5 && (
            <div style={{ marginTop: "8px" }}><Pastille niveau="orange">Moins de 50 % des modules</Pastille></div>
          )}
        </Carte>
      </div>

      <div style={s.grille(5)}>
        <Chiffre titre="JP inscrits" valeur={r.inscrits}
          note={`${r.enregistres} enregistrés · rapport JL : ${texte(r.nb_jp_rapport)}`} />
        <Chiffre titre="Achèvement" valeur={pct(r.taux_achevement)}
          note={`${points(comparaison.ecart_achevement)} par rapport à la moyenne des JL`} />
        <Chiffre titre="Présence moyenne" valeur={pct(r.presence_moyenne)}
          note={`${points(comparaison.ecart_presence)} par rapport à la moyenne des JL`} />
        <Chiffre titre="Abandons" valeur={r.abandons} />
        <Chiffre titre="Rang" valeur={r.rang ?? "—"} note={`sur ${comparaison.nb_classes} JL classés par achèvement`} />
      </div>

      <div style={s.grille(2)}>
        <Carte titre="Statut et profil de ses JP">
          <BarreEmpilee segments={[
            { libelle: "Terminés",     valeur: r.termines,     couleur: "#1E6B34" },
            { libelle: "En cours",     valeur: r.en_cours,     couleur: "#E0A030" },
            { libelle: "Non démarrés", valeur: r.non_demarres, couleur: "#A3261B" },
            { libelle: "Abandons",     valeur: r.abandons,     couleur: "#A1A1AA" },
          ]} />
          <div style={{ marginTop: "12px" }}>
            {[["Femmes", profil.femmes], ["PDH", profil.pdh], ["Rural", profil.rural], ["Réfugiés", profil.refugies],
              ...Object.entries(profil.tranches).map(([tranche, nombre]) => [`${tranche} ans`, nombre])].map(([libelle, nombre]) => (
              <div key={libelle} style={styles.ligneBarre}>
                <span>{libelle}</span><Barre taux={part(nombre)} /><strong style={{ textAlign: "right" }}>{nombre}</strong>
              </div>
            ))}
          </div>
        </Carte>

        <Carte titre="Présence par semaine">
          {f.presence_semaine.length === 0
            ? <div style={s.note}>Présence quotidienne non importée pour ce JL.</div>
            : (
              <div style={{ height: "230px" }}>
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={f.presence_semaine} margin={{ top: 10, right: 20, bottom: 0, left: 0 }}>
                    <CartesianGrid stroke="#E4E4E7" />
                    <XAxis dataKey="semaine" fontSize={11} />
                    <YAxis domain={[0, 1]} fontSize={11} tickFormatter={(v) => pct(v, 0)} />
                    <Tooltip formatter={(v) => [pct(v), "Présence"]} />
                    <ReferenceLine y={0.7} stroke="#A3261B" strokeDasharray="4 4" label={{ value: "70 %", fontSize: 11, fill: "#A3261B" }} />
                    <Line type="monotone" dataKey="taux" stroke={BLEU_BARRE} strokeWidth={2} dot={{ r: 3 }} isAnimationActive={false} />
                  </LineChart>
                </ResponsiveContainer>
              </div>
            )}
        </Carte>
      </div>

      <div style={s.grille(2)}>
        <Carte titre="Qualité des saisies">
          <Ligne libelle="Fiches en doublon potentiel rattachées à ce JL">{f.doublons}</Ligne>
          {f.anomalies.length === 0 && <div style={{ ...s.note, marginTop: "8px" }}>Aucun jour signalé.</div>}
          {f.anomalies.map((a, i) => (
            <div key={i} style={{ fontSize: "13px", padding: "4px 0" }}>
              {dateFr(a.date)} · {a.type}{a.classe ? ` · ${a.classe}` : ""}
            </div>
          ))}
        </Carte>
        <Carte titre="Alertes du JL">
          {f.alertes.length === 0 && <div style={s.note}>Aucune alerte.</div>}
          {f.alertes.map((a, i) => (
            <div key={i} style={{ fontSize: "13px", padding: "4px 0" }}>
              <Pastille niveau={a.niveau}>{a.type}</Pastille> {a.detail}
            </div>
          ))}
        </Carte>
      </div>

      <Carte titre={`Liste de ses ${f.jps.length} JP — triée par présence croissante, les JP à risque en premier`}>
        <div style={{ overflowX: "auto" }}><TableJP jps={f.jps} /></div>
      </Carte>
    </div>
  );
}

function Chiffre({ titre, valeur, note }) {
  return (
    <div style={{ ...s.carte, padding: "1rem", textAlign: "center" }}>
      <div style={{ fontSize: "12px", color: "#71717A", fontWeight: "600" }}>{titre}</div>
      <div style={{ fontSize: "24px", fontWeight: "700", color: "#1F75BE", margin: "4px 0" }}>{valeur}</div>
      {note && <div style={{ fontSize: "11px", color: "#71717A" }}>{note}</div>}
    </div>
  );
}

const styles = {
  ligneBarre: { display: "grid", gridTemplateColumns: "90px 1fr 40px", alignItems: "center", gap: "8px", fontSize: "12px", color: "#71717A", marginTop: "6px" },
};
