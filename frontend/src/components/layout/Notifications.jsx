import { useEffect, useRef } from "react";
import { Link, useLocation } from "react-router-dom";
import { Bell, CheckCheck } from "lucide-react";
import MenuDeroulant from "../ui/MenuDeroulant";
import api from "../../services/api";
import { useDonnees } from "../../pages/conductor/outils";

const depuis = (iso) => {
  const minutes = Math.floor((Date.now() - new Date(iso).getTime()) / 60_000);
  if (minutes < 1) return "à l'instant";
  if (minutes < 60) return `il y a ${minutes} min`;
  const heures = Math.floor(minutes / 60);
  if (heures < 24) return `il y a ${heures} h`;
  const jours = Math.floor(heures / 24);
  return jours === 1 ? "hier" : `il y a ${jours} j`;
};

// Cloche : les notifications du circuit, et toujours la file « À traiter » pour ne jamais paraître vide
export default function Notifications() {
  const { pathname } = useLocation();
  const donnees = useDonnees("notifications/");
  const aTraiter = useDonnees("decaissements/a-traiter/");
  const { recharger } = donnees;
  const rechargerFile = aTraiter.recharger;
  const monte = useRef(true);

  // useDonnees a déjà chargé au montage : on ne recharge qu'aux changements de page
  useEffect(() => {
    if (monte.current) { monte.current = false; return; }
    recharger();
    rechargerFile();
  }, [pathname, recharger, rechargerFile]);

  // Les deux sources arrivent aussi sans changer de page (paiement préparé par un collègue)
  useEffect(() => {
    const minuterie = setInterval(() => { recharger(); rechargerFile(); }, 60_000);
    return () => clearInterval(minuterie);
  }, [recharger, rechargerFile]);

  const nonLues = donnees.data?.non_lues || 0;
  const liste = donnees.data?.notifications || [];
  const file = aTraiter.data || [];

  // Une demande déjà listée dans « À traiter » ne compte pas deux fois par sa notification
  const adressesFile = new Set(file.map((demande) => `/finances/requisitions/${demande.id}`));
  const notifieesAilleurs = liste.filter((notification) => !notification.lu && adressesFile.has(notification.lien)).length;
  const total = file.length + Math.max(0, nonLues - notifieesAilleurs);

  // La cloche reste silencieuse si le marquage échoue : la prochaine lecture la remettra à jour
  const marquerLue = (notification) => {
    if (notification.lu) return;
    api.post(`notifications/${notification.id}/lue/`).then(recharger).catch(() => {});
  };
  const toutLire = () => api.post("notifications/tout-lu/").then(recharger).catch(() => {});

  return (
    <MenuDeroulant icone={null}
      className="relative size-8 justify-center rounded-lg border border-border bg-card p-0 text-foreground shadow-[0_1px_2px_rgba(0,0,0,0.05)] hover:bg-muted"
      libelle={<>
        <Bell className="size-4" aria-hidden="true" />
        {total > 0 && (
          <span className="absolute -right-1.5 -top-1.5 flex min-w-4 items-center justify-center rounded-full bg-destructive px-1 text-[10px] font-bold leading-4 text-white" aria-hidden="true">
            {total > 9 ? "9+" : total}
          </span>
        )}
        <span className="sr-only">
          {total
            ? `${total} élément${total > 1 ? "s" : ""} à consulter : ${file.length} demande${file.length > 1 ? "s" : ""} à traiter`
            : "Aucune notification"}
        </span>
      </>}
    >
      <div className="w-80 max-w-[calc(100vw-8rem)]">
        <div className="flex items-center justify-between border-b border-border px-3 py-2">
          <p className="text-sm font-semibold">Notifications</p>
          {nonLues > 0 && (
            <button type="button" onClick={toutLire}
              className="flex items-center gap-1 text-xs font-semibold text-primary hover:underline">
              <CheckCheck size={14} aria-hidden="true" /> Tout lire
            </button>
          )}
        </div>
        {liste.length === 0 ? (
          <p className="px-3 py-3 text-sm text-muted-foreground">Pas de nouvelle notification.</p>
        ) : (
          <ul className="max-h-48 list-none overflow-y-auto p-0">
            {liste.map((notification) => {
              const contenu = (
                <>
                  <span className="flex items-start gap-2">
                    <span className={notification.lu ? "mt-1.5 size-1.5 shrink-0 rounded-full bg-border" : "mt-1.5 size-1.5 shrink-0 rounded-full bg-primary"} aria-hidden="true" />
                    <span className={notification.lu ? "block text-sm text-muted-foreground" : "block text-sm font-semibold text-foreground"}>
                      {notification.titre}
                    </span>
                  </span>
                  {notification.message && (
                    <span className="mt-0.5 block truncate pl-3.5 text-xs text-muted-foreground">{notification.message}</span>
                  )}
                  <span className="mt-0.5 block pl-3.5 text-xs text-muted-foreground">{depuis(notification.created_at)}</span>
                </>
              );
              const classes = "block rounded-md px-3 py-2 hover:bg-secondary";
              return (
                <li key={notification.id}>
                  {notification.lien
                    ? <Link to={notification.lien} className={classes} onClick={() => marquerLue(notification)}>{contenu}</Link>
                    : <div className={classes}>{contenu}</div>}
                </li>
              );
            })}
          </ul>
        )}

        <div className="flex items-center justify-between border-y border-border bg-secondary/50 px-3 py-2">
          <p className="text-sm font-semibold">À traiter</p>
          <span className="text-xs font-semibold text-muted-foreground">{file.length}</span>
        </div>
        {file.length === 0 ? (
          <p className="px-3 py-3 text-sm text-muted-foreground">Rien ne vous attend pour le moment.</p>
        ) : (
          <ul className="max-h-56 list-none overflow-y-auto p-0">
            {file.map((demande) => (
              <li key={demande.id}>
                <Link to={`/finances/requisitions/${demande.id}`} className="block rounded-md px-3 py-2 hover:bg-secondary">
                  <span className="block text-sm font-semibold text-foreground">{demande.action} · {demande.reference}</span>
                  <span className="block truncate text-xs text-muted-foreground">{demande.objet} · {demande.demandeur} · {depuis(demande.depuis)}</span>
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
