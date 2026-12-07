import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import api from "../../services/api";
import { useAuth } from "../../contexts/useAuth";
import { Carte, Etat, Ligne } from "../conductor/ui";
import { dateFr, s, texte, useDonnees } from "../conductor/outils";
import { Saisie } from "../planification/Mab";
import { ROLES_ECRITURE, btnLigne, fcfa, messageErreur } from "../planification/outils";
import { aujourdHui, formLigne } from "../projets/outils";
import { Choix, Tableau } from "../projets/ui";
import {
  COTES, EFFICACITES, NIVEAUX_REGISTRE, ROUGE_RETARD, STATUTS_ACTION, STATUTS_RISQUE, STRATEGIES, TENDANCES,
  objetDuRisque, options,
} from "./outils";
import { Cote, Rubrique, Texte } from "./ui";

const colonnes = { display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(320px, 1fr))", gap: "1rem", marginBottom: "1rem" };

// Fiche d'un risque (M28-03) : description, cotation courante, historique des cotations, plan de traitement (M28-05).
export default function Risque() {
  const { id } = useParams();
  const { utilisateur } = useAuth();
  const peutEcrire = ROLES_ECRITURE.includes(utilisateur?.role);
  const ressource = useDonnees(`risques/risques/${id}/`);
  const categories = useDonnees("risques/categories/");
  const intervenants = useDonnees("projets/intervenants/");
  const [erreur, setErreur] = useState("");
  const personnes = (intervenants.data || []).map((p) => [p.id, p.nom]);

  // Toute modification passe par ici : on envoie, puis on recharge la fiche recalculée. Résout à true si c'est passé.
  const envoyer = (requete) => {
    setErreur("");
    return requete
      .then(() => { ressource.recharger(); return true; })
      .catch((err) => { setErreur(messageErreur(err)); return false; });
  };

  return (
    <Etat ressource={ressource}>
      {(r) => {
        const url = `risques/risques/${r.id}/`;
        const modifier = (champ, siVide = null) => (valeur) => envoyer(api.patch(url, { [champ]: valeur === "" ? siVide : valeur }));
        const texteLibre = (champ, libelle) => (
          <Rubrique libelle={libelle}>
            <Texte key={r[champ]} valeur={r[champ]} libelle={libelle} peutEcrire={peutEcrire} onSauve={modifier(champ, "")} />
          </Rubrique>
        );
        const e = r.etat;
        return (
          <div>
            <div style={{ marginBottom: "10px" }}><Link to="/risques?onglet=registre" style={s.lien}>← Registre des risques</Link></div>
            <div style={s.bandeau}>
              <div>
                <div style={{ fontWeight: "700", fontSize: "16px" }}>{r.reference} · {r.intitule}</div>
                <div style={{ fontSize: "12px", opacity: 0.85 }}>
                  {NIVEAUX_REGISTRE[r.niveau]} : {objetDuRisque(r)} · {r.categorie_libelle}
                </div>
              </div>
              <label style={{ fontSize: "13px" }}>
                Statut{" "}
                <Choix valeur={r.statut} options={options(STATUTS_RISQUE)} peutEcrire={peutEcrire} libelle="Statut du risque"
                  onChange={modifier("statut")} />
              </label>
            </div>
            {erreur && <div style={s.erreur}>{erreur}</div>}
            {e.escalade && (
              <div style={s.avertissement}>
                Risque {e.residuel.niveau === "critique" ? "critique" : "élevé"} : à porter à la connaissance de : {e.escalade}.
              </div>
            )}

            <div style={colonnes}>
              <Carte titre="Description">
                <Rubrique libelle="Intitulé">
                  <Saisie key={r.intitule} type="text" valeur={r.intitule} largeur="100%" peutEcrire={peutEcrire}
                    libelle="Intitulé" onSauve={(valeur) => valeur.trim() && modifier("intitule")(valeur)} />
                </Rubrique>
                <div style={formLigne}>
                  <label>Catégorie<br />
                    <Choix valeur={r.categorie} libelle="Catégorie" peutEcrire={peutEcrire} onChange={modifier("categorie")}
                      options={(categories.data || []).map((c) => [c.id, c.libelle])} />
                  </label>
                  <label>Propriétaire<br />
                    <Choix valeur={r.proprietaire} vide="—" libelle="Propriétaire" peutEcrire={peutEcrire}
                      options={personnes} onChange={modifier("proprietaire")} />
                  </label>
                </div>
                <div style={{ height: "12px" }} />
                {texteLibre("cause", "Cause")}
                {texteLibre("evenement", "Événement redouté")}
                {texteLibre("consequences", "Conséquences")}
                {texteLibre("controles", "Contrôles existants")}
                <Rubrique libelle="Efficacité des contrôles">
                  <Choix valeur={r.efficacite_controles} vide="Non évaluée" libelle="Efficacité des contrôles" peutEcrire={peutEcrire}
                    options={options(EFFICACITES)} onChange={modifier("efficacite_controles", "")} />
                </Rubrique>
              </Carte>

              <Carte titre="Cotation">
                <Ligne libelle="Risque inhérent"><Cote cotation={e.inherent} /></Ligne>
                <Ligne libelle="Risque résiduel"><Cote cotation={e.residuel} /></Ligne>
                <Ligne libelle="Tendance">{TENDANCES[e.tendance] || "—"}</Ligne>
                <Ligne libelle="Dernière évaluation">{dateFr(e.derniere_evaluation)}</Ligne>
                <Ligne libelle="Prochaine revue">
                  <span style={e.revue_en_retard ? { color: ROUGE_RETARD } : undefined}>
                    {e.prochaine_revue ? dateFr(e.prochaine_revue) : "À évaluer"}{e.revue_en_retard && e.prochaine_revue ? " (dépassée)" : ""}
                  </span>
                </Ligne>
                <Ligne libelle="Seuil toléré (politique en vigueur)">
                  {e.seuil ?? "—"}{e.hors_appetence && <span style={{ color: ROUGE_RETARD }}> · dépassé</span>}
                </Ligne>
                <Ligne libelle="Risque cible"><Cote cotation={e.cible} /></Ligne>
                <div style={{ ...formLigne, marginTop: "12px" }}>
                  <label>Probabilité cible<br />
                    <Choix valeur={r.probabilite_cible} vide="—" libelle="Probabilité cible" peutEcrire={peutEcrire}
                      options={COTES} onChange={modifier("probabilite_cible")} />
                  </label>
                  <label>Impact cible<br />
                    <Choix valeur={r.impact_cible} vide="—" libelle="Impact cible" peutEcrire={peutEcrire}
                      options={COTES} onChange={modifier("impact_cible")} />
                  </label>
                  <label>Stratégie de traitement<br />
                    <Choix valeur={r.strategie} libelle="Stratégie de traitement" peutEcrire={peutEcrire}
                      options={options(STRATEGIES)} onChange={modifier("strategie")} />
                  </label>
                </div>
              </Carte>
            </div>

            <Carte titre="Historique des cotations" style={{ marginBottom: "1rem" }}>
              <Tableau vide="Ce risque n'a pas encore été évalué." colonnes={["Date", "Inhérent", "Résiduel", "Commentaire", ""]}
                lignes={[...r.evaluations].reverse().map((ev) => [
                  dateFr(ev.date),
                  <Cote key="i" cotation={ev.inherent} />,
                  <Cote key="r" cotation={ev.residuel} />,
                  texte(ev.commentaire),
                  peutEcrire && (
                    <button key="x" style={btnLigne} onClick={() => {
                      if (window.confirm(`Supprimer la cotation du ${dateFr(ev.date)} ?`)) envoyer(api.delete(`risques/evaluations/${ev.id}/`));
                    }}>Supprimer</button>
                  ),
                ])} />
              {peutEcrire && <NouvelleCotation risque={r} envoyer={envoyer} />}
            </Carte>

            <Carte titre="Plan de traitement">
              <Actions risque={r} personnes={personnes} peutEcrire={peutEcrire} envoyer={envoyer} />
            </Carte>
          </div>
        );
      }}
    </Etat>
  );
}

