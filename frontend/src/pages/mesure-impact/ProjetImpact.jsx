import { useState } from "react";
import { Link, useParams, useSearchParams } from "react-router-dom";
import { CartesianGrid, Legend, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import api from "../../services/api";
import { useAuth } from "../../contexts/useAuth";
import { Onglets } from "../../components/ui/Onglets";
import { Carte, Etat } from "../conductor/ui";
import { dateFr, s, texte, useDonnees } from "../conductor/outils";
import { Saisie } from "../planification/Mab";
import { btnLigne, fcfa, messageErreur } from "../planification/outils";
import { formLigne, grilleChiffres } from "../projets/outils";
import { Choix, Chiffre, Tableau } from "../projets/ui";
import { AJUSTEMENTS, CRITERES, GROUPES, METHODES, MODALITES, ROLES_SAISIE, SCENARIOS, SOURCES, VAGUES, pourcent, ratio } from "./outils";
import { EtatEnquete, SaisieEnquete } from "./ui";

const ONGLETS = [
  { id: "suivi", libelle: "Suivi" }, { id: "cohorte", libelle: "Cohorte" },
  { id: "couts", libelle: "Coûts" }, { id: "sroi", libelle: "Carte d'impact et SROI" },
];
const COULEURS = ["#1F75BE", "#C2410C", "#15803D", "#7C3AED", "#A16207"];

// Mesure d'impact d'un projet (M26) : suivi des bénéficiaires, courbes de cohorte, coût complet, carte d'impact et SROI.
export default function ProjetImpact() {
  const { id } = useParams();
  const [params, setParams] = useSearchParams();
  const peutEcrire = ROLES_SAISIE.includes(useAuth().utilisateur?.role);
  const [critere, setCritere] = useState("");
  const synthese = useDonnees(`mesure-impact/projets/${id}/`, critere ? { critere } : undefined);
  const actif = ONGLETS.find((o) => o.id === params.get("onglet"))?.id || "suivi";
  return (
    <Etat ressource={synthese}>
      {(d) => (
        <div>
          <div style={s.entete}>
            <div>
              <Link to="/mesure-impact" style={s.lien}>← Impact et ROI</Link>
              <h1 style={s.titre}>{d.projet.code}</h1>
              <p style={s.sousTitre}>{d.projet.intitule} — {d.projet.programme}, du {dateFr(d.projet.date_debut)} au {dateFr(d.projet.date_fin)}</p>
            </div>
            <Link to={`/mesure-impact/projets/${id}/fiche`} style={s.btnSecondaire}>Fiche d'impact</Link>
          </div>
          <div style={{ marginBottom: "1rem" }}>
            <Onglets onglets={ONGLETS} actif={actif} onChange={(onglet) => setParams({ onglet })} label="Rubriques du projet" />
          </div>
          {actif === "suivi" && <Suivi d={d} projet={id} peutEcrire={peutEcrire} recharger={synthese.recharger} />}
          {actif === "cohorte" && <Cohorte d={d} critere={critere} setCritere={setCritere} />}
          {actif === "couts" && <Couts d={d} />}
          {actif === "sroi" && <Sroi d={d} projet={id} peutEcrire={peutEcrire} recharger={synthese.recharger} />}
        </div>
      )}
    </Etat>
  );
}

// ─── Suivi ────────────────────────────────────────────────────────────────────

function Suivi({ d, projet, peutEcrire, recharger }) {
  const suivis = useDonnees("mesure-impact/suivis/", { projet });
  const [cohorte, setCohorte] = useState("");
  const [message, setMessage] = useState("");
  const [erreur, setErreur] = useState("");
  const [ouverte, setOuverte] = useState(null);
  const toutRecharger = () => { suivis.recharger(); recharger(); };
  const envoyer = (requete) => requete.then((res) => { setErreur(""); toutRecharger(); return res; }).catch((err) => { setErreur(messageErreur(err)); });
  const programmer = () => envoyer(api.post(`mesure-impact/projets/${projet}/programmer/`, { cohorte })).then((res) => res && setMessage(
    `${res.data.suivis} bénéficiaire(s) suivi(s), ${res.data.comparaison} en comparaison, ${res.data.deja_suivis} déjà suivi(s), ${res.data.sans_date} sans date de sortie.`));
  return (
    <div style={{ display: "grid", gap: "1rem" }}>
      {erreur && <div style={s.erreur}>{erreur}</div>}
      {peutEcrire && (
        <Carte titre="Programmer le suivi d'une cohorte">
          <div style={formLigne}>
            <Choix valeur={cohorte} vide="Choisir une cohorte…" libelle="Cohorte du programme" options={d.cohortes.map((c) => [c.id, `${c.nom} (fin ${dateFr(c.date_fin)})`])} onChange={setCohorte} />
            <button type="button" style={s.btnPrimaire} disabled={!cohorte} onClick={programmer}>Programmer les enquêtes</button>
          </div>
          {message && <div style={{ ...s.succes, marginTop: "10px", marginBottom: 0 }}>{message}</div>}
          <div style={{ ...s.note, marginTop: "8px" }}>
            Inscriptions validées : groupe suivi ; rejetées : groupe de comparaison. Sortie : dernière sortie d'étape, sinon fin de la cohorte, sinon fin du projet. Enquêtes à la sortie (référence), puis à 12, 24 et 36 mois.
          </div>
        </Carte>
      )}
      <Carte titre={`Bénéficiaires suivis (${d.effectifs.suivi} suivis, ${d.effectifs.comparaison} en comparaison)`}>
        <Etat ressource={suivis}>
          {(liste) => (
            <Tableau vide="Aucun bénéficiaire suivi." colonnes={["Bénéficiaire", "Groupe", "Sortie", ...Object.values(VAGUES), ""]}
              lignes={liste.map((sv) => [sv.nom, GROUPES[sv.groupe],
                <Saisie key={`d${sv.date_sortie}`} type="date" valeur={sv.date_sortie} largeur={140} afficher={dateFr} peutEcrire={peutEcrire} libelle="Date de sortie"
                  onSauve={(v) => v && envoyer(api.patch(`mesure-impact/suivis/${sv.id}/`, { date_sortie: v }))} />,
                ...sv.enquetes.map((e) => (
                  <span key={e.id} style={{ whiteSpace: "nowrap" }}>
                    <EtatEnquete etat={e.etat} />
                    {peutEcrire && <button type="button" style={btnLigne} title={`Prévue le ${dateFr(e.date_prevue)}`} onClick={() => setOuverte({ ...e, nom: sv.nom })}>Saisir</button>}
                  </span>
                )),
                peutEcrire ? <button key="x" type="button" style={btnLigne} onClick={() => envoyer(api.delete(`mesure-impact/suivis/${sv.id}/`))}>Retirer</button> : ""])} />
          )}
        </Etat>
        <div style={{ ...s.note, marginTop: "8px" }}>Changer la date de sortie recale les enquêtes encore à faire. Survolez « Saisir » pour la date prévue.</div>
      </Carte>
      {ouverte && <SaisieEnquete enquete={ouverte} nom={ouverte.nom} onFermer={() => setOuverte(null)} onEnregistre={toutRecharger} />}
    </div>
  );
}

// ─── Cohorte ──────────────────────────────────────────────────────────────────

function Cohorte({ d, critere, setCritere }) {
  const series = Object.entries(d.courbes);
  const points = Object.keys(VAGUES).map((v) => Object.fromEntries([["vague", VAGUES[v]],
    ...series.map(([cle, pts]) => [cle, pts.find((p) => p.vague === Number(v))?.taux_emploi ?? null])]));
  return (
    <div style={{ display: "grid", gap: "1rem" }}>
      <Carte titre="Taux de réponse par vague">
        <Tableau vide="—" colonnes={["Vague", "Échues", "Répondues", "Taux de réponse", "Attrition"]}
          lignes={d.taux.map((t) => [VAGUES[t.vague], t.echues, t.repondues, pourcent(t.taux_reponse), pourcent(t.attrition)])} />
      </Carte>
      <Carte titre="Évolution du groupe suivi">
        <label style={{ fontSize: "13px", color: "#71717A" }}>Désagréger par<br />
          <Choix valeur={critere} vide="Ensemble" libelle="Critère de désagrégation" options={Object.entries(CRITERES)} onChange={setCritere} />
        </label>
        {series.length ? (
          <>
            <div style={{ height: "260px", marginTop: "1rem" }}>
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={points} margin={{ top: 10, right: 20, bottom: 0, left: 0 }}>
                  <CartesianGrid stroke="#E4E4E7" />
                  <XAxis dataKey="vague" fontSize={12} />
                  <YAxis fontSize={12} domain={[0, 100]} tickFormatter={(v) => `${v} %`} />
                  <Tooltip formatter={(v, cle) => [pourcent(v), MODALITES[cle] || cle]} />
                  <Legend formatter={(cle) => MODALITES[cle] || cle} />
                  {series.map(([cle], i) => (
                    <Line key={cle} type="monotone" dataKey={cle} stroke={COULEURS[i % COULEURS.length]} strokeWidth={2} dot={{ r: 4 }} connectNulls isAnimationActive={false} />
                  ))}
                </LineChart>
              </ResponsiveContainer>
            </div>
            <div style={{ ...s.note, marginBottom: "10px" }}>Taux d'emploi (salarié ou auto-emploi) parmi les répondants de chaque vague.</div>
            {series.map(([cle, pts]) => (
              <div key={cle} style={{ marginTop: "10px" }}>
                <div style={{ fontWeight: 600, fontSize: "14px", marginBottom: "4px" }}>{MODALITES[cle] || cle}</div>
                <Tableau vide="—" colonnes={["Vague", "Répondants", "Taux d'emploi", "Revenu moyen (FCFA)", "Entreprises actives", "Emplois créés"]}
                  lignes={pts.map((p) => [VAGUES[p.vague], p.effectif, pourcent(p.taux_emploi), fcfa(p.revenu_moyen), pourcent(p.taux_entreprises_actives), p.emplois_crees])} />
              </div>
            ))}
          </>
        ) : <p style={{ ...s.note, marginTop: "10px" }}>Aucune enquête répondue pour l'instant.</p>}
        <div style={{ ...s.note, marginTop: "8px" }}>Handicap et vulnérabilité viennent du profil d'inclusion, seulement avec le consentement du bénéficiaire.</div>
      </Carte>
      <Carte titre="Différence de différences (groupe suivi − groupe de comparaison)">
        <Tableau vide="—" colonnes={["Vague", "Paires suivies", "Paires de comparaison", "Effet sur le revenu (FCFA)", "Effet sur l'emploi (points)"]}
          lignes={d.difference_de_differences.map((l) => [VAGUES[l.vague], l.paires_suivi, l.paires_comparaison, fcfa(l.revenu), texte(l.emploi)])} />
        <div style={{ ...s.note, marginTop: "8px" }}>
          Variation entre la référence et la vague, pour les bénéficiaires qui ont répondu aux deux. La référence est mesurée à la sortie : l'effet porte sur l'évolution après la sortie.
        </div>
      </Carte>
    </div>
  );
}

// ─── Coûts ────────────────────────────────────────────────────────────────────

const RATIOS = [["par_beneficiaire", "Par bénéficiaire suivi"], ["par_personne_inseree", "Par personne insérée"],
  ["par_entreprise_active", "Par entreprise active"], ["par_entreprise_active_3_ans", "Par entreprise active à 3 ans"], ["par_emploi_cree", "Par emploi créé"]];

function Couts({ d }) {
  const c = d.cout;
  return (
    <div>
      <div style={grilleChiffres}>
        <Chiffre libelle="Coût complet (FCFA)">{fcfa(c.total)}</Chiffre>
        <Chiffre libelle="Coûts directs" note="Charges analytiques validées du projet">{fcfa(c.directs)}</Chiffre>
        <Chiffre libelle="Frais de structure" note={`${Number(d.reglage.taux_structure)} % des coûts directs`}>{fcfa(c.structure)}</Chiffre>
        <Chiffre libelle="Contributions en nature" note={`Dons ${fcfa(c.dons_nature)}, bénévolat ${fcfa(c.benevolat)}`}>{fcfa(c.nature)}</Chiffre>
      </div>
      <Carte titre="Coût-efficacité">
        <Tableau vide="—" colonnes={["Ratio", "Coût (FCFA)"]} lignes={RATIOS.map(([cle, libelle]) => [libelle, fcfa(d.ratios[cle])])} />
        <div style={{ ...s.note, marginTop: "8px" }}>
          Effectifs repris de la dernière enquête de suivi de chaque bénéficiaire : {d.quantites.beneficiaires} suivis, {d.quantites.emploi} en emploi,{" "}
          {d.quantites.entreprises} entreprises actives (dont {d.quantites.entreprises_3_ans} à 3 ans), {d.quantites.emplois} emplois créés.
        </div>
      </Carte>
    </div>
  );
}

// ─── Carte d'impact et SROI ───────────────────────────────────────────────────

const RESULTAT = { libelle: "", source: "emplois", quantite: "", valeur: "" };

function Sroi({ d, projet, peutEcrire, recharger }) {
  const [form, setForm] = useState(RESULTAT);
  const [erreur, setErreur] = useState("");
  const p = d.parametres;
  const envoyer = (requete) => requete.then(() => { setErreur(""); recharger(); return true; }).catch((err) => { setErreur(messageErreur(err)); return false; });
  // Les champs chiffrés vides valent 0 ; les textes et la méthode partent tels quels
  const parametre = (cle, chiffre = true) => (v) => envoyer(api.put(`mesure-impact/parametres/${projet}/`, { [cle]: chiffre && v === "" ? 0 : v }));
  return (
    <div style={{ display: "grid", gap: "1rem" }}>
      {erreur && <div style={s.erreur}>{erreur}</div>}
      <Carte titre="Ajustements et hypothèses">
        <div style={formLigne}>
          {AJUSTEMENTS.map(([cle, libelle]) => (
            <label key={cle}>{libelle}<br /><Saisie key={`${cle}${p[cle]}`} valeur={p[cle]} largeur={90} peutEcrire={peutEcrire} libelle={libelle} onSauve={parametre(cle)} /></label>
          ))}
          <label>Durée (années)<br /><Saisie key={`duree${p.duree}`} valeur={p.duree} largeur={70} peutEcrire={peutEcrire} libelle="Durée de l'impact" onSauve={parametre("duree")} /></label>
        </div>
        <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(300px, 1fr))", gap: "10px", marginTop: "10px" }}>
          <Texte titre="Hypothèses et sources" valeur={p.hypotheses} peutEcrire={peutEcrire} onSauve={parametre("hypotheses", false)} />
          <div>
            <label style={{ fontSize: "13px" }}>Méthode qualitative<br />
              {peutEcrire ? <Choix valeur={p.methode_qualitative} vide="Aucune" libelle="Méthode qualitative" options={Object.entries(METHODES)} onChange={parametre("methode_qualitative", false)} />
                : texte(METHODES[p.methode_qualitative])}
            </label>
            <Texte titre="Notes qualitatives" valeur={p.notes_qualitatives} peutEcrire={peutEcrire} onSauve={parametre("notes_qualitatives", false)} />
          </div>
        </div>
      </Carte>
      <Carte titre="Carte d'impact">
        <Tableau vide="Aucun résultat monétisé." colonnes={["Résultat", "Quantité", "Brute", "Nette", "Valeur de référence", "Valeur actuelle (FCFA)", ""]}
          lignes={d.carte.map((l) => [l.libelle, l.source_libelle, l.brute, l.nette.toLocaleString("fr-FR"),
            `${l.valeur_libelle} : ${fcfa(l.valeur_unitaire)} ${l.unite}`, fcfa(l.va),
            peutEcrire ? <button key="x" type="button" style={btnLigne} onClick={() => envoyer(api.delete(`mesure-impact/resultats/${l.id}/`))}>Retirer</button> : ""])} />
        {peutEcrire && (
          <form style={{ ...formLigne, marginTop: "10px" }} onSubmit={(e) => {
            e.preventDefault();
            envoyer(api.post("mesure-impact/resultats/", { ...form, projet, quantite: form.quantite === "" ? null : form.quantite })).then((ok) => ok && setForm(RESULTAT));
          }}>
            <label>Résultat<br /><input required value={form.libelle} onChange={(e) => setForm({ ...form, libelle: e.target.value })} style={{ ...s.champ, minWidth: "200px" }} /></label>
            <label>Quantité<br /><Choix valeur={form.source} libelle="Source de la quantité" options={Object.entries(SOURCES)} onChange={(source) => setForm({ ...form, source })} /></label>
            {form.source === "saisie" && <label>Nombre<br /><input type="number" min="0" required value={form.quantite} onChange={(e) => setForm({ ...form, quantite: e.target.value })} style={{ ...s.champ, width: "90px" }} /></label>}
            <label>Valeur de référence<br /><Choix valeur={form.valeur} vide="Choisir…" libelle="Valeur de référence" options={d.valeurs.map((v) => [v.id, `${v.libelle} (${fcfa(v.valeur)} ${v.unite})`])} onChange={(valeur) => setForm({ ...form, valeur })} /></label>
            <button type="submit" style={s.btnSecondaire}>Ajouter</button>
          </form>
        )}
        <div style={{ ...s.note, marginTop: "8px" }}>
          Nette = brute × (1 − aubaine) × (1 − déplacement) × (1 − attribution). Valeur de l'année n = nette × valeur de référence × (1 − dégressivité)^(n−1), actualisée. Seules les valeurs validées par la Direction sont proposées.
        </div>
      </Carte>
      <Carte titre="ROI, SROI et effet de levier">
        <Tableau vide="—" colonnes={["Scénario", "Valeur créée (FCFA)", "VAN (FCFA)", "ROI", "SROI", "Effet de levier"]}
          lignes={d.scenarios.map((sc) => [SCENARIOS[sc.scenario], fcfa(sc.va), fcfa(sc.van), ratio(sc.roi), ratio(sc.sroi), ratio(sc.levier)])} />
        <div style={{ ...s.note, marginTop: "8px" }}>
          Coût complet : {fcfa(d.cout.total)} FCFA. Scénarios bas et haut : valeur créée ∓ {Number(d.reglage.ecart_scenarios)} %. Levier : financements levés par les bénéficiaires ({fcfa(d.quantites.financements_leves)} FCFA) / coût complet.
        </div>
      </Carte>
    </div>
  );
}

function Texte({ titre, valeur, peutEcrire, onSauve }) {
  const [brouillon, setBrouillon] = useState(valeur);
  if (!peutEcrire) return <div><div style={{ fontSize: "13px" }}>{titre}</div><p style={{ whiteSpace: "pre-wrap", fontSize: "14px" }}>{texte(valeur)}</p></div>;
  return (
    <label style={{ fontSize: "13px", display: "block", marginTop: "6px" }}>{titre}<br />
      <textarea rows={4} value={brouillon} onChange={(e) => setBrouillon(e.target.value)} onBlur={() => brouillon !== valeur && onSauve(brouillon)}
        style={{ ...s.champ, width: "100%" }} />
    </label>
  );
}
