import {
  Banknote, BookOpen, Building2, FileBarChart, HandCoins, Landmark as Banque, Plane, Settings2, ClipboardList, Gauge, Compass, FilePenLine, Folder, FolderKanban, GraduationCap, Landmark,
  LayoutDashboard, ListTree, NotebookPen, Map as IconePlan, PiggyBank, Plug, Receipt, Scale, Store, TrendingUp, UserCog, Users, Wallet,
} from "lucide-react";

// Le rôle tel qu'on le dirait à un collègue, pas son code technique
export const ROLES = {
  direction: "Direction", responsable: "Responsable de programme", merl: "Suivi-évaluation",
  finances: "Finances", terrain: "Équipe terrain",
};

const EQUIPES = ["direction", "merl", "responsable", "terrain"];
const PILOTAGE = ["direction", "merl", "responsable", "finances"];

// Rubriques calquées sur les blocs du cahier des charges IMPACT'LAB 360 ; chaque lien porte les rôles qui y ont accès.
const RUBRIQUES = [
  { label: "Gouvernance", icon: Landmark, liens: [
    { path: "/gouvernance", label: "Gouvernance", icon: Landmark, roles: ["direction"] },
  ] },
  { label: "Planification", icon: IconePlan, liens: [
    { path: "/planification", label: "Plan stratégique", icon: IconePlan, roles: PILOTAGE },
    { path: "/projets", label: "Projets", icon: FolderKanban, roles: PILOTAGE },
    { path: "/programmes", label: "Programmes", icon: ClipboardList, roles: EQUIPES },
  ] },
  { label: "Finances", icon: Wallet, liens: [
    { path: "/finances/cockpit", label: "Cockpit", icon: Gauge, roles: ["direction", "finances"] },
    { path: "/finances/requisitions", label: "Réquisitions", icon: Receipt, roles: [...EQUIPES, "finances"] },
    { path: "/finances/budgets", label: "Budgets des projets", icon: PiggyBank, roles: PILOTAGE },
    { path: "/finances/fournisseurs", label: "Fournisseurs", icon: Store, roles: ["direction", "finances"] },
    { path: "/finances/recettes", label: "Recettes", icon: HandCoins, roles: ["direction", "finances"] },
    { path: "/finances/missions", label: "Missions", icon: Plane, roles: [...EQUIPES, "finances"] },
    { path: "/finances/tresorerie", label: "Trésorerie", icon: Banque, roles: ["direction", "finances"] },
    { path: "/finances/caisse", label: "Caisse", icon: Banknote, roles: ["direction", "finances"] },
    { path: "/financements", label: "Financements", icon: Wallet, roles: ["direction", "finances"] },
  ] },
  { label: "Comptabilité", icon: BookOpen, liens: [
    { path: "/comptabilite/ecritures", label: "Écritures", icon: NotebookPen, roles: ["direction", "finances"] },
    { path: "/comptabilite/editions", label: "Balance et grand livre", icon: Scale, roles: ["direction", "finances"] },
    { path: "/comptabilite/etats", label: "États financiers", icon: FileBarChart, roles: ["direction", "finances"] },
    { path: "/comptabilite/schemas", label: "Schémas comptables", icon: Settings2, roles: ["direction", "finances"] },
    { path: "/comptabilite/plan", label: "Plan comptable", icon: ListTree, roles: ["direction", "finances"] },
  ] },
  { label: "Accompagnement", icon: Users, liens: [
    { path: "/beneficiaires", label: "Bénéficiaires", icon: Users, roles: EQUIPES },
    { path: "/inscriptions", label: "Inscriptions", icon: FilePenLine, roles: EQUIPES },
    { path: "/structures", label: "Structures", icon: Building2, roles: ["direction", "merl", "terrain"] },
    { path: "/academy", label: "Academy", icon: GraduationCap, roles: EQUIPES },
  ] },
  { label: "Impact", icon: TrendingUp, liens: [
    { path: "/impact", label: "Tableau de bord", icon: LayoutDashboard, roles: ["direction", "merl"] },
    { path: "/suivi", label: "Suivi d'insertion", icon: TrendingUp, roles: ["direction", "merl"] },
    { path: "/conductor", label: "Suivi Conductor", icon: Compass, roles: ["direction", "merl", "responsable"] },
  ] },
  { label: "Ressources", icon: Folder, liens: [
    { path: "/documents", label: "Documents", icon: Folder, roles: [...EQUIPES, "finances"] },
  ] },
  { label: "Administration", icon: Plug, liens: [
    { path: "/equipe", label: "Équipe", icon: UserCog, roles: ["direction"] },
    { path: "/connecteurs", label: "Connecteurs", icon: Plug, roles: ["direction"] },
  ] },
];

/** Les rubriques qu'un rôle voit, sans les liens qui ne lui sont pas ouverts. */
export const rubriquesPour = (role) => RUBRIQUES
  .map((rubrique) => ({ ...rubrique, liens: rubrique.liens.filter((lien) => lien.roles.includes(role)) }))
  .filter((rubrique) => rubrique.liens.length);

// Les écrans du quotidien, par ordre d'usage : barre du téléphone et accès rapides de l'accueil
const QUOTIDIEN = ["/finances/cockpit", "/beneficiaires", "/finances/requisitions", "/inscriptions", "/projets", "/financements", "/conductor", "/planification", "/documents"];

export const raccourcisPour = (role, nombre) => {
  const liens = rubriquesPour(role).flatMap((rubrique) => rubrique.liens);
  return QUOTIDIEN.map((path) => liens.find((lien) => lien.path === path)).filter(Boolean).slice(0, nombre);
};

/** Fil d'Ariane d'une adresse : rubrique, écran (avec son lien), puis la fiche ouverte s'il y en a une. */
export function filAriane(pathname) {
  if (pathname === "/") return [{ label: "Accueil" }];
  let trouve = null;
  for (const rubrique of RUBRIQUES) {
    for (const lien of rubrique.liens) {
      const correspond = pathname === lien.path || pathname.startsWith(`${lien.path}/`);
      if (correspond && (!trouve || lien.path.length > trouve.lien.path.length)) trouve = { rubrique, lien };
    }
  }
  if (!trouve) return [{ label: "Accueil", path: "/" }];
  const { rubrique, lien } = trouve;
  const fil = rubrique.label === lien.label ? [] : [{ label: rubrique.label }];
  fil.push({ label: lien.label, path: lien.path });
  if (pathname !== lien.path) fil.push({ label: pathname.endsWith("/nouvelle") ? "Nouvelle" : "Fiche" });
  return fil;
}
