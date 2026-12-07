import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import api from "../../services/api";
import { Carte, Etat, Ligne } from "../conductor/ui";
import { dateFr, s, useDonnees } from "../conductor/outils";
import { messageErreur } from "../planification/outils";
import { aujourdHui } from "../projets/outils";
import { Choix } from "../projets/ui";
import { DOMAINES, REPONSES_WG, ouiNonInconnu } from "./outils";

// Saisie du profil d'inclusion d'un bénéficiaire (M27-03) : réservée à la Direction et au MERL, et seulement avec consentement.
export default function ProfilInclusion() {
  const { id } = useParams();
  const ressource = useDonnees(`inclusion/profils/${id}/`);
  const criteres = useDonnees("inclusion/criteres/");
  // le message vit ici : le formulaire est reconstruit à chaque rechargement du profil
  const [message, setMessage] = useState({ erreur: "", succes: "" });
  return (
    <Etat ressource={ressource}>
      {(profil) => <Formulaire key={JSON.stringify(profil)} profil={profil} criteres={(criteres.data || []).filter((c) => c.actif)}
        recharger={ressource.recharger} message={message} setMessage={setMessage} />}
    </Etat>
  );
}

function Formulaire({ profil, criteres, recharger, message, setMessage }) {
  const b = profil.beneficiaire;
  const [form, setForm] = useState({
    consentement: profil.consentement, date_consentement: profil.date_consentement || "",
    criteres: profil.criteres, ...Object.fromEntries(DOMAINES.map(([d]) => [d, profil[d] ?? ""])),
  });

  const enregistrer = (e) => {
    e.preventDefault();
    if (!form.consentement && profil.consentement
      && !window.confirm("Retirer le consentement efface toutes les réponses et les critères de cette personne. Continuer ?")) return;
    const corps = form.consentement
      ? { ...form, date_consentement: form.date_consentement || aujourdHui(),
          ...Object.fromEntries(DOMAINES.map(([d]) => [d, form[d] === "" ? null : Number(form[d])])) }
      : { consentement: false };
    api.put(`inclusion/profils/${b.id}/`, corps)
      .then(() => { setMessage({ erreur: "", succes: "Profil enregistré." }); recharger(); })
      .catch((err) => setMessage({ erreur: messageErreur(err), succes: "" }));
  };
  const cocher = (critere) => setForm({
    ...form, criteres: form.criteres.includes(critere) ? form.criteres.filter((c) => c !== critere) : [...form.criteres, critere],
  });

  return (
    <div>
      <div style={{ marginBottom: "10px" }}><Link to="/inclusion?onglet=profils" style={s.lien}>← Profils</Link></div>
      <div style={s.bandeau}>
        <div>
          <div style={{ fontWeight: "700", fontSize: "16px" }}>{b.prenom} {b.nom}</div>
          <div style={{ fontSize: "12px", opacity: 0.85 }}>{b.genre === "femme" ? "Femme" : "Homme"} · née ou né le {dateFr(b.date_naissance)}</div>
        </div>
      </div>
      {message.erreur && <div style={s.erreur}>{message.erreur}</div>}
      {message.succes && <div style={s.succes}>{message.succes}</div>}

      <form onSubmit={enregistrer}>
        <Carte titre="Consentement" style={{ marginBottom: "1rem" }}>
          <label style={{ display: "flex", gap: "8px", alignItems: "center", fontSize: "14px" }}>
            <input type="checkbox" checked={form.consentement} onChange={(e) => setForm({ ...form, consentement: e.target.checked })} />
            La personne accepte que sa situation de handicap et de vulnérabilité soit enregistrée et utilisée, de façon anonyme, pour le suivi de l'inclusion.
          </label>
          {form.consentement && (
            <label style={{ display: "block", marginTop: "10px", fontSize: "13px", color: "#71717A" }}>Date du consentement<br />
              <input type="date" value={form.date_consentement} onChange={(e) => setForm({ ...form, date_consentement: e.target.value })} style={s.champ} />
            </label>
          )}
          <p style={{ ...s.note, marginTop: "10px" }}>Sans consentement, rien n'est enregistré ; le retirer efface les réponses déjà saisies.</p>
        </Carte>

        {form.consentement && (
          <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(320px, 1fr))", gap: "1rem", marginBottom: "1rem" }}>
            <Carte titre="Questions courtes du Washington Group">
              <p style={s.note}>Avez-vous des difficultés pour…</p>
              {DOMAINES.map(([domaine, libelle]) => (
                <div key={domaine} style={{ display: "flex", justifyContent: "space-between", gap: "10px", alignItems: "center", padding: "6px 0", borderBottom: "1px solid #F4F4F5", fontSize: "13px" }}>
                  <span>{libelle}</span>
                  <Choix valeur={form[domaine]} vide="Pas de réponse" libelle={libelle} options={REPONSES_WG}
                    onChange={(valeur) => setForm({ ...form, [domaine]: valeur })} />
                </div>
              ))}
            </Carte>
            <Carte titre="Critères de vulnérabilité">
              {criteres.map((c) => (
                <label key={c.id} style={{ display: "flex", gap: "8px", alignItems: "center", padding: "5px 0", fontSize: "13px" }}>
                  <input type="checkbox" checked={form.criteres.includes(c.id)} onChange={() => cocher(c.id)} /> {c.libelle}
                </label>
              ))}
              <div style={{ marginTop: "12px" }}>
                <Ligne libelle="Situation de handicap enregistrée">{ouiNonInconnu(profil.handicap)}</Ligne>
                <Ligne libelle="Vulnérabilité enregistrée">{ouiNonInconnu(profil.vulnerable)}</Ligne>
              </div>
            </Carte>
          </div>
        )}
        <button type="submit" style={s.btnPrimaire}>Enregistrer le profil</button>
      </form>
    </div>
  );
}
