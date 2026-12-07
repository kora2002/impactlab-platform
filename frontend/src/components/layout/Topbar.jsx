import { Link, useLocation } from "react-router-dom";
import { ChevronRight, PanelLeft, Plus } from "lucide-react";
import { filAriane } from "./menu";
import Notifications from "./Notifications";
import Recherche from "./Recherche";

// Barre supérieure : replier le menu, où l'on est (fil d'Ariane), la recherche, l'action la plus courante et les notifications.
// Le compte est en pied du menu latéral.
export default function Topbar({ replie = false, basculerMenu = () => {} }) {
  const { pathname } = useLocation();
  const fil = filAriane(pathname);

  return (
    <header className="topbar no-print">
      <button type="button" onClick={basculerMenu} aria-pressed={replie} title="Replier ou déplier le menu (Ctrl B)"
        className="bascule-menu inline-flex size-8 items-center justify-center rounded-lg bg-transparent p-0 text-foreground hover:bg-muted">
        <PanelLeft className="size-4" aria-hidden="true" />
        <span className="sr-only">{replie ? "Déplier le menu" : "Replier le menu"}</span>
      </button>
      <span className="bascule-menu mr-1 h-4 w-px bg-border" aria-hidden="true" />

      <nav aria-label="Fil d'Ariane" className="min-w-0 flex-1">
        <ol className="flex min-w-0 items-center gap-1.5 text-[13.5px] text-muted-foreground">
          {fil.map((etape, i) => (
            <li key={etape.label} className={i === fil.length - 1 ? "truncate font-medium text-foreground" : "hidden truncate sm:block"}>
              {i > 0 && <ChevronRight className="mr-1.5 hidden size-3.5 sm:inline" aria-hidden="true" />}
              {etape.path && i < fil.length - 1
                ? <Link to={etape.path} className="hover:text-foreground">{etape.label}</Link>
                : <span aria-current={i === fil.length - 1 ? "page" : undefined}>{etape.label}</span>}
            </li>
          ))}
        </ol>
      </nav>

      <Recherche />

      <Link to="/finances/requisitions/nouvelle"
        className="hidden h-8 items-center gap-1.5 rounded-lg bg-primary px-3 text-[13px] font-medium text-primary-foreground shadow-[0_1px_2px_rgba(0,0,0,0.05)] hover:bg-primary/90 sm:inline-flex">
        <Plus className="size-4" aria-hidden="true" /> Réquisition
      </Link>

      <Notifications />
    </header>
  );
}
