import { useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import api from "../../services/api";
import { Carte, Etat, Ligne, Pastille } from "../conductor/ui";
import { dateFr, s, telecharger, texte, useDonnees } from "../conductor/outils";
import { Saisie } from "../planification/Mab";
import { btnLigne, fcfa } from "../planification/outils";
import { aujourdHui, formLigne } from "../projets/outils";
import { Choix, Tableau } from "../projets/ui";
import { corpsMultipart, MULTIPART } from "../ethique/outils";
import { STATUTS_MISSION, frais, useEnvoi } from "./outils";

const Statut = ({ m }) => <Pastille niveau={STATUTS_MISSION[m.statut][1]}>{m.statut_libelle}</Pastille>;

// ─── Onglet Missions (M19-06) : demande au barème, missions en cours, barème ──────────────────────────
// L'approbation, l'avance, le rapport et la régularisation restent sur /finances/missions (comptabilité).

export function Missions({ secretariat }) {
  const missions = useDonnees("logistique/missions/");
  const bareme = useDonnees("logistique/bareme/");
  return (
    <div style={{ display: "grid", gap: "1rem" }}>
      <DemandeMission bareme={bareme.data || []} />
      <Carte titre={secretariat ? "Missions" : "Mes missions"}>
        <Etat ressource={missions}>
          {(liste) => {
            const jour = aujourdHui();
            const enMission = liste.filter((m) => ["approuvee", "avance", "justifiee"].includes(m.statut) && m.debut <= jour && jour <= m.fin);
            return (
              <>
                {secretariat && enMission.length > 0 && <div style={s.succes}>En mission aujourd'hui : {enMission.map((m) => `${m.missionnaire_nom} (${m.destination}, retour le ${dateFr(m.fin)})`).join(" ; ")}.</div>}
                <Tableau vide="Aucune mission." colonnes={["Ordre de mission", "Missionnaire", "Destination", "Dates", "Frais au barème", "Avance", "Statut", "Visa d'accueil"]}
                  lignes={liste.map((m) => [<Link key="r" to={`/logistique/missions/${m.id}`} style={s.lien}>{m.reference}</Link>, m.missionnaire_nom, m.destination,
                    `${dateFr(m.debut)} au ${dateFr(m.fin)}`, m.frais ? fcfa(m.frais.total) : "—", fcfa(m.avance), <Statut key="s" m={m} />,
                    m.frais?.visa_nom ? <Pastille key="v" niveau="vert">Visé le {dateFr(m.frais.visa_date)}</Pastille> : "—"])} />
              </>
            );
          }}
        </Etat>
      </Carte>
      <Bareme ressource={bareme} secretariat={secretariat} />
    </div>
  );
}

const DEMANDE = { destination: "", objet: "", debut: aujourdHui(), fin: aujourdHui(), projet: "", ligne: "", bareme: "",
  transport: "0", autres_frais: "0", structure_accueil: "", avance: "" };

function DemandeMission({ bareme }) {
  const navigate = useNavigate();
  const projets = useDonnees("decaissements/projets/");
  const [form, setForm] = useState(DEMANDE);
  const [erreur, envoyer] = useEnvoi();
  const changer = (cle) => (e) => setForm({ ...form, [cle]: e.target ? e.target.value : e });
  const calcul = frais(form.debut, form.fin, bareme.find((b) => String(b.id) === String(form.bareme)), form.transport, form.autres_frais);
  const lignes = (projets.data || []).find((p) => String(p.id) === String(form.projet))?.lignes || [];
  const demander = (e) => {
    e.preventDefault();
    const { avance, ...reste } = form;
    envoyer(api.post("logistique/missions/", avance === "" ? reste : form)).then((r) => r && navigate(`/logistique/missions/${r.data.id}`));
  };
  return (
    <Carte titre="Demander une mission">
      {erreur && <div style={s.erreur}>{erreur}</div>}
      <form onSubmit={demander} style={{ display: "grid", gap: "10px" }}>
        <div style={formLigne}>
          <label>Destination<br /><input required maxLength={200} value={form.destination} onChange={changer("destination")} style={s.champ} placeholder="Korhogo" /></label>
          <label>Objet<br /><input required maxLength={255} value={form.objet} onChange={changer("objet")} style={{ ...s.champ, minWidth: "260px" }} /></label>
          <label>Départ<br /><input type="date" required value={form.debut} onChange={changer("debut")} style={s.champ} /></label>
          <label>Retour<br /><input type="date" required min={form.debut} value={form.fin} onChange={changer("fin")} style={s.champ} /></label>
          <label>Structure d'accueil<br /><input maxLength={200} value={form.structure_accueil} onChange={changer("structure_accueil")} style={s.champ} /></label>
        </div>
        <div style={formLigne}>
          <label>Projet<br /><Choix valeur={form.projet} vide="Choisir…" libelle="Projet" options={(projets.data || []).map((p) => [p.id, p.libelle])}
            onChange={(projet) => setForm({ ...form, projet, ligne: "" })} /></label>
          <label>Ligne budgétaire<br /><Choix valeur={form.ligne} vide="Choisir…" libelle="Ligne budgétaire" options={lignes.map((l) => [l.id, l.libelle])} onChange={changer("ligne")} /></label>
          <label>Zone du barème<br /><Choix valeur={form.bareme} vide="Choisir…" libelle="Zone du barème" options={bareme.map((b) => [b.id, b.zone])} onChange={changer("bareme")} /></label>
          <label>Transport (FCFA)<br /><input type="number" min="0" required value={form.transport} onChange={changer("transport")} style={{ ...s.champ, width: "120px" }} /></label>
          <label>Autres frais (FCFA)<br /><input type="number" min="0" required value={form.autres_frais} onChange={changer("autres_frais")} style={{ ...s.champ, width: "120px" }} /></label>
          <label>Avance demandée<br /><input type="number" min="0" max={calcul?.total} value={form.avance} onChange={changer("avance")} style={{ ...s.champ, width: "130px" }}
            placeholder={calcul ? fcfa(calcul.total) : "Au barème"} /></label>
        </div>
        <div style={{ display: "flex", gap: "12px", alignItems: "center", flexWrap: "wrap" }}>
          <button type="submit" style={s.btnPrimaire}>Soumettre à la Direction</button>
          <span style={{ fontSize: "13.5px" }}>{calcul ? <>Frais au barème : {calcul.jours} jour(s), {calcul.nuits} nuit(s), <strong>{fcfa(calcul.total)} FCFA</strong></> : "Choisissez la zone et les dates pour voir les frais au barème."}</span>
        </div>
      </form>
      <div style={{ ...s.note, marginTop: "8px" }}>L'avance vaut les frais au barème, sauf si vous demandez moins. La Direction approuve, puis les Finances versent l'avance.</div>
    </Carte>
  );
}

const ZONE = { zone: "", indemnite_jour: "", hebergement_nuit: "" };

function Bareme({ ressource, secretariat }) {
  const [form, setForm] = useState(ZONE);
  const [erreur, envoyer] = useEnvoi(ressource.recharger);
  const modifier = (b, champ) => (valeur) => envoyer(api.patch(`logistique/bareme/${b.id}/`, { [champ]: valeur || 0 }));
  return (
    <Carte titre="Barème des frais de mission">
      {erreur && <div style={s.erreur}>{erreur}</div>}
      <Etat ressource={ressource}>
        {(liste) => (
          <Tableau vide="Aucune zone : les Finances paramètrent le barème avant la première demande." colonnes={["Zone", "Indemnité par jour (FCFA)", "Hébergement par nuit (FCFA)", ""]}
            lignes={liste.map((b) => [b.zone,
              <Saisie key={`i${b.id}${b.indemnite_jour}`} valeur={b.indemnite_jour} afficher={fcfa} peutEcrire={secretariat} libelle={`Indemnité par jour, ${b.zone}`} onSauve={modifier(b, "indemnite_jour")} />,
              <Saisie key={`h${b.id}${b.hebergement_nuit}`} valeur={b.hebergement_nuit} afficher={fcfa} peutEcrire={secretariat} libelle={`Hébergement par nuit, ${b.zone}`} onSauve={modifier(b, "hebergement_nuit")} />,
              secretariat ? <button key="x" type="button" style={btnLigne} onClick={() => envoyer(api.delete(`logistique/bareme/${b.id}/`))}>Supprimer</button> : ""])} />
        )}
      </Etat>
      {secretariat && (
        <form style={{ ...formLigne, marginTop: "10px" }} onSubmit={(e) => { e.preventDefault(); envoyer(api.post("logistique/bareme/", form)).then((r) => r && setForm(ZONE)); }}>
          <label>Zone<br /><input required maxLength={100} value={form.zone} onChange={(e) => setForm({ ...form, zone: e.target.value })} style={s.champ} placeholder="Intérieur du pays" /></label>
          <label>Indemnité par jour<br /><input type="number" min="0" required value={form.indemnite_jour} onChange={(e) => setForm({ ...form, indemnite_jour: e.target.value })} style={{ ...s.champ, width: "120px" }} /></label>
          <label>Hébergement par nuit<br /><input type="number" min="0" required value={form.hebergement_nuit} onChange={(e) => setForm({ ...form, hebergement_nuit: e.target.value })} style={{ ...s.champ, width: "120px" }} /></label>
          <button type="submit" style={s.btnSecondaire}>Ajouter la zone</button>
        </form>
      )}
      <div style={{ ...s.note, marginTop: "8px" }}>Indemnité : repas et faux frais, comptée du jour du départ au jour du retour inclus ; hébergement : une nuit de moins. Les taux sont copiés dans chaque mission à la demande : réviser le barème ne change pas les missions passées.</div>
    </Carte>
  );
}

// ─── Ordre de mission et visa de la structure d'accueil ──────────────────────

export default function FicheMission() {
  const { id } = useParams();
  const mission = useDonnees(`logistique/missions/${id}/`);
  const [erreur, envoyer] = useEnvoi(mission.recharger);
  return (
    <div>
      <p style={s.note} className="no-print"><Link to="/logistique?onglet=missions" style={s.lien}>Missions</Link></p>
      <Etat ressource={mission}>
        {(m) => {
          const f = m.frais;
          return (
            <>
              <div style={s.entete}>
                <div>
                  <h1 style={s.titre}>Ordre de mission {m.reference} <Statut m={m} /></h1>
                  <p style={s.sousTitre}>{m.missionnaire_nom} · {m.destination} · du {dateFr(m.debut)} au {dateFr(m.fin)} ({m.duree} jour(s))</p>
                </div>
                <div className="no-print" style={{ display: "flex", gap: "8px", flexWrap: "wrap" }}>
                  <Link to={`/finances/missions/${m.id}`} style={s.btnSecondaire}>Approbation, avance et régularisation</Link>
                  <button type="button" style={s.btnSecondaire} onClick={() => window.print()}>Imprimer / PDF</button>
                </div>
              </div>
              {m.statut === "soumise" && <div style={s.avertissement}>Projet d'ordre de mission : il vaut ordre une fois approuvé par la Direction.</div>}
              {m.statut === "rejetee" && <div style={s.erreur}>Mission rejetée : {m.motif_rejet}</div>}
              {erreur && <div style={s.erreur}>{erreur}</div>}
              <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(380px, 1fr))", gap: "1rem" }}>
                <Carte titre="Ordre de mission">
                  <Ligne libelle="Missionnaire">{m.missionnaire_nom}</Ligne>
                  <Ligne libelle="Fonction">{texte(m.fonction)}</Ligne>
                  <Ligne libelle="Destination">{m.destination}</Ligne>
                  <Ligne libelle="Objet">{m.objet}</Ligne>
                  <Ligne libelle="Période">du {dateFr(m.debut)} au {dateFr(m.fin)}</Ligne>
                  <Ligne libelle="Imputation">{m.projet_code} · ligne {m.ligne_code}</Ligne>
                  <Ligne libelle="Structure d'accueil">{texte(f?.structure_accueil)}</Ligne>
                  <Ligne libelle="Approuvé par">{texte(m.approuve_par_nom)}</Ligne>
                </Carte>
                <Carte titre={f ? `Frais au barème — ${f.zone}` : "Frais"}>
                  {f ? (
                    <>
                      <Ligne libelle={`Indemnités : ${f.jours} jour(s) × ${fcfa(f.indemnite_jour)}`}>{fcfa(f.indemnites)} FCFA</Ligne>
                      <Ligne libelle={`Hébergement : ${f.nuits} nuit(s) × ${fcfa(f.hebergement_nuit)}`}>{fcfa(f.hebergement)} FCFA</Ligne>
                      <Ligne libelle="Transport">{fcfa(f.transport)} FCFA</Ligne>
                      <Ligne libelle="Autres frais">{fcfa(f.autres_frais)} FCFA</Ligne>
                      <Ligne libelle="Total au barème"><strong>{fcfa(f.total)} FCFA</strong></Ligne>
                    </>
                  ) : <div style={s.note}>Mission saisie sans barème depuis la comptabilité.</div>}
                  <Ligne libelle="Avance demandée">{fcfa(m.avance)} FCFA{m.avance_le ? `, versée le ${dateFr(m.avance_le)}` : ""}</Ligne>
                  {m.depenses !== null && <Ligne libelle="Dépenses justifiées">{fcfa(m.depenses)} FCFA</Ligne>}
                </Carte>
              </div>
              {f && <Visa m={m} envoyer={envoyer} />}
              {m.rapport && <Carte titre="Rapport de mission" style={{ marginTop: "1rem" }}><p style={{ whiteSpace: "pre-line", fontSize: "13.5px" }}>{m.rapport}</p></Carte>}
            </>
          );
        }}
      </Etat>
    </div>
  );
}

function Visa({ m, envoyer }) {
  const f = m.frais;
  const [form, setForm] = useState({ structure_accueil: f.structure_accueil, visa_nom: f.visa_nom, visa_date: f.visa_date || "", visa_observations: f.visa_observations });
  const [fichier, setFichier] = useState(null);
  const ouvert = ["approuvee", "avance", "justifiee"].includes(m.statut);
  const changer = (cle) => (e) => setForm({ ...form, [cle]: e.target.value });
  const viser = (e) => {
    e.preventDefault();
    envoyer(api.post(`logistique/missions/${m.id}/visa/`, corpsMultipart(form, fichier ? [fichier] : [], "fichier"), MULTIPART));
  };
  return (
    <Carte titre="Visa de la structure d'accueil" style={{ marginTop: "1rem" }}>
      {f.visa_nom && (
        <>
          <Ligne libelle="Visé par">{f.visa_nom}, {f.structure_accueil}</Ligne>
          <Ligne libelle="Le">{dateFr(f.visa_date)}</Ligne>
          <Ligne libelle="Observations">{texte(f.visa_observations)}</Ligne>
          <Ligne libelle="Noté par">{texte(f.visa_par_nom)}</Ligne>
          {f.visa_fichier && <button type="button" className="no-print" style={{ ...btnLigne, marginTop: "8px" }} onClick={() => telecharger(`logistique/missions/${m.id}/visa/`, `visa-${m.reference}${f.visa_extension}`)}>Ouvrir l'ordre visé</button>}
        </>
      )}
      {!f.visa_nom && !ouvert && <div style={s.note}>Le visa se note une fois la mission approuvée, pendant la mission.</div>}
      {ouvert && (
        <form onSubmit={viser} className="no-print" style={{ ...formLigne, marginTop: "10px" }}>
          <label>Structure<br /><input required maxLength={200} value={form.structure_accueil} onChange={changer("structure_accueil")} style={s.champ} /></label>
          <label>Visé par<br /><input required maxLength={200} value={form.visa_nom} onChange={changer("visa_nom")} style={s.champ} placeholder="Nom et fonction" /></label>
          <label>Le<br /><input type="date" required min={m.debut} max={m.fin} value={form.visa_date} onChange={changer("visa_date")} style={s.champ} /></label>
          <label>Observations<br /><input value={form.visa_observations} onChange={changer("visa_observations")} style={{ ...s.champ, minWidth: "200px" }} /></label>
          <label>Ordre visé numérisé<br /><input type="file" accept=".pdf,.jpg,.jpeg,.png" onChange={(e) => setFichier(e.target.files[0] || null)} /></label>
          <button type="submit" style={s.btnSecondaire}>{f.visa_nom ? "Corriger le visa" : "Noter le visa"}</button>
        </form>
      )}
    </Carte>
  );
}
