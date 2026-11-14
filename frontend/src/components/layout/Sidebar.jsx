import { NavLink } from "react-router-dom";
import {
  Building2, ClipboardList, Compass, FilePenLine, Folder, GraduationCap,
  LayoutDashboard, LogOut, Map as IconePlan, Plug, TrendingUp, Users, Wallet,
} from "lucide-react";
import { useAuth } from "../../contexts/AuthContext";

// ─── Navigation avec permissions par rôle ─────────────────────────────────────

const navItems = [
  { path: "/",              label: "Tableau de bord",   icon: LayoutDashboard, roles: ["direction", "merl"] },
  { path: "/beneficiaires", label: "Bénéficiaires",     icon: Users,           roles: ["direction", "merl", "responsable", "terrain"] },
  { path: "/programmes",    label: "Programmes",        icon: ClipboardList,   roles: ["direction", "merl", "responsable", "terrain"] },
  { path: "/inscriptions",  label: "Inscriptions",      icon: FilePenLine,     roles: ["direction", "merl", "responsable", "terrain"] },
  { path: "/suivi",         label: "Suivi d'insertion", icon: TrendingUp,      roles: ["direction", "merl"] },
  { path: "/conductor",     label: "Suivi Conductor",   icon: Compass,         roles: ["direction", "merl", "responsable"] },
  { path: "/planification", label: "Planification",     icon: IconePlan,       roles: ["direction", "merl", "responsable", "finances"] },
  { path: "/structures",    label: "Structures",        icon: Building2,       roles: ["direction", "merl", "terrain"] },
  { path: "/academy",       label: "Academy",           icon: GraduationCap,   roles: ["direction", "merl", "responsable", "terrain"] },
  { path: "/connecteurs",   label: "Connecteurs",       icon: Plug,            roles: ["direction"] },
];

const navBottom = [
  { path: "/financements", label: "Financements", icon: Wallet, roles: ["direction", "finances"] },
  { path: "/documents",    label: "Documents",    icon: Folder, roles: ["direction", "merl", "responsable", "terrain", "finances"] },
];

// Le rôle tel qu'on le dirait à un collègue, pas son code technique
const ROLES = {
  direction: "Direction", responsable: "Responsable de programme", merl: "Suivi-évaluation",
  finances: "Finances", terrain: "Équipe terrain",
};

// ─── Composant ────────────────────────────────────────────────────────────────

export default function Sidebar() {
  const { deconnexion, utilisateur } = useAuth();
  const role = utilisateur?.role || "";
  const nom = utilisateur?.nom || utilisateur?.username || "";

  const liens = (items) => items.filter((item) => item.roles.includes(role)).map(({ path, label, icon: Icone }) => (
    <NavLink key={path} to={path} end={path === "/"} className="nav-item" title={label}>
      <Icone size={18} strokeWidth={1.75} aria-hidden="true" />
      <span>{label}</span>
    </NavLink>
  ));

  return (
    <aside style={styles.sidebar}>

      {/* ── Logo ── */}
      <div style={styles.logo}>
        <div style={styles.logoCircle}>IL</div>
        <div className="menu-texte">
          <div style={styles.logoTitle}>Impact'Lab GDC</div>
          <div style={styles.logoSub}>Suivi, pilotage et impact</div>
        </div>
      </div>

      {/* ── Navigation ── */}
      <nav style={styles.nav} aria-label="Menu principal">
        <div className="menu-texte" style={styles.navSection}>Au quotidien</div>
        {liens(navItems)}
        <div className="menu-texte" style={{ ...styles.navSection, marginTop: "1.5rem" }}>Gestion</div>
        {liens(navBottom)}
      </nav>

      {/* ── Personne connectée ── */}
      <div style={styles.userZone}>
        <div style={styles.userInfo}>
          <div style={styles.userAvatar} aria-hidden="true">{nom.charAt(0).toUpperCase()}</div>
          <div className="menu-texte" style={{ minWidth: 0 }}>
            <div style={styles.userName}>{nom}</div>
            <div style={styles.userRole}>{ROLES[role] || role}</div>
          </div>
        </div>
        <button onClick={deconnexion} style={styles.logoutBtn} title="Se déconnecter" aria-label="Se déconnecter">
          <LogOut size={15} strokeWidth={1.75} aria-hidden="true" /> <span className="menu-texte">Se déconnecter</span>
        </button>
      </div>
    </aside>
  );
}

const styles = {
  sidebar: {
    width: "var(--menu)",
    background: "linear-gradient(180deg, #042C53 0%, #05345F 100%)",
    display: "flex",
    flexDirection: "column",
    height: "100vh",
    position: "fixed",
    left: 0,
    top: 0,
    flexShrink: 0,
  },
  logo: {
    display: "flex",
    alignItems: "center",
    gap: "12px",
    padding: "1.25rem 1rem",
    borderBottom: "1px solid rgba(255,255,255,0.1)",
  },
  logoCircle: {
    width: "38px",
    height: "38px",
    borderRadius: "12px",
    background: "#0F6E56",
    color: "#fff",
    display: "flex",
    alignItems: "center",
    justifyContent: "center",
    fontWeight: "700",
    fontSize: "14px",
    flexShrink: 0,
  },
  logoTitle: { fontWeight: "600", fontSize: "14.5px", color: "#ffffff" },
  logoSub:   { fontSize: "11.5px", color: "rgba(255,255,255,0.7)" },
  nav:       { flex: 1, padding: "1rem 0.75rem", overflowY: "auto" },
  navSection: {
    fontSize: "11px",
    color: "rgba(255,255,255,0.6)",
    fontWeight: "600",
    textTransform: "uppercase",
    letterSpacing: "0.06em",
    padding: "0 0.5rem",
    marginBottom: "8px",
  },
  userZone: {
    padding: "1rem",
    borderTop: "1px solid rgba(255,255,255,0.1)",
  },
  userInfo: {
    display: "flex",
    alignItems: "center",
    gap: "10px",
    marginBottom: "12px",
  },
  userAvatar: {
    width: "36px",
    height: "36px",
    borderRadius: "50%",
    background: "#0F6E56",
    color: "#fff",
    display: "flex",
    alignItems: "center",
    justifyContent: "center",
    fontWeight: "600",
    fontSize: "14px",
    flexShrink: 0,
  },
  userName:  { fontSize: "13.5px", fontWeight: "600", color: "#ffffff", overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" },
  userRole:  { fontSize: "11.5px", color: "rgba(255,255,255,0.7)" },
  logoutBtn: {
    width: "100%",
    padding: "9px",
    display: "flex",
    alignItems: "center",
    justifyContent: "center",
    gap: "8px",
    background: "rgba(255,255,255,0.1)",
    color: "#ffffff",
    borderRadius: "10px",
    fontSize: "12.5px",
    fontWeight: "500",
    border: "1px solid rgba(255,255,255,0.2)",
    cursor: "pointer",
  },
};
