import { useEffect, useState } from "react";
import { Outlet } from "react-router-dom";
import Sidebar from "./Sidebar";
import Topbar from "./Topbar";
import { CLE_PROJET, ProjetActif } from "./projet";

// Le stockage du navigateur peut être indisponible (navigation privée) : on retombe alors sur la valeur par défaut
const lire = (cle) => { try { return localStorage.getItem(cle) || ""; } catch { return ""; } };
const ecrire = (cle, valeur) => { try { localStorage.setItem(cle, valeur); } catch { /* sans stockage, le choix vaut pour la session */ } };
const CLE_MENU = "menu_replie";

export default function Layout() {
  const [projet, setProjet] = useState(() => lire(CLE_PROJET));
  const [replie, setReplie] = useState(() => lire(CLE_MENU) === "1");
  const choisirProjet = (valeur) => { setProjet(valeur); ecrire(CLE_PROJET, valeur); };
  const changerMenu = (valeur) => { setReplie(valeur); ecrire(CLE_MENU, valeur ? "1" : ""); };

  // Ctrl B (ou Cmd B) replie et déplie le menu, comme dans les tableaux de bord shadcn/ui
  useEffect(() => {
    const touche = (e) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "b") {
        e.preventDefault();
        setReplie((avant) => { ecrire(CLE_MENU, avant ? "" : "1"); return !avant; });
      }
    };
    document.addEventListener("keydown", touche);
    return () => document.removeEventListener("keydown", touche);
  }, []);

  return (
    <ProjetActif.Provider value={[projet, choisirProjet]}>
      <div className={replie ? "cadre replie" : "cadre"}>
        <a href="#contenu" className="lien-evitement">Aller au contenu</a>
        <Sidebar replie={replie} deplier={() => changerMenu(false)} />
        <div className="zone">
          <div className="panneau">
            <Topbar replie={replie} basculerMenu={() => changerMenu(!replie)} />
            <main id="contenu" className="contenu">
              <Outlet />
            </main>
          </div>
        </div>
      </div>
    </ProjetActif.Provider>
  );
}
