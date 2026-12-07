import { useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import api from "../../services/api";
import { useAuth } from "../../contexts/useAuth";
import { Onglets } from "../../components/ui/Onglets";
import { BarreEmpilee, Carte, Etat, Pastille } from "../conductor/ui";
import { dateFr, pct, s, texte, useDonnees } from "../conductor/outils";
import { Saisie } from "../planification/Mab";
import { messageErreur } from "../planification/outils";
import { formLigne, grilleChiffres } from "../projets/outils";
import { Chiffre, Choix, Tableau } from "../projets/ui";
import { INDICATEURS, ROLES_PROFILS, TRANCHES, ouiNonInconnu } from "./outils";

const ROUGE = "#A3261B";
const COULEURS = { oui: "#2A7A22", non: "#9FB7CD", non_renseigne: "#E4E4E7", femme: "#1F75BE", homme: "#7FB2DF" };

// Genre et inclusion (IMPACT'LAB 360, module M27, premier volet). L'onglet vit dans l'adresse.
export default function Inclusion() {
  const [params, setParams] = useSearchParams();
  const { utilisateur } = useAuth();
  const role = utilisateur?.role;
  const onglets = [
    { id: "tableau", libelle: "Tableau de bord", Contenu: TableauDeBord },
    { id: "cibles", libelle: "Cibles par cohorte", Contenu: Cibles },
    ...(ROLES_PROFILS.includes(role) ? [{ id: "profils", libelle: "Profils", Contenu: Profils }] : []),
    { id: "criteres", libelle: "Critères de vulnérabilité", Contenu: Criteres },
  ];
  const actif = onglets.find((o) => o.id === params.get("onglet")) || onglets[0];
  const { Contenu } = actif;

  return (
    <div>
      <div style={s.entete}>
        <div>
          <h1 style={s.titre}>Genre et inclusion</h1>
          <p style={s.sousTitre}>Femmes, jeunes, personnes handicapées et personnes vulnérables dans les cohortes accompagnées</p>
        </div>
      </div>
      <div style={{ marginBottom: "1rem" }}>
        <Onglets onglets={onglets} actif={actif.id} onChange={(id) => setParams({ onglet: id })} label="Rubriques genre et inclusion" />
      </div>
      <Contenu estDirection={role === "direction"} />
    </div>
  );
}

/** Désagrégation des personnes inscrites (hors rejets), par programme ou cohorte (M27-08). */
function TableauDeBord() {
  const [filtres, setFiltres] = useState({ programme: "", cohorte: "" });
  const params = Object.fromEntries(Object.entries(filtres).filter(([, v]) => v));
  const ressource = useDonnees("inclusion/tableau-de-bord/", params);
  const cohortes = useDonnees("inclusion/cohortes/");
  const programmes = [...new Map((cohortes.data || []).map((c) => [c.programme, c.programme_nom])).entries()];
  const segments = (valeurs, libelles) => Object.entries(valeurs).map(([cle, valeur]) => ({
    libelle: libelles[cle] || cle, valeur, couleur: COULEURS[cle] || "#9FB7CD",
  }));

  return (
    <div>
      <Carte style={{ marginBottom: "1rem" }}>
        <div style={formLigne}>
          <label>Programme<br />
            <Choix valeur={filtres.programme} vide="Tous" libelle="Filtrer par programme" options={programmes}
              onChange={(programme) => setFiltres({ programme, cohorte: "" })} />
          </label>
          <label>Cohorte<br />
            <Choix valeur={filtres.cohorte} vide="Toutes" libelle="Filtrer par cohorte"
              options={(cohortes.data || []).filter((c) => !filtres.programme || String(c.programme) === filtres.programme).map((c) => [c.id, c.nom])}
              onChange={(cohorte) => setFiltres({ ...filtres, cohorte })} />
          </label>
        </div>
      </Carte>
      <Etat ressource={ressource}>
        {(t) => (
          <div>
            <div style={grilleChiffres}>
              <Chiffre libelle="Personnes inscrites" note="hors candidatures rejetées, chacune comptée une fois">{t.total}</Chiffre>
              <Chiffre libelle="Femmes">{t.total ? pct(t.sexe.femme / t.total, 0) : "—"}</Chiffre>
              <Chiffre libelle="Personnes handicapées" note={`${t.handicap.non_renseigne} non renseignée(s)`}>{t.handicap.oui}</Chiffre>
              <Chiffre libelle="Personnes vulnérables" note={`${t.vulnerabilite.non_renseigne} non renseignée(s)`}>{t.vulnerabilite.oui}</Chiffre>
            </div>
            <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(300px, 1fr))", gap: "1rem" }}>
              <Carte titre="Sexe"><BarreEmpilee segments={segments(t.sexe, { femme: "Femmes", homme: "Hommes" })} /></Carte>
              <Carte titre="Tranches d'âge">
                <BarreEmpilee segments={TRANCHES.map(([cle, libelle], i) => ({ libelle, valeur: t.ages[cle], couleur: ["#CFE3F5", "#7FB2DF", "#1F75BE", "#155A94", "#E4E4E7"][i] }))} />
              </Carte>
              <Carte titre="Situation de handicap (Washington Group)">
                <BarreEmpilee segments={segments(t.handicap, { oui: "Oui", non: "Non", non_renseigne: "Non renseigné" })} />
              </Carte>
              <Carte titre="Vulnérabilité">
                <BarreEmpilee segments={segments(t.vulnerabilite, { oui: "Oui", non: "Non", non_renseigne: "Non renseigné" })} />
              </Carte>
            </div>
            <Carte titre="Critères de vulnérabilité" style={{ marginTop: "1rem" }}>
              <Tableau vide="Aucun critère actif." colonnes={["Critère", "Personnes"]}
                lignes={t.criteres.map((c) => [c.libelle, c.nombre])} />
              <div style={{ ...s.note, marginTop: "8px" }}>Les situations ne sont connues que pour les personnes ayant consenti à les déclarer : les chiffres sont des minimums.</div>
            </Carte>
          </div>
        )}
      </Etat>
    </div>
  );
}

