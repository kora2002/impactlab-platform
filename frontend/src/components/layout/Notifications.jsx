import { useEffect } from "react";
import { Link, useLocation } from "react-router-dom";
import { Bell } from "lucide-react";
import MenuDeroulant from "../ui/MenuDeroulant";
import { useDonnees } from "../../pages/conductor/outils";

const depuis = (iso) => {
  const jours = Math.floor((Date.now() - new Date(iso).getTime()) / 86_400_000);
  return jours <= 0 ? "aujourd'hui" : `depuis ${jours} j`;
};

// Cloche : ce qui attend une action de la personne connectée (même file que « À traiter »), relue à chaque page
export default function Notifications() {
  const { pathname } = useLocation();
  const aTraiter = useDonnees("decaissements/a-traiter/");
  const { recharger } = aTraiter;
  useEffect(() => { recharger(); }, [pathname, recharger]);
  const file = aTraiter.data || [];

  return (
    <MenuDeroulant
      style={{ position: "relative", padding: "8px", background: "none", borderRadius: "999px", color: "var(--texte)" }}
      libelle={<>
        <Bell className="size-5" aria-hidden="true" />
        {file.length > 0 && (
          <span className="absolute left-5 top-1 flex min-w-4 items-center justify-center rounded-full bg-destructive px-1 text-[10px] font-bold leading-4 text-white" aria-hidden="true">
            {file.length}
          </span>
        )}
        <span className="sr-only">{file.length ? `${file.length} demande${file.length > 1 ? "s" : ""} vous attend${file.length > 1 ? "ent" : ""}` : "Aucune notification"}</span>
      </>}
    >
      <div className="w-80 max-w-[calc(100vw-8rem)]">
      <p className="border-b border-border px-3 py-2 text-sm font-semibold">À traiter</p>
      {file.length === 0 ? (
        <p className="px-3 py-4 text-sm text-muted-foreground">Rien ne vous attend pour le moment.</p>
      ) : (
        <ul className="max-h-80 list-none overflow-y-auto p-0">
          {file.slice(0, 8).map((r) => (
            <li key={r.id}>
              <Link to={`/finances/requisitions/${r.id}`} className="block rounded-md px-3 py-2 hover:bg-secondary">
                <span className="block text-sm font-semibold text-foreground">{r.action} · {r.reference}</span>
                <span className="block truncate text-xs text-muted-foreground">{r.objet} · {r.demandeur} · {depuis(r.depuis)}</span>
              </Link>
            </li>
          ))}
        </ul>
      )}
      <Link to="/finances/requisitions?onglet=moi" className="block border-t border-border px-3 py-2 text-sm font-semibold text-primary hover:underline">
        Tout voir
      </Link>
      </div>
    </MenuDeroulant>
  );
}
