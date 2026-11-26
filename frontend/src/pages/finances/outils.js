// Aides partagées des écrans Finances

export const STATUTS = {
  brouillon: { libelle: "Brouillon", variant: "default" },
  soumise:   { libelle: "À vérifier", variant: "warning" },
  verifiee:  { libelle: "À approuver", variant: "primary" },
  approuvee: { libelle: "Approuvée", variant: "success" },
  rejetee:   { libelle: "Rejetée", variant: "destructive" },
};

// Les étapes du circuit telles que l'écran les montre (lot D1 : jusqu'à l'approbation)
export const ETAPES = ["Demande", "Vérification finance", "Approbation", "Approuvée"];
export const ETAPE_DU_STATUT = { brouillon: 0, soumise: 1, verifiee: 2, approuvee: 3, rejetee: -1 };

export const VOIENT_LES_BUDGETS = ["direction", "finances", "responsable", "merl"];
export const GERENT_LES_BUDGETS = ["direction", "finances"];

/** « 2026-12 » → « déc. 2026 » */
export function moisFr(cle) {
  const [annee, mois] = cle.split("-").map(Number);
  return new Date(annee, mois - 1, 1).toLocaleDateString("fr-FR", { month: "short", year: "numeric" });
}

/** Mois en cours au format de <input type="month"> */
export const moisCourant = () => new Date().toISOString().slice(0, 7);

/** Montant d'une ligne de besoin et échéancier mensuel, calculés comme côté serveur (regles.echeancier). */
export const montantBesoin = (b) => (Number(b.quantite) || 0) * (Number(b.prix_unitaire) || 0) * (Number(b.nb_mois) || 0);

export function echeancier(besoins) {
  const total = {};
  for (const b of besoins) {
    if (!b.premier_mois) continue;
    let [annee, mois] = b.premier_mois.slice(0, 7).split("-").map(Number);
    for (let i = 0; i < (Number(b.nb_mois) || 0); i += 1) {
      const cle = `${annee}-${String(mois).padStart(2, "0")}`;
      total[cle] = (total[cle] || 0) + (Number(b.quantite) || 0) * (Number(b.prix_unitaire) || 0);
      [annee, mois] = mois === 12 ? [annee + 1, 1] : [annee, mois + 1];
    }
  }
  return Object.fromEntries(Object.entries(total).sort());
}

/** Message lisible d'une erreur de l'API, y compris les erreurs imbriquées des lignes de besoin. */
export function messageErreur(err) {
  const data = err.response?.data;
  if (!data) return "Le serveur ne répond pas. Vérifiez votre connexion, puis réessayez.";
  if (err.response.status === 403) return "Cette action n'est pas ouverte à votre profil.";
  const textes = [];
  const parcourir = (v) => {
    if (typeof v === "string") textes.push(v);
    else if (Array.isArray(v)) v.forEach(parcourir);
    else if (v && typeof v === "object") Object.values(v).forEach(parcourir);
  };
  parcourir(data);
  return textes.join(" ") || "L'opération n'a pas abouti.";
}
