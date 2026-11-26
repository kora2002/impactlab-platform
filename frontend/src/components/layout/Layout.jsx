import { useState } from "react";
import { Outlet } from "react-router-dom";
import Sidebar from "./Sidebar";
import Topbar from "./Topbar";
import { CLE_PROJET, ProjetActif } from "./projet";

// Le stockage du navigateur peut être indisponible (navigation privée) : le projet actif retombe alors sur « tous »
const lireProjet = () => { try { return localStorage.getItem(CLE_PROJET) || ""; } catch { return ""; } };

export default function Layout() {
  const [projet, setProjet] = useState(lireProjet);
  const choisirProjet = (valeur) => {
    setProjet(valeur);
    try { localStorage.setItem(CLE_PROJET, valeur); } catch { /* sans stockage, le choix vaut pour la session */ }
  };

  return (
    <ProjetActif.Provider value={[projet, choisirProjet]}>
      <div style={{ display: "flex", minHeight: "100vh" }}>
        <a href="#contenu" className="lien-evitement">Aller au contenu</a>
        <Sidebar />
        <div className="zone">
          <Topbar />
          <main id="contenu" className="contenu">
            <Outlet />
          </main>
        </div>
      </div>
    </ProjetActif.Provider>
  );
}