function NouvelleCotation({ risque, envoyer }) {
  const derniere = risque.evaluations[risque.evaluations.length - 1];
  const [form, setForm] = useState({
    date: aujourdHui(), commentaire: "",
    probabilite_inherente: derniere?.probabilite_inherente ?? 3, impact_inherent: derniere?.impact_inherent ?? 3,
    probabilite_residuelle: derniere?.probabilite_residuelle ?? 3, impact_residuel: derniere?.impact_residuel ?? 3,
  });
  const cote1a5 = (nom, libelle) => (
    <label>{libelle}<br />
      <Choix valeur={form[nom]} libelle={libelle} options={COTES} onChange={(valeur) => setForm({ ...form, [nom]: Number(valeur) })} />
    </label>
  );
  const valider = (e) => {
    e.preventDefault();
    envoyer(api.post("risques/evaluations/", { ...form, risque: risque.id }))
      .then((ok) => { if (ok) setForm({ ...form, commentaire: "" }); });
  };
  return (
    <form onSubmit={valider} style={{ ...formLigne, marginTop: "12px" }}>
      <label>Nouvelle cotation au<br />
        <input type="date" required value={form.date} onChange={(e) => setForm({ ...form, date: e.target.value })} style={s.champ} />
      </label>
      {cote1a5("probabilite_inherente", "Probabilité inhérente")}
      {cote1a5("impact_inherent", "Impact inhérent")}
      {cote1a5("probabilite_residuelle", "Probabilité résiduelle")}
      {cote1a5("impact_residuel", "Impact résiduel")}
      <label>Commentaire<br />
        <input value={form.commentaire} onChange={(e) => setForm({ ...form, commentaire: e.target.value })} style={{ ...s.champ, minWidth: "200px" }} />
      </label>
      <button type="submit" style={s.btnSecondaire}>Enregistrer la cotation</button>
    </form>
  );
}

