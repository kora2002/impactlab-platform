import { useEffect, useState } from "react";
import { NavLink, useLocation } from "react-router-dom";
import { ChevronRight, ChevronsUpDown, House, LogOut, Menu as IconeMenu, X } from "lucide-react";
import { useAuth } from "../../contexts/useAuth";
import MenuDeroulant from "../ui/MenuDeroulant";
import { useDonnees } from "../../pages/conductor/outils";
import { ROLES, raccourcisPour, rubriquesPour } from "./menu";
import { useProjetActif } from "./projet";

const GERENT_LA_CAISSE = ["direction", "finances"];

export default function Sidebar({ replie = false, deplier = () => {} }) {
  const { deconnexion, utilisateur } = useAuth();
  const { pathname } = useLocation();
  const [ouvert, setOuvert] = useState(false); // menu en plein écran, sur téléphone seulement
  const role = utilisateur?.role || "";

  // Ce qui attend la personne : rechargé à chaque changement de page, pour que le compteur suive ses actions
  const aTraiter = useDonnees("decaissements/a-traiter/");
  const { recharger } = aTraiter;
  useEffect(() => { recharger(); }, [pathname, recharger]);
  const compteurs = { "/finances/requisitions": aTraiter.data?.length || 0 };

  const lien = ({ path, label, icon: Icone }, avecIcone) => (
    <NavLink key={path} to={path} className="menu-entree" title={replie ? label : undefined}>
      {avecIcone && <Icone size={16} strokeWidth={1.75} aria-hidden="true" />}
      <span className="menu-masque flex-1 truncate">{label}</span>
      {compteurs[path] > 0 && <span className="menu-compteur" aria-label={`${compteurs[path]} à traiter`}>{compteurs[path]}</span>}
      {path === "/finances/caisse" && GERENT_LA_CAISSE.includes(role) && <VoyantCaisse />}
    </NavLink>
  );

  return (
    <>
      {/* Un clic sur un lien referme le menu plein écran du téléphone */}
      <aside className={ouvert ? "menu ouvert" : "menu"} onClick={(e) => e.target.closest("a") && setOuvert(false)}>
        <div className="menu-tete">
          <div className="menu-logo" aria-hidden="true">IL</div>
          <div className="menu-masque min-w-0 leading-tight">
            <p className="truncate text-[13.5px] font-semibold text-foreground">Impact'Lab GDC</p>
            <p className="truncate text-[11.5px] text-muted-foreground">IMPACT'LAB 360</p>
          </div>
        </div>

        <ChoixProjet />

        <nav className="menu-nav" aria-label="Menu principal">
          <p className="menu-groupe">Plateforme</p>
          <NavLink to="/" end className="menu-entree" title={replie ? "Accueil" : undefined}>
            <House size={16} strokeWidth={1.75} aria-hidden="true" />
            <span className="menu-masque">Accueil</span>
          </NavLink>
          {/* Une rubrique réduite à un seul écran pour ce rôle devient un lien direct */}
          {rubriquesPour(role).map(({ label, icon: Icone, liens }) => {
            if (liens.length === 1) return lien(liens[0], true);
            const total = liens.reduce((somme, l) => somme + (compteurs[l.path] || 0), 0);
            return (
              <details key={label} open={liens.some(({ path }) => pathname === path || pathname.startsWith(`${path}/`))}>
                {/* Menu replié : un clic sur la rubrique déplie le menu et l'ouvre */}
                <summary title={replie ? label : undefined}
                  onClick={(e) => { if (replie) { e.preventDefault(); e.currentTarget.parentElement.open = true; deplier(); } }}>
                  <Icone size={16} strokeWidth={1.75} aria-hidden="true" />
                  <span className="menu-masque flex-1 truncate">{label}</span>
                  {total > 0 && <span className="menu-compteur" aria-label={`${total} à traiter`}>{total}</span>}
                  <ChevronRight className="menu-chevron" size={16} aria-hidden="true" />
                </summary>
                <div className="menu-sous">{liens.map((l) => lien(l, false))}</div>
              </details>
            );
          })}
        </nav>

        {/* Pied du menu : qui est connecté, et son menu de compte qui s'ouvre vers le haut */}
        <div className="menu-pied">
          <MenuDeroulant versLeHaut icone={null} title={replie ? "Mon compte" : undefined} style={{ display: "flex" }}
            libelle={<>
              <span className="initiales" aria-hidden="true">{(utilisateur?.nom || utilisateur?.username || "?").split(/\s+/).filter(Boolean).slice(0, 2).map((mot) => mot[0].toUpperCase()).join("")}</span>
              <span className="menu-masque min-w-0 flex-1 leading-tight">
                <span className="block truncate text-[13px] font-semibold text-foreground">{utilisateur?.nom || utilisateur?.username}</span>
                <span className="block truncate text-[11.5px] text-muted-foreground">{ROLES[role] || role}</span>
              </span>
              <ChevronsUpDown className="menu-masque" size={15} aria-hidden="true" />
              <span className="sr-only">Mon compte</span>
            </>}
          >
            <div className="border-b border-border px-3 py-2">
              <p className="text-sm font-semibold">{utilisateur?.nom || utilisateur?.username}</p>
              <p className="text-xs text-muted-foreground">{ROLES[role] || role}</p>
            </div>
            <button onClick={deconnexion}><LogOut size={16} aria-hidden="true" /> Se déconnecter</button>
          </MenuDeroulant>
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

/** Sélecteur du projet actif : il filtre les écrans Finances. */
function ChoixProjet() {
  const [projet, setProjet] = useProjetActif();
  const projets = useDonnees("decaissements/projets/");

  // Un projet supprimé ou un jeu de démonstration reconstruit laisse un identifiant périmé :
  // on revient alors à « tous les projets » au lieu de filtrer sur un projet qui n'existe plus.
  useEffect(() => {
    if (!projet || !projets.data) return;
    if (!projets.data.some((p) => String(p.id) === String(projet))) setProjet("");
  }, [projet, projets.data, setProjet]);

  return (
    <div className="menu-encart">
      <label htmlFor="projet-actif" className="sr-only">Projet actif</label>
      <select id="projet-actif" value={projet} onChange={(e) => setProjet(e.target.value)}
        className="h-8 w-full rounded-lg border border-input bg-card px-2 text-[13px] font-medium text-foreground shadow-[0_1px_2px_rgba(0,0,0,0.05)]">
        <option value="">Tous les projets</option>
        {(projets.data || []).map((p) => <option key={p.id} value={p.id}>{p.libelle}</option>)}
      </select>
    </div>
  );
}

/** Voyant de la caisse : vert dans les règles, orange sous le fonds ou au-dessus du plafond. */
function VoyantCaisse() {
  const caisse = useDonnees("decaissements/caisse/");
  if (!caisse.data) return null;
  const alerte = caisse.data.alertes.length > 0;
  return (
    <span className={alerte ? "voyant voyant-alerte" : "voyant"} role="img"
      aria-label={alerte ? caisse.data.alertes[0] : "Caisse dans les règles"} title={alerte ? caisse.data.alertes[0] : "Caisse dans les règles"} />
  );
}
