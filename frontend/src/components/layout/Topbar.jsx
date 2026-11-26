import { Link, useLocation } from "react-router-dom";
import { ChevronRight, LogOut, Plus } from "lucide-react";
import { useAuth } from "../../contexts/AuthContext";
import MenuDeroulant from "../ui/MenuDeroulant";
import { ROLES, filAriane } from "./menu";
import Notifications from "./Notifications";
import Recherche from "./Recherche";

// Barre supérieure : où l'on est (fil d'Ariane), la recherche, l'action la plus courante, les notifications et le compte
export default function Topbar() {
  const { deconnexion, utilisateur } = useAuth();
  const { pathname } = useLocation();
  const nom = utilisateur?.nom || utilisateur?.username || "";
  const initiales = nom.split(/\s+/).filter(Boolean).slice(0, 2).map((mot) => mot[0].toUpperCase()).join("");
  const fil = filAriane(pathname);

  return (
    <header className="topbar no-print">
      <nav aria-label="Fil d'Ariane" className="min-w-0 flex-1">
        <ol className="flex min-w-0 items-center gap-1.5 text-sm text-muted-foreground">
          {fil.map((etape, i) => (
            <li key={etape.label} className={i === fil.length - 1 ? "truncate font-semibold text-foreground" : "hidden truncate sm:block"}>
              {i > 0 && <ChevronRight className="mr-1.5 hidden size-3.5 sm:inline" aria-hidden="true" />}
              {etape.path && i < fil.length - 1
                ? <Link to={etape.path} className="hover:text-foreground hover:underline">{etape.label}</Link>
                : <span aria-current={i === fil.length - 1 ? "page" : undefined}>{etape.label}</span>}
            </li>
          ))}
        </ol>
      </nav>

      <Recherche />

      <Link to="/finances/requisitions/nouvelle"
        className="hidden h-9 items-center gap-1.5 rounded-md bg-primary px-3 text-sm font-semibold text-primary-foreground shadow-sm hover:bg-primary/90 sm:inline-flex">
        <Plus className="size-4" aria-hidden="true" /> Réquisition
      </Link>

      <Notifications />

      <MenuDeroulant
        style={{ display: "flex", padding: "4px 6px", background: "none", borderRadius: "999px", color: "var(--texte)" }}
        libelle={<>
          <span className="flex size-8 items-center justify-center rounded-full bg-secondary text-xs font-bold text-secondary-foreground" aria-hidden="true">{initiales}</span>
          <span className="sr-only">Mon compte</span>
        </>}
      >
        <div className="border-b border-border px-3 py-2">
          <p className="text-sm font-semibold">{nom}</p>
          <p className="text-xs text-muted-foreground">{ROLES[utilisateur?.role] || utilisateur?.role}</p>
        </div>
        <button onClick={deconnexion}><LogOut size={17} aria-hidden="true" /> Se déconnecter</button>
      </MenuDeroulant>
    </header>
  );
}
