import { Outlet } from "react-router-dom";
import Sidebar from "./Sidebar";

export default function Layout() {
  return (
    <div style={{ display: "flex", minHeight: "100vh" }}>
      <a href="#contenu" className="lien-evitement">Aller au contenu</a>
      <Sidebar />
      <main id="contenu" className="contenu">
        <Outlet />
      </main>
    </div>
  );
}