const ACTION_VIDE = { libelle: "", responsable: "", echeance: "", cout: "" };

function Actions({ risque, personnes, peutEcrire, envoyer }) {
  const [form, setForm] = useState(ACTION_VIDE);
  const aujourdhui = aujourdHui();
  const ajouter = (e) => {
    e.preventDefault();
    envoyer(api.post("risques/actions/", {
      risque: risque.id, libelle: form.libelle, responsable: form.responsable || null,
      echeance: form.echeance || null, cout: form.cout || 0,
    })).then((ok) => { if (ok) setForm(ACTION_VIDE); });
  };
  const ligne = (a) => {
    const url = `risques/actions/${a.id}/`;
    const modifier = (champ, siVide = null) => (valeur) => envoyer(api.patch(url, { [champ]: valeur === "" ? siVide : valeur }));
    const enRetard = a.echeance && a.echeance < aujourdhui && !["faite", "abandonnee"].includes(a.statut);
    return [
      <Saisie key={`l${a.libelle}`} type="text" valeur={a.libelle} largeur={240} peutEcrire={peutEcrire} libelle="Action"
        onSauve={(valeur) => valeur.trim() && modifier("libelle")(valeur)} />,
      <Choix key="r" valeur={a.responsable} vide="—" libelle={`Responsable — ${a.libelle}`} peutEcrire={peutEcrire}
        options={personnes} onChange={modifier("responsable")} />,
      <span key="e" style={enRetard ? { color: ROUGE_RETARD, fontWeight: 600 } : undefined}>
        <Saisie key={`e${a.echeance}`} type="date" valeur={a.echeance} largeur={140} afficher={dateFr} peutEcrire={peutEcrire}
          libelle={`Échéance — ${a.libelle}`} onSauve={modifier("echeance")} />
      </span>,
      <Saisie key={`c${a.cout}`} valeur={a.cout} largeur={120} afficher={fcfa} peutEcrire={peutEcrire}
        libelle={`Coût — ${a.libelle}`} onSauve={modifier("cout", 0)} />,
      <Choix key="s" valeur={a.statut} libelle={`Statut — ${a.libelle}`} peutEcrire={peutEcrire}
        options={options(STATUTS_ACTION)} onChange={modifier("statut")} />,
      peutEcrire && (
        <button key="x" style={btnLigne} onClick={() => {
          if (window.confirm(`Supprimer l'action « ${a.libelle} » ?`)) envoyer(api.delete(url));
        }}>Supprimer</button>
      ),
    ];
  };

  return (
    <div>
      <Tableau vide="Aucune action de traitement." colonnes={["Action", "Responsable", "Échéance", "Coût (FCFA)", "Statut", ""]}
        lignes={risque.actions.map(ligne)} />
      {peutEcrire && (
        <form onSubmit={ajouter} style={{ ...formLigne, marginTop: "12px" }}>
          <label>Nouvelle action<br />
            <input value={form.libelle} required onChange={(e) => setForm({ ...form, libelle: e.target.value })} style={{ ...s.champ, minWidth: "220px" }} />
          </label>
          <label>Responsable<br />
            <Choix valeur={form.responsable} vide="—" libelle="Responsable" options={personnes}
              onChange={(valeur) => setForm({ ...form, responsable: valeur })} />
          </label>
          <label>Échéance<br />
            <input type="date" value={form.echeance} onChange={(e) => setForm({ ...form, echeance: e.target.value })} style={s.champ} />
          </label>
          <label>Coût (FCFA)<br />
            <input type="number" min="0" value={form.cout} onChange={(e) => setForm({ ...form, cout: e.target.value })} style={{ ...s.champ, width: "130px" }} />
          </label>
          <button type="submit" style={s.btnSecondaire}>Ajouter l'action</button>
        </form>
      )}
    </div>
  );
}
