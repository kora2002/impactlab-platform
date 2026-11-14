import { useState } from "react";
import { NavLink, useLocation } from "react-router-dom";
import { ChevronRight, House, LogOut, Menu as IconeMenu, X } from "lucide-react";
import { useAuth } from "../../contexts/AuthContext";
import { ROLES, raccourcisPour, rubriquesPour } from "./menu";

export default function Sidebar() {
  const { deconnexion, utilisateur } = useAuth();
  const { pathname } = useLocation();
  const [ouvert, setOuvert] = useState(false); // menu en plein écran, sur téléphone seulement
  const role = utilisateur?.role || "";
  const nom = utilisateur?.nom || utilisateur?.username || "";

  const lien = ({ path, label, icon: Icone }, avecIcone) => (
    <NavLink key={path} to={path} className="menu-entree">
      {avecIcone && <Icone size={18} strokeWidth={1.75} aria-hidden="true" />}
      {label}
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

        <nav style={styles.nav} aria-label="Menu principal">
          <NavLink to="/" end className="menu-entree">
            <House size={18} strokeWidth={1.75} aria-hidden="true" />
            Accueil
          </NavLink>
          {/* Une rubrique réduite à un seul écran pour ce rôle devient un lien direct */}
          {rubriquesPour(role).map(({ label, icon: Icone, liens }) => (liens.length === 1 ? lien(liens[0], true) : (
            <details key={label} open={liens.some(({ path }) => pathname === path || pathname.startsWith(`${path}/`))}>
              <summary>
                <Icone size={18} strokeWidth={1.75} aria-hidden="true" />
                {label}
                <ChevronRight className="menu-chevron" size={16} aria-hidden="true" />
              </summary>
              <div className="menu-sous">{liens.map((l) => lien(l, false))}</div>
            </details>
          )))}
        </nav>

        <div style={styles.userZone}>
          <div style={styles.userAvatar} aria-hidden="true">{nom.charAt(0).toUpperCase()}</div>
          <div style={{ minWidth: 0 }}>
            <div style={styles.userName}>{nom}</div>
            <div style={styles.userRole}>{ROLES[role] || role}</div>
          </div>
          <button onClick={deconnexion} style={styles.logoutBtn} title="Se déconnecter" aria-label="Se déconnecter">
            <LogOut size={17} strokeWidth={1.75} aria-hidden="true" />
          </button>
        </div>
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

const styles = {
  logo: { display: "flex", alignItems: "center", gap: "12px", padding: "1.1rem 1rem", borderBottom: "1px solid var(--bordure)" },
  logoCircle: {
    width: "38px", height: "38px", borderRadius: "12px", background: "var(--bleu)", color: "#fff",
    display: "flex", alignItems: "center", justifyContent: "center", fontWeight: "700", fontSize: "14px", flexShrink: 0,
  },
  logoTitle: { fontWeight: "700", fontSize: "15px", color: "var(--texte)" },
  logoSub: { fontSize: "12px", color: "var(--texte-doux)" },
  nav: { flex: 1, padding: "0.85rem 0.75rem", overflowY: "auto" },
  userZone: { display: "flex", alignItems: "center", gap: "10px", padding: "0.9rem 1rem", borderTop: "1px solid var(--bordure)" },
  userAvatar: {
    width: "36px", height: "36px", borderRadius: "50%", background: "var(--bleu-pale)", color: "var(--bleu-fonce)",
    display: "flex", alignItems: "center", justifyContent: "center", fontWeight: "700", fontSize: "14px", flexShrink: 0,
  },
  userName: { fontSize: "13.5px", fontWeight: "600", color: "var(--texte)", overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" },
  userRole: { fontSize: "12px", color: "var(--texte-doux)" },
  logoutBtn: {
    marginLeft: "auto", display: "flex", padding: "9px", background: "none", color: "var(--texte-doux)",
    border: "1px solid var(--bordure)", borderRadius: "10px", flexShrink: 0,
  },
};
