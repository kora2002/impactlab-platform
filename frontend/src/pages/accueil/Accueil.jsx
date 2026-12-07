import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { CalendarClock, ChevronRight, CircleCheck, ClipboardCheck, ClipboardList, Landmark, Receipt, TrendingUp, TriangleAlert, Users } from "lucide-react";
import api from "../../services/api";
import { useAuth } from "../../contexts/useAuth";
import { raccourcisPour } from "../../components/layout/menu";
import { s } from "../conductor/outils";

const compte = (n, singulier, pluriel) => `${n} ${n > 1 ? pluriel : singulier}`;

// Chaque source dit qui la voit, où la lire, et les lignes « à traiter » qu'elle donne : aucune si tout va bien.
const SOURCES = [
  {
    roles: ["direction", "merl", "responsable"],
    url: "conductor/alertes/",
    lignes: (d) => (d.total
      ? [{ icone: TriangleAlert, texte: `${compte(d.total, "alerte", "alertes")} sur le suivi Conductor`, vers: "/conductor?onglet=alertes" }]
      : []),
  },
  {
    roles: ["direction"],
    url: "gouvernance/tableau-de-bord/",
    lignes: (d) => [
      d.actions_en_retard.length && { icone: CalendarClock, texte: `${compte(d.actions_en_retard.length, "décision", "décisions")} en retard d'exécution`, vers: "/gouvernance?onglet=decisions" },
      d.mandats_a_echeance.length && { icone: Landmark, texte: `${compte(d.mandats_a_echeance.length, "mandat arrive", "mandats arrivent")} à échéance`, vers: "/gouvernance" },
      d.mandats_a_ratifier.length && { icone: Landmark, texte: `${compte(d.mandats_a_ratifier.length, "nomination", "nominations")} à faire ratifier par l'AG`, vers: "/gouvernance" },
    ].filter(Boolean),
  },
  {
    roles: ["finances"],
    url: "decaissements/requisitions/?statut=soumise",
    lignes: (d) => (d.length
      ? [{ icone: Receipt, texte: `${compte(d.length, "réquisition", "réquisitions")} à vérifier`, vers: "/finances/requisitions" }]
      : []),
  },
  {
    roles: ["finances"],
    url: "decaissements/requisitions/?statut=verifiee",
    lignes: (d) => (d.length
      ? [{ icone: Receipt, texte: `${compte(d.length, "réquisition", "réquisitions")} à mettre en concurrence`, vers: "/finances/requisitions" }]
      : []),
  },
  {
    roles: ["direction"],
    url: "decaissements/requisitions/?statut=offre_retenue",
    lignes: (d) => (d.length
      ? [{ icone: Receipt, texte: `${compte(d.length, "réquisition", "réquisitions")} à approuver`, vers: "/finances/requisitions" }]
      : []),
  },
  {
    roles: ["direction", "finances"],
    url: "decaissements/requisitions/?statut=facturee",
    lignes: (d) => (d.length
      ? [{ icone: Receipt, texte: `${compte(d.length, "facture attend", "factures attendent")} son paiement ou sa signature`, vers: "/finances/requisitions" }]
      : []),
  },
  {
    roles: ["direction", "merl", "responsable", "terrain"],
    url: "dashboard/",
    lignes: (d) => (d.inscriptions.en_attente
      ? [{ icone: ClipboardCheck, texte: `${compte(d.inscriptions.en_attente, "inscription", "inscriptions")} à valider`, vers: "/inscriptions" }]
      : []),
  },
];

