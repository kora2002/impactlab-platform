import { useEffect, useState } from "react";
import { NavLink, useLocation } from "react-router-dom";
import { ChevronRight, House, Menu as IconeMenu, X } from "lucide-react";
import { useAuth } from "../../contexts/AuthContext";
import { useDonnees } from "../../pages/conductor/outils";
import { raccourcisPour, rubriquesPour } from "./menu";
import { useProjetActif } from "./projet";

const GERENT_LA_CAISSE = ["direction", "finances"];

export default function Sidebar() {
  const { utilisateur } = useAuth();
  const { pathname } = useLocation();
  const [ouvert, setOuvert] = useState(false); // menu en plein écran, sur téléphone seulement
  const role = utilisateur?.role || "";

  // Ce qui attend la personne : rechargé à chaque changement de page, pour que le compteur suive ses actions
  const aTraiter = useDonnees("decaissements/a-traiter/");
  const { recharger } = aTraiter;
  useEffect(() => { recharger(); }, [pathname, recharger]);
  const compteurs = { "/finances/requisitions": aTraiter.data?.length || 0 };

  const lien = ({ path, label, icon: Icone }, avecIcone) => (
    <NavLink key={path} to={path} className="menu-entree">
      {avecIcone && <Icone size={18} strokeWidth={1.75} aria-hidden="true" />}
      <span className="flex-1">{label}</span>
      {compteurs[path] > 0 && <span className="menu-compteur" aria-label={`${compteurs[path]} à traiter`}>{compteurs[path]}</span>}
      {path === "/finances/caisse" && GERENT_LA_CAISSE.includes(role) && <VoyantCaisse />}
    </NavLink>
  );

  return (
    <>
      {/* Un clic sur un lien referme le menu plein écran du téléphone */}
      <aside className={ouvert ? "menu ouvert" : "menu"} onClick={(e) => e.target.closest("a") && setOuvert(false)}>
        <div style={styles.logo}>
          <div style={styles.logoCircle} aria-hidden="true">IL</div>
          <div>
            <div style={styles.logoTitle}>Impact'Lab GDC</div>
            <div style={styles.logoSub}>IMPACT'LAB 360</div>
          </div>
        </div>

        <ChoixProjet />

        <nav style={styles.nav} aria-label="Menu principal">
          <NavLink to="/" end className="menu-entree">
            <House size={18} strokeWidth={1.75} aria-hidden="true" />
            Accueil
          </NavLink>
          {/* Une rubrique réduite à un seul écran pour ce rôle devient un lien direct */}
          {rubriquesPour(role).map(({ label, icon: Icone, liens }) => {
            if (liens.length === 1) return lien(liens[0], true);
            const total = liens.reduce((somme, l) => somme + (compteurs[l.path] || 0), 0);
            return (
              <details key={label} open={liens.some(({ path }) => pathname === path || pathname.startsWith(`${path}/`))}>
                <summary>
                  <Icone size={18} strokeWidth={1.75} aria-hidden="true" />
                  <span className="flex-1">{label}</span>
                  {total > 0 && <span className="menu-compteur" aria-label={`${total} à traiter`}>{total}</span>}
                  <ChevronRight className="menu-chevron" size={16} aria-hidden="true" />
                </summary>
                <div className="menu-sous">{liens.map((l) => lien(l, false))}</div>
              </details>
            );
          })}
        </nav>
      </aside>

      {/* Téléphone : l'essentiel sous le pouce, le reste derrière « Menu » */}
      <nav className="barre-bas no-print" aria-label="Navigation rapide">
        <NavLink to="/" end onClick={() => setOuvert(false)}>
          <House size={21} strokeWidth={1.75} aria-hidden="true" />
          Accueil
        </NavLink>
        {raccourcisPour(role, 2).map(({ path, label, icon: Icone }) => (
          <NavLink key={path} to={path} onClick={() => setOuvert(false)}>
            <Icone size={21} strokeWidth={1.75} aria-hidden="true" />
            {label}
          </NavLink>
        ))}
        <button onClick={() => setOuvert(!ouvert)} aria-expanded={ouvert}>
          {ouvert ? <X size={21} strokeWidth={1.75} aria-hidden="true" /> : <IconeMenu size={21} strokeWidth={1.75} aria-hidden="true" />}
          {ouvert ? "Fermer" : "Menu"}
        </button>
      </nav>
    </>
  );
}

/** Sélecteur du projet actif : il filtre les écrans Finances. */
function ChoixProjet() {
  const [projet, setProjet] = useProjetActif();
  const projets = useDonnees("decaissements/projets/");
  return (
    <div className="px-3 pt-3">
      <label htmlFor="projet-actif" className="mb-1 block px-1 text-[11.5px] font-semibold uppercase tracking-wide text-muted-foreground">Projet</label>
      <select id="projet-actif" value={projet} onChange={(e) => setProjet(e.target.value)}
        className="h-9 w-full rounded-md border border-input bg-card px-2 text-[13px] font-semibold text-foreground">
        <option value="">Tous les projets</option>
        {(projets.data || []).map((p) => <option key={p.id} value={p.id}>{p.libelle}</option>)}
      </select>
    </div>
  );
}

/** Voyant de la caisse : vert dans les règles, orange sous le fonds ou au-dessus du plafond. */
function VoyantCaisse() {
  const caisse = useDonnees("decaissements/caisse/");
  if (!caisse.data) return null;
  const alerte = caisse.data.alertes.length > 0;
  return (
    <span className={alerte ? "voyant voyant-alerte" : "voyant"} role="img"
      aria-label={alerte ? caisse.data.alertes[0] : "Caisse dans les règles"} title={alerte ? caisse.data.alertes[0] : "Caisse dans les règles"} />
  );
}

const styles = {
  logo: { display: "flex", alignItems: "center", gap: "12px", padding: "1.1rem 1rem", borderBottom: "1px solid var(--bordure)" },
  logoCircle: {
    width: "38px", height: "38px", borderRadius: "12px", background: "var(--bleu)", color: "#fff",
    display: "flex", alignItems: "center", justifyContent: "center", fontWeight: "700", fontSize: "14px", flexShrink: 0,
  },
  logoTitle: { fontWeight: "700", fontSize: "15px", color: "var(--texte)" },
  logoSub: { fontSize: "12px", color: "var(--texte-doux)" },
  nav: { flex: 1, padding: "0.75rem", overflowY: "auto" },
};
