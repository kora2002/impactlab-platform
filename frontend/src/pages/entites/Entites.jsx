import { useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import api from "../../services/api";
import { useAuth } from "../../contexts/useAuth";
import { Onglets } from "../../components/ui/Onglets";
import { Carte, Etat } from "../conductor/ui";
import { s, texte, useDonnees } from "../conductor/outils";
import { fcfa, messageErreur } from "../planification/outils";
import { formLigne } from "../projets/outils";
import { Choix, Tableau } from "../projets/ui";
import { TYPES, formulaire } from "./outils";

const ONGLETS = [
  { id: "arborescence", libelle: "Arborescence", Contenu: Arborescence },
  { id: "comparatif", libelle: "Tableau comparatif", Contenu: Comparatif },
  { id: "projets", libelle: "Projets par entité", Contenu: Projets },
];

// Représentations régionales et pays (IMPACT'LAB 360, module M22). L'onglet vit dans l'adresse.
export default function Entites() {
  const [params, setParams] = useSearchParams();
  const { utilisateur } = useAuth();
  const actif = ONGLETS.find((o) => o.id === params.get("onglet")) || ONGLETS[0];
  const { Contenu } = actif;
  return (
    <div>
      <div style={s.entete}>
        <div>
          <h1 style={s.titre}>Entités et représentations</h1>
          <p style={s.sousTitre}>Siège, représentations régionales et pays, antennes : équipes, devise, projets et vue consolidée au siège</p>
        </div>
      </div>
      <div style={{ marginBottom: "1rem" }}>
        <Onglets onglets={ONGLETS} actif={actif.id} onChange={(id) => setParams({ onglet: id })} label="Rubriques des entités" />
      </div>
      <Contenu role={utilisateur?.role} />
    </div>
  );
}

// ─── Arborescence et installation ─────────────────────────────────────────────

function Arborescence({ role }) {
  const ressource = useDonnees("entites/");
  return (
    <div>
      {role === "direction" && <Installation entites={ressource.data || []} />}
      <Carte titre="Arborescence des entités">
        <Etat ressource={ressource}>
          {(entites) => {
            const ids = new Set(entites.map((e) => e.id));
            const lignes = [];
            const parcourir = (e, niveau) => {
              lignes.push([e, niveau]);
              entites.filter((x) => x.parent === e.id).forEach((x) => parcourir(x, niveau + 1));
            };
            entites.filter((e) => !ids.has(e.parent)).forEach((e) => parcourir(e, 0));
            return (
              <Tableau vide="Aucune entité : commencez par installer le siège." colonnes={["Entité", "Type", "Lieu", "Responsable", "Devise", "Acte de création"]}
                lignes={lignes.map(([e, niveau]) => [
                  <span key="n" style={{ paddingLeft: `${niveau * 22}px` }}>{niveau ? "└ " : ""}<Link to={`/entites/${e.id}`} style={s.lien}>{e.nom}</Link></span>,
                  e.type_libelle, [e.ville, e.pays].filter(Boolean).join(", ") || "—", texte(e.responsable_nom), e.devise, texte(e.acte_reference)])} />
            );
          }}
        </Etat>
      </Carte>
    </div>
  );
}

const NOUVELLE = { nom: "", type: "regionale", parent: "", ville: "", pays: "Côte d'Ivoire", modele: "", responsable: "", acte_reference: "", acte_date: "", acte_fichier: null };

function Installation({ entites }) {
  const navigate = useNavigate();
  const comptes = useDonnees("entites/comptes/");
  const [form, setForm] = useState(NOUVELLE);
  const [erreur, setErreur] = useState("");
  const champ = (nom) => ({ value: form[nom], onChange: (e) => setForm({ ...form, [nom]: e.target.value }) });
  const installer = (e) => {
    e.preventDefault();
    api.post("entites/", formulaire(form)).then((res) => navigate(`/entites/${res.data.id}`)).catch((err) => setErreur(messageErreur(err)));
  };
  const options = entites.map((x) => [x.id, x.nom]);
  return (
    <Carte titre="Installer une entité" style={{ marginBottom: "1rem" }}>
      {erreur && <div style={s.erreur}>{erreur}</div>}
      <form onSubmit={installer} style={{ display: "grid", gap: "10px" }}>
        <div style={formLigne}>
          <label>Nom<br /><input required {...champ("nom")} placeholder="Représentation de Korhogo" style={{ ...s.champ, minWidth: "220px" }} /></label>
          <label>Type<br /><Choix valeur={form.type} libelle="Type d'entité" options={Object.entries(TYPES)} onChange={(type) => setForm({ ...form, type })} /></label>
          <label>Rattachée à<br /><Choix valeur={form.parent} vide="Aucune (siège)" libelle="Entité de rattachement" options={options} onChange={(parent) => setForm({ ...form, parent })} /></label>
          <label>Ville<br /><input {...champ("ville")} style={s.champ} /></label>
          <label>Pays<br /><input {...champ("pays")} style={s.champ} /></label>
        </div>
        <div style={formLigne}>
          <label>Modèle d'entité<br /><Choix valeur={form.modele} vide="Aucun" libelle="Modèle d'entité" options={options} onChange={(modele) => setForm({ ...form, modele })} /></label>
          <label>Responsable nommé<br /><Choix valeur={form.responsable} vide="Plus tard" libelle="Responsable nommé" options={(comptes.data || []).map((c) => [c.id, c.entite ? `${c.nom} (${c.entite})` : c.nom])} onChange={(responsable) => setForm({ ...form, responsable })} /></label>
          <label>Acte de création : référence<br /><input {...champ("acte_reference")} placeholder="Délibération CA n° …" style={s.champ} /></label>
          <label>Date de l'acte<br /><input type="date" {...champ("acte_date")} style={s.champ} /></label>
          <label>Pièce<br /><input type="file" aria-label="Pièce de l'acte de création" onChange={(e) => setForm({ ...form, acte_fichier: e.target.files[0] || null })} style={{ fontSize: "12px", maxWidth: "220px" }} /></label>
          <button type="submit" style={s.btnPrimaire}>Installer</button>
        </div>
      </form>
      <div style={{ ...s.note, marginTop: "8px" }}>
        Statuts, art. 23 : une représentation exige l'acte de création (référence et date). Le modèle donne la devise, le taux et les seuils ; le responsable nommé rejoint l'équipe de l'entité et en est averti.
      </div>
    </Carte>
  );
}

// ─── Tableau comparatif (M22-05) ──────────────────────────────────────────────

function Comparatif() {
  const ressource = useDonnees("entites/comparatif/");
  return (
    <Carte titre="Tableau comparatif et consolidation au siège">
      <Etat ressource={ressource}>
        {({ lignes, total }) => (
          <div>
            <Tableau vide="Aucune entité." colonnes={["Entité", "Type", "Projets", "Budget (FCFA)", "Budget en devise locale", "Bénéficiaires suivis", "Équipe"]}
              lignes={[...lignes.map((l) => [l.id ? <Link key="n" to={`/entites/${l.id}`} style={s.lien}>{l.nom}</Link> : l.nom, texte(l.type_libelle), l.projets,
                fcfa(l.budget_fcfa), `${fcfa(l.budget_local)} ${l.devise}`, l.beneficiaires, l.equipe]),
                [<strong key="t">Total consolidé</strong>, "", <strong key="p">{total.projets}</strong>, <strong key="b">{fcfa(total.budget_fcfa)}</strong>, "",
                  <strong key="be">{total.beneficiaires}</strong>, <strong key="e">{total.equipe}</strong>]]} />
            <div style={{ ...s.note, marginTop: "8px" }}>
              Budgets des projets saisis en FCFA ; la devise locale en donne l'équivalent au taux de l'entité. Bénéficiaires : personnes suivies par la mesure d'impact, comptées une fois au total.
            </div>
          </div>
        )}
      </Etat>
    </Carte>
  );
}

// ─── Projets par entité (M22-04) ──────────────────────────────────────────────

function Projets({ role }) {
  const [entite, setEntite] = useState("");
  const entites = useDonnees("entites/");
  const ressource = useDonnees("entites/projets/", entite ? { entite } : undefined);
  const [erreur, setErreur] = useState("");
  const options = (entites.data || []).map((e) => [e.id, e.nom]);
  const rattacher = (projet, valeur) => api.patch(`projets/${projet.id}/`, { entite: valeur || null })
    .then(() => { setErreur(""); ressource.recharger(); }).catch((err) => setErreur(messageErreur(err)));
  return (
    <Carte>
      {erreur && <div style={s.erreur}>{erreur}</div>}
      <label style={{ fontSize: "13px", color: "var(--texte-doux)" }}>Entité<br />
        <Choix valeur={entite} vide="Toutes" libelle="Filtrer par entité" options={[...options, ["aucune", "Non rattachés"]]} onChange={setEntite} />
      </label>
      <div style={{ marginTop: "12px" }}>
        <Etat ressource={ressource}>
          {(projets) => (
            <Tableau vide="Aucun projet." colonnes={["Code", "Intitulé", "Phase", "Budget (FCFA)", "Entité"]}
              lignes={projets.map((p) => [<Link key="c" to={`/projets/${p.id}`} style={s.lien}>{p.code}</Link>, p.intitule, p.phase_libelle, fcfa(p.budget),
                <Choix key="e" valeur={p.entite} vide="Non rattaché" libelle={`Entité du projet ${p.code}`} options={options}
                  peutEcrire={role === "direction"} onChange={(valeur) => rattacher(p, valeur)} />])} />
          )}
        </Etat>
      </div>
      <div style={{ ...s.note, marginTop: "8px" }}>Un compte affecté à une représentation ne voit que les projets de son entité et des entités qui lui sont rattachées ; la Direction et le siège voient tout. Seule la Direction change le rattachement ; un projet créé depuis une représentation y est rattaché d'office.</div>
    </Carte>
  );
}