// Accueil : ce qui attend la personne aujourd'hui, selon son rôle, puis ses écrans du quotidien.
export default function Accueil() {
  const { utilisateur } = useAuth();
  const role = utilisateur?.role || "";
  const prenom = (utilisateur?.nom || utilisateur?.username || "").split(" ")[0];
  const [maintenant] = useState(() => new Date());
  const [etat, setEtat] = useState(null); // null tant que les sources n'ont pas répondu

  useEffect(() => {
    let actif = true;
    const sources = SOURCES.filter((source) => source.roles.includes(role));
    Promise.allSettled(sources.map((source) => api.get(source.url))).then((reponses) => {
      if (!actif) return;
      const recues = reponses.map((reponse) => (reponse.status === "fulfilled" ? reponse.value.data : null));
      setEtat({
        lignes: recues.flatMap((data, i) => (data ? sources[i].lignes(data) : [])),
        incomplet: recues.includes(null), // une source en panne ne bloque pas l'accueil, mais on le dit
        impact: recues[sources.findIndex((source) => source.url === "dashboard/")] || null,
      });
    });
    return () => { actif = false; };
  }, [role]);

  const date = maintenant.toLocaleDateString("fr-FR", { weekday: "long", day: "numeric", month: "long" });
  const raccourcis = raccourcisPour(role, 4);
  const impact = ["direction", "merl"].includes(role) ? etat?.impact : null;

  return (
    <div style={{ maxWidth: "1040px" }}>
      <p style={{ ...s.sousTitre, fontSize: "12px", fontWeight: "600", letterSpacing: "0.06em", textTransform: "uppercase" }}>
        {date.charAt(0).toUpperCase() + date.slice(1)}
      </p>
      <h1 style={{ ...s.titre, marginBottom: "2px" }}>
        {maintenant.getHours() < 18 ? "Bonjour" : "Bonsoir"} {prenom}
      </h1>

      {!etat ? (
        <div className="squelette" style={{ height: "150px", marginTop: "1rem" }} role="status" aria-label="Chargement en cours" />
      ) : (
        <>
          <p style={styles.phrase}>
            {etat.lignes.length ? (
              `${compte(etat.lignes.length, "sujet vous attend", "sujets vous attendent")} aujourd'hui.`
            ) : (
              <><CircleCheck size={18} aria-hidden="true" style={{ color: "var(--vert-texte)", flexShrink: 0 }} /> Rien d'urgent ne vous attend pour le moment.</>
            )}
          </p>
          {etat.lignes.length > 0 && (
            <div style={{ ...s.carte, padding: 0, overflow: "hidden" }}>
              {etat.lignes.map(({ icone: Icone, texte, vers }) => (
                <Link key={texte} to={vers} className="ligne-action">
                  <Icone size={19} strokeWidth={1.75} aria-hidden="true" style={{ color: "#B45309", flexShrink: 0 }} />
                  <span style={{ flex: 1 }}>{texte}</span>
                  <ChevronRight size={18} aria-hidden="true" style={{ color: "var(--texte-doux)", flexShrink: 0 }} />
                </Link>
              ))}
            </div>
          )}
          {etat.incomplet && <p style={{ ...s.note, marginTop: "8px" }}>Certaines informations n'ont pas pu être chargées.</p>}
        </>
      )}

      {raccourcis.length > 0 && (
        <>
          <h2 style={styles.section}>Accès rapides</h2>
          <div style={styles.grille}>
            {raccourcis.map(({ path, label, icon: Icone }) => (
              <Link key={path} to={path} className="raccourci">
                <Icone size={19} strokeWidth={1.75} aria-hidden="true" />
                {label}
              </Link>
            ))}
          </div>
        </>
      )}

      {impact && (
        <>
          <h2 style={styles.section}>En un coup d'œil</h2>
          <div style={styles.grille}>
            <Chiffre icone={Users} libelle="Bénéficiaires accompagnés" valeur={impact.beneficiaires.total} />
            <Chiffre icone={ClipboardList} libelle="Programmes actifs" valeur={impact.programmes.actifs} />
            <Chiffre icone={TrendingUp} libelle="Taux d'insertion" valeur={`${impact.insertion.taux_insertion} %`} jauge={impact.insertion.taux_insertion} />
          </div>
          <p style={{ marginTop: "12px" }}>
            <Link to="/impact" style={s.lien}>Voir le tableau de bord d'impact</Link>
          </p>
        </>
      )}
    </div>
  );
}

// Indicateur façon tableau de bord : icône et libellé discrets, le chiffre en grand
function Chiffre({ icone: Icone, libelle, valeur, jauge }) {
  return (
    <div style={s.carte}>
      <div style={{ display: "flex", alignItems: "center", gap: "6px", fontSize: "13px", fontWeight: "500", color: "var(--texte-doux)", lineHeight: 1.3 }}>
        <Icone size={15} strokeWidth={1.75} aria-hidden="true" style={{ flexShrink: 0 }} />{libelle}
      </div>
      <div style={{ fontSize: "26px", fontWeight: "600", letterSpacing: "-0.025em", color: "var(--texte)", lineHeight: 1.35, marginTop: "8px", fontVariantNumeric: "tabular-nums" }}>{valeur}</div>
      {jauge !== undefined && (
        <div style={{ height: "6px", borderRadius: "999px", background: "var(--muted)", marginTop: "6px" }}>
          <div style={{ width: `${Math.max(0, Math.min(100, jauge))}%`, height: "100%", borderRadius: "999px", background: "var(--vert)" }} />
        </div>
      )}
    </div>
  );
}

const styles = {
  phrase: { display: "flex", alignItems: "center", gap: "8px", color: "var(--texte-doux)", fontSize: "14px", marginTop: "4px", marginBottom: "1.25rem" },
  section: { fontSize: "15px", fontWeight: "600", letterSpacing: "-0.01em", color: "var(--texte)", margin: "2rem 0 0.75rem" },
  grille: { display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(150px, 1fr))", gap: "12px" }, // 150px : deux colonnes sur téléphone
};
