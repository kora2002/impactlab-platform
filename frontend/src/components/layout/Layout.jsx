import { useState } from "react";
import { Outlet } from "react-router-dom";
import Sidebar from "./Sidebar";
import { useAuth } from "../../contexts/AuthContext";

export default function Layout() {
  const { utilisateur } = useAuth();
  const [maintenant] = useState(() => new Date());
  const date = maintenant.toLocaleDateString("fr-FR", { weekday: "long", day: "numeric", month: "long", year: "numeric" });

  return (
    <div style={{ display: "flex", minHeight: "100vh" }}>
      <a href="#contenu" className="lien-evitement">Aller au contenu</a>
      <Sidebar />
      <main
        id="contenu"
        style={{
          marginLeft: "var(--menu)",
          flex: 1,
          minWidth: 0, // sans cela un tableau large élargit toute la page, que « overflow-x: hidden » du body rogne
          padding: "1.25rem 1.75rem 2rem",
          background: "var(--fond)",
          minHeight: "100vh",
        }}
      >
        {/* Un mot d'accueil sur chaque page : on s'adresse à une personne, pas à un rôle */}
        <div className="no-print" style={styles.accueil}>
          <span>{maintenant.getHours() < 18 ? "Bonjour" : "Bonsoir"}, <strong>{(utilisateur?.nom || utilisateur?.username || "").split(" ")[0]}</strong></span>
          <span style={{ fontSize: "13px", color: "var(--texte-doux)" }}>{date.charAt(0).toUpperCase() + date.slice(1)}</span>
        </div>
        <Outlet />
      </main>
    </div>
  );
}

const styles = {
  accueil: {
    display: "flex", justifyContent: "space-between", alignItems: "baseline", gap: "1rem", flexWrap: "wrap",
    marginBottom: "1.25rem", paddingBottom: "0.75rem", borderBottom: "1px solid var(--bordure)",
    fontSize: "15px", color: "var(--texte)",
  },
};