/** Cibles d'inclusion par cohorte et écart avec la composition réelle (M27-04). */
function Cibles() {
  const ressource = useDonnees("inclusion/cohortes/");
  const [erreur, setErreur] = useState("");
  const enregistrer = (cohorte, champ, valeur) => {
    setErreur("");
    api.put(`inclusion/cibles/${cohorte}/`, { [champ]: valeur === "" ? null : valeur })
      .then(ressource.recharger).catch((err) => setErreur(messageErreur(err)));
  };
  return (
    <Etat ressource={ressource}>
      {(cohortes) => (
        <Carte>
          {erreur && <div style={s.erreur}>{erreur}</div>}
          {cohortes.length === 0 ? <div style={s.centre}>Aucune cohorte.</div> : (
            <div style={{ overflowX: "auto" }}>
              <table style={s.table}>
                <thead>
                  <tr>
                    <th style={s.th}>Cohorte</th><th style={s.th}>Inscrits</th>
                    {INDICATEURS.map(([, , libelle]) => <th key={libelle} style={s.th}>{libelle}</th>)}
                  </tr>
                </thead>
                <tbody>
                  {cohortes.map((c) => {
                    const alertes = new Set(c.alertes.map((a) => a.indicateur));
                    return (
                      <tr key={c.id}>
                        <td style={{ ...s.td, minWidth: "170px" }}>
                          <strong>{c.nom}</strong><div style={s.note}>{c.programme_nom} · début {dateFr(c.date_debut)}</div>
                        </td>
                        <td style={{ ...s.td, whiteSpace: "nowrap" }}>
                          {c.validees.total} validé(s)<div style={s.note}>{c.candidatures.total} candidature(s)</div>
                        </td>
                        {INDICATEURS.map(([cle, champ, libelle]) => (
                          <td key={cle} style={{ ...s.td, minWidth: "150px" }}>
                            <div style={{ display: "flex", alignItems: "center", gap: "4px", fontSize: "12px", color: "#71717A" }}>
                              cible <Saisie key={`${champ}${c.cible[champ]}`} valeur={c.cible[champ]} largeur={64} peutEcrire
                                libelle={`Cible ${libelle} — ${c.nom}`} onSauve={(valeur) => enregistrer(c.id, champ, valeur)} /> %
                            </div>
                            <div style={{ color: alertes.has(cle) ? ROUGE : undefined, fontWeight: alertes.has(cle) ? 600 : undefined, fontSize: "13px" }}>
                              {pct(c.validees.parts[cle], 0)} des validés · {pct(c.candidatures.parts[cle], 0)} des candidats
                            </div>
                          </td>
                        ))}
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          )}
          <div style={{ ...s.note, marginTop: "8px" }}>
            En rouge : sous la cible. Les personnes sans profil consenti ou sans date de naissance ne comptent ni comme handicapées, ni comme vulnérables, ni comme jeunes.
          </div>
        </Carte>
      )}
    </Etat>
  );
}

/** Les bénéficiaires et leur situation d'inclusion ; saisie réservée à la Direction et au MERL. */
function Profils() {
  const [recherche, setRecherche] = useState("");
  const ressource = useDonnees("inclusion/profils/", recherche ? { q: recherche } : undefined);
  return (
    <Carte>
      <div style={{ ...formLigne, marginBottom: "12px" }}>
        <label>Rechercher<br />
          <input type="search" defaultValue={recherche} placeholder="Nom ou prénom" style={{ ...s.champ, minWidth: "240px" }}
            onKeyDown={(e) => { if (e.key === "Enter") setRecherche(e.target.value.trim()); }}
            onBlur={(e) => setRecherche(e.target.value.trim())} />
        </label>
      </div>
      <Etat ressource={ressource}>
        {(personnes) => (
          <Tableau vide="Aucun bénéficiaire." colonnes={["Bénéficiaire", "Genre", "Âge", "Consentement", "Handicap", "Vulnérable", ""]}
            lignes={personnes.map((p) => [
              `${p.prenom} ${p.nom}`, p.genre === "femme" ? "Femme" : "Homme", texte(p.age),
              p.consentement === null ? "Pas de profil" : p.consentement ? <Pastille key="c" niveau="vert">Donné</Pastille> : "Refusé",
              ouiNonInconnu(p.handicap), ouiNonInconnu(p.vulnerable),
              <Link key="l" to={`/inclusion/beneficiaires/${p.id}`} style={s.lien}>Profil</Link>,
            ])} />
        )}
      </Etat>
    </Carte>
  );
}

/** Critères de vulnérabilité paramétrables (M27-03) ; écriture par la Direction. */
function Criteres({ estDirection }) {
  const ressource = useDonnees("inclusion/criteres/");
  const [libelle, setLibelle] = useState("");
  const [erreur, setErreur] = useState("");
  const envoyer = (requete) => {
    setErreur("");
    return requete.then(() => { ressource.recharger(); return true; }).catch((err) => { setErreur(messageErreur(err)); return false; });
  };
  const code = (texteLibre) => texteLibre.normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase().replace(/[^a-z0-9]+/g, "_").replace(/^_|_$/g, "").slice(0, 30);
  return (
    <Carte>
      {erreur && <div style={s.erreur}>{erreur}</div>}
      <Etat ressource={ressource}>
        {(criteres) => (
          <Tableau vide="Aucun critère." colonnes={["Critère", "Actif"]}
            lignes={criteres.map((c) => [
              <Saisie key={c.libelle} type="text" valeur={c.libelle} largeur={300} peutEcrire={estDirection} libelle="Libellé du critère"
                onSauve={(valeur) => valeur.trim() && envoyer(api.patch(`inclusion/criteres/${c.id}/`, { libelle: valeur }))} />,
              estDirection
                ? <input key="a" type="checkbox" checked={c.actif} aria-label={`Critère actif — ${c.libelle}`}
                    onChange={(e) => envoyer(api.patch(`inclusion/criteres/${c.id}/`, { actif: e.target.checked }))} />
                : (c.actif ? "Oui" : "Non"),
            ])} />
        )}
      </Etat>
      {estDirection && (
        <form style={{ ...formLigne, marginTop: "12px" }} onSubmit={(e) => {
          e.preventDefault();
          envoyer(api.post("inclusion/criteres/", { libelle, code: code(libelle), ordre: 99 })).then((ok) => { if (ok) setLibelle(""); });
        }}>
          <label>Nouveau critère<br /><input required value={libelle} onChange={(e) => setLibelle(e.target.value)} style={{ ...s.champ, minWidth: "260px" }} /></label>
          <button type="submit" style={s.btnSecondaire}>Ajouter</button>
        </form>
      )}
    </Carte>
  );
}
