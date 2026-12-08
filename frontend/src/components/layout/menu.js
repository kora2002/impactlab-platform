import {
  Accessibility, Banknote, BookOpen, Briefcase, Building2, FileBarChart, FileSignature, Gift, HandCoins, HandHeart, Handshake, Landmark as Banque, Package, Plane, Settings2, ClipboardCheck, ClipboardList, Gauge, Compass, FilePenLine, Folder, FolderKanban, GraduationCap, IdCard, Landmark,
  LayoutDashboard, ListTree, Network, NotebookPen, Map as IconePlan, PiggyBank, Plug, Radar, Receipt, Scale, ShieldAlert, ShieldCheck, Sprout, Store, Target, TrendingUp, UserCheck, UserCog, Users, Wallet,
  Workflow, Waypoints, ChartColumnBig,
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
    { path: "/pilotage", label: "Pilotage", icon: ChartColumnBig, roles: PILOTAGE },
    { path: "/gouvernance", label: "Gouvernance", icon: Landmark, roles: ["direction"] },
    { path: "/membres", label: "Membres", icon: IdCard, roles: ["direction", "finances"] },
    { path: "/ethique", label: "Éthique et alertes", icon: ShieldCheck, roles: [...EQUIPES, "finances"] },
    { path: "/entites", label: "Entités et représentations", icon: Network, roles: PILOTAGE },
    { path: "/procedures", label: "Procédures et circuits", icon: Workflow, roles: [...EQUIPES, "finances"] },
  ] },
  { label: "Planification", icon: IconePlan, liens: [
    { path: "/planification", label: "Plan stratégique", icon: IconePlan, roles: PILOTAGE },
    { path: "/projets", label: "Projets", icon: FolderKanban, roles: PILOTAGE },
    { path: "/programmes", label: "Programmes", icon: ClipboardList, roles: EQUIPES },
  ] },
  { label: "Finances", icon: Wallet, liens: [
    { path: "/finances/cockpit", label: "Cockpit", icon: Gauge, roles: ["direction", "finances"] },
    { path: "/finances/requisitions", label: "Réquisitions", icon: Receipt, roles: [...EQUIPES, "finances"] },
    { path: "/finances/justifications", label: "Justifications", icon: ClipboardCheck, roles: [...EQUIPES, "finances"] },
    { path: "/finances/etat-justifications", label: "État des justifications", icon: FileBarChart, roles: ["direction", "finances"] },
    { path: "/finances/budgets", label: "Budgets des projets", icon: PiggyBank, roles: PILOTAGE },
    { path: "/finances/fournisseurs", label: "Fournisseurs", icon: Store, roles: ["direction", "finances"] },
    { path: "/finances/recettes", label: "Recettes", icon: HandCoins, roles: ["direction", "finances"] },
    { path: "/dons", label: "Dons", icon: Gift, roles: ["direction", "finances"] },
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
    { path: "/suivi-evaluation", label: "Suivi-évaluation", icon: Target, roles: PILOTAGE },
    { path: "/inclusion", label: "Genre et inclusion", icon: Accessibility, roles: ["direction", "merl", "responsable"] },
    { path: "/risques", label: "Risques", icon: ShieldAlert, roles: PILOTAGE },
    { path: "/mesure-impact", label: "Impact et ROI", icon: Sprout, roles: PILOTAGE },
  ] },
  { label: "Mobilisation des ressources", icon: FileSignature, liens: [
    { path: "/opportunites", label: "Appels et opportunités", icon: Radar, roles: PILOTAGE },
    { path: "/propositions", label: "Propositions", icon: FileSignature, roles: PILOTAGE },
    { path: "/partenariats", label: "Partenariats et conventions", icon: Handshake, roles: PILOTAGE },
  ] },
  { label: "Ressources", icon: Folder, liens: [
    { path: "/benevoles", label: "Bénévoles", icon: HandHeart, roles: PILOTAGE },
    { path: "/personnel", label: "Personnel", icon: Briefcase, roles: [...EQUIPES, "finances"] },
    { path: "/consultants", label: "Consultants", icon: UserCheck, roles: PILOTAGE },
    { path: "/documents", label: "Documents", icon: Folder, roles: [...EQUIPES, "finances"] },
    { path: "/logistique", label: "Logistique", icon: Package, roles: [...EQUIPES, "finances"] },
  ] },
  { label: "Administration", icon: Plug, liens: [
    { path: "/equipe", label: "Équipe", icon: UserCog, roles: ["direction"] },
    { path: "/connecteurs", label: "Connecteurs", icon: Plug, roles: ["direction"] },
    { path: "/integrations", label: "Intégrations et portail", icon: Waypoints, roles: ["direction", "finances"] },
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
