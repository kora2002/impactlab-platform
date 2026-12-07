import { Link } from "react-router-dom";
import { Barre, BarreEmpilee, Carte, Etat, Ligne, Pastille } from "./ui";
import { BLEU_BARRE, TEINTES, dateFr, pct, s, useDonnees, valeurKpi } from "./outils";

const LIBELLES_ECART = { inscrits: "Inscrits", termines: "Terminés", abandons: "Abandons" };
const LIBELLES_QUALITE = {
  age_hors_tranche:    "Âge hors de la tranche 18-35",
  naissance_manquante: "Date de naissance manquante",
  genre_vide:          "Genre non renseigné",
  sans_jl:             "JP sans Jeune Leader reconnu",
};

export default function Synthese({ round }) {
  const ressource = useDonnees("conductor/synthese/", { round });
  return <Etat ressource={ressource}>{(d) => <Contenu d={d} />}</Etat>;
}

function Contenu({ d }) {
  const { jp, jl, controles } = d;
  if (jp.enregistres.total === 0 && jl.recrutes === 0) {
    return <div style={s.centre}>Aucune donnée importée pour {d.round || "ce Round"}. Passez par l'onglet Import.</div>;
  }
  const part = (nombre) => (jp.inscrits.total ? nombre / jp.inscrits.total : 0);

  return (
    <div>
      <div style={s.bandeau}>
        <div>
          <div style={{ fontWeight: "700", fontSize: "16px" }}>Synthèse — {d.round}</div>
          <div style={{ fontSize: "12px", opacity: 0.85 }}>Relevé du {dateFr(d.date_ref)}</div>
        </div>
        <button onClick={() => window.print()} style={s.btnSecondaire} className="no-print">Imprimer / PDF</button>
      </div>

      <div style={s.grille(4)}>
        {d.kpi.map((k) => <CarteKpi key={k.code} k={k} />)}
      </div>

      <div style={s.grille(2)}>
        <Carte titre="Avancement par cohorte">
          {d.cohortes.length === 0 && <div style={s.note}>Aucune cible saisie pour ce Round.</div>}
          {d.cohortes.map((c) => <Cohorte key={c.cohorte} c={c} />)}
        </Carte>

        <div>
          <Carte titre={`Statut des ${jp.inscrits.total} JP inscrits`} style={{ marginBottom: "1rem" }}>
            <BarreEmpilee segments={[
              { libelle: "Terminés",     valeur: jp.termines.total, couleur: "#1E6B34" },
              { libelle: "En cours",     valeur: jp.en_cours,       couleur: "#E0A030" },
              { libelle: "Non démarrés", valeur: jp.non_demarres,   couleur: "#A3261B" },
              { libelle: "Abandons",     valeur: jp.abandons,       couleur: "#A1A1AA" },
            ]} />
          </Carte>
          <Carte titre="Genre et inclusion">
            <Ligne libelle="Enregistrés (femmes / hommes)">{jp.enregistres.femmes} / {jp.enregistres.hommes}</Ligne>
            <Ligne libelle="Inscrits (femmes / hommes)">{jp.inscrits.femmes} / {jp.inscrits.hommes}</Ligne>
            <Ligne libelle="Terminés (femmes / hommes)">{jp.termines.femmes} / {jp.termines.hommes}</Ligne>
            <Ligne libelle="PDH (enregistrés / inscrits)">{jp.pdh} / {jp.pdh_inscrits}</Ligne>
            <Ligne libelle="Rural · déplacés · réfugiés (inscrits)">{jp.rural} · {jp.deplaces} · {jp.refugies}</Ligne>
            {Object.entries(jp.tranches).map(([tranche, nombre]) => (
              <div key={tranche} style={styles.ligneBarre}>
                <span>{tranche} ans</span><Barre taux={part(nombre)} /><strong style={{ textAlign: "right" }}>{nombre}</strong>
              </div>
            ))}
          </Carte>
        </div>
      </div>

      <div style={s.grille(3)}>
        <Carte titre={`Cycle de vie des ${jl.recrutes} Jeunes Leaders`}>
          {jl.par_statut.map((ligne) => (
            <div key={ligne.statut} style={styles.ligneBarre}>
              <span>{ligne.statut}</span>
              <Barre taux={jl.recrutes ? ligne.nb / jl.recrutes : 0} />
              <strong style={{ textAlign: "right" }}>{ligne.nb}</strong>
            </div>
          ))}
          <div style={{ ...s.note, marginTop: "8px" }}>
            {jl.deployees} femmes parmi les {jl.deployes} déployés · {jl.formation_complete} ont terminé leur formation
          </div>
        </Carte>

        <Carte titre="Motifs d'abandon">
          {jp.motifs_abandon.length === 0 && <div style={s.note}>Aucun abandon.</div>}
          {jp.motifs_abandon.map((ligne) => (
            <div key={ligne.motif} style={styles.ligneBarre}>
              <span>{ligne.motif}</span>
              <Barre taux={jp.abandons ? ligne.nb / jp.abandons : 0} couleur="#A1A1AA" />
              <strong style={{ textAlign: "right" }}>{ligne.nb}</strong>
            </div>
          ))}
        </Carte>

        <Carte titre="Qualité des saisies">
          <Ligne libelle="Jours sans présence saisie">{d.anomalies.presence_non_saisie}</Ligne>
          <Ligne libelle="Jours à plus de 3 modules">{d.anomalies.plus_3_modules}</Ligne>
          <Ligne libelle="JL concernés">{d.anomalies.jl_concernes}</Ligne>
          <Ligne libelle="Groupes de doublons non traités">{d.doublons.groupes} ({d.doublons.fiches} fiches)</Ligne>
        </Carte>
      </div>

      <Carte titre="Contrôles de l'import">
        {controles.ecarts_conductor.length === 0
          ? <div style={{ ...s.note, marginBottom: "10px" }}>Résumé de la présence non importé : pas de comparaison avec les totaux de Conductor.</div>
          : (
            <table style={{ ...s.table, marginBottom: "12px" }}>
              <thead>
                <tr>{["Total", "Calculé ici", "Affiché par Conductor", "Écart"].map((c) => <th key={c} style={s.th}>{c}</th>)}</tr>
              </thead>
              <tbody>
                {controles.ecarts_conductor.map((e) => (
                  <tr key={e.indicateur}>
                    <td style={s.td}>{LIBELLES_ECART[e.indicateur]}</td>
                    <td style={s.td}>{e.calcule}</td>
                    <td style={s.td}>{e.conductor}</td>
                    <td style={s.td}><Pastille niveau={e.ecart === 0 ? "vert" : "rouge"}>{e.ecart === 0 ? "Identique" : e.ecart}</Pastille></td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        {Object.entries(controles.qualite).map(([code, controle]) => (
          <div key={code} style={{ fontSize: "13px", padding: "5px 0", borderBottom: "1px solid #F4F4F5" }}>
            <Pastille niveau={controle.nb ? "orange" : "vert"}>{controle.nb}</Pastille>{" "}
            {LIBELLES_QUALITE[code]}
            {controle.nb > 0 && (
              <span style={s.note}>
                {" — "}
                {controle.exemples.map((fiche, i) => (
                  <span key={fiche.id}>{i > 0 && ", "}<Link to={`/conductor/jp/${fiche.id}`} style={s.lien}>{fiche.nom}</Link></span>
                ))}
                {controle.nb > controle.exemples.length && "…"}
              </span>
            )}
          </div>
        ))}
        <div style={{ ...s.note, marginTop: "8px" }}>{controles.tests_exclus} fiche(s) de test exclue(s) des calculs.</div>
      </Carte>
    </div>
  );
}

function CarteKpi({ k }) {
  const teinte = TEINTES[k.couleur];
  return (
    <div style={{ ...s.carte, padding: "1rem", background: k.couleur ? teinte.background : "#fff" }}>
      <div style={{ fontSize: "11px", fontWeight: "700", color: k.couleur ? teinte.color : "#71717A" }}>{k.code}</div>
      <div style={{ fontSize: "24px", fontWeight: "700", margin: "2px 0", color: k.couleur ? teinte.color : "#1F75BE" }}>{valeurKpi(k)}</div>
      <div style={{ fontSize: "13px", fontWeight: "600", color: "#3F3F46" }}>{k.libelle}</div>
      <div style={{ fontSize: "12px", color: "#71717A", marginTop: "4px" }}>
        Cible : {k.cible}{k.detail ? ` · ${k.detail}` : ""}
      </div>
    </div>
  );
}

function Cohorte({ c }) {
  const echelle = Math.max(c.cible, c.traites, 1);
  const lignes = [["Réalisé", c.traites, BLEU_BARRE], ["Attendu à ce jour", c.attendu, "#A1A1AA"], ["Cible", c.cible, "#E4E4E7"]];
  return (
    <div style={{ marginBottom: "1rem" }}>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: "8px", flexWrap: "wrap" }}>
        <span style={{ fontSize: "13px" }}>
          <strong>Cohorte {c.cohorte}</strong>{" "}
          <span style={s.note}>du {dateFr(c.date_debut)} au {dateFr(c.date_fin)}</span>
        </span>
        <Pastille niveau={c.couleur}>
          {c.ecart < 0 ? `En retard de ${-c.ecart}` : `En avance de ${c.ecart}`} · {pct(c.taux, 0)} de la cible
        </Pastille>
      </div>
      {lignes.map(([libelle, valeur, couleur]) => (
        <div key={libelle} style={styles.ligneBarre}>
          <span>{libelle}</span><Barre taux={valeur / echelle} couleur={couleur} /><strong style={{ textAlign: "right" }}>{valeur}</strong>
        </div>
      ))}
      <div style={s.note}>{c.femmes} femmes · {c.hommes} hommes</div>
    </div>
  );
}

const styles = {
  // libellé en proportion de la carte : en colonnes étroites, une largeur fixe poussait le chiffre hors de la carte
  ligneBarre: { display: "grid", gridTemplateColumns: "minmax(0, 42%) minmax(0, 1fr) 36px", alignItems: "center", gap: "8px", fontSize: "12px", color: "#71717A", marginTop: "6px" },
};
