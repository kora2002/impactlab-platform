// Éthique, alertes et conflits d'intérêts (IMPACT'LAB 360, module M21) : libellés partagés par les écrans.
export const CATEGORIES = {
  fraude: "Fraude ou corruption", peas: "Exploitation, abus ou harcèlement sexuels", harcelement: "Harcèlement moral",
  discrimination: "Discrimination", conflit: "Conflit d'intérêts", securite: "Atteinte à la sécurité des personnes", autre: "Autre manquement",
};
export const STATUTS = {
  recue: ["Reçue", "orange"], accusee: ["Réception accusée", "orange"], enquete: ["En enquête", "orange"],
  conclue: ["Conclusions rendues", ""], decidee: ["Décision prise", ""], close: ["Close", "vert"],
};
export const NIVEAUX = { 1: "1 — mineur", 2: "2 — modéré", 3: "3 — grave", 4: "4 — très grave", 5: "5 — tolérance zéro" };
export const QUALITES = { referent: "Référent éthique", comite: "Membre du comité d'éthique" };
export const QUALITES_AUDITION = { temoin: "Témoin", mis_en_cause: "Personne mise en cause", lanceur: "Lanceur d'alerte", autre: "Autre" };
export const DOCUMENTS = { code: "Code éthique", peas: "Politique PEAS" };
export const THEMES = {
  peas: "Protection contre l'exploitation et les abus sexuels", ethique: "Éthique et déontologie",
  corruption: "Lutte contre la fraude et la corruption", autre: "Autre",
};
export const FORMATS = ".pdf,.jpg,.jpeg,.png,.doc,.docx,.txt,.mp3,.m4a,.ogg,.wav,.mp4";

export const dateHeure = (v) => (v ? new Date(v).toLocaleString("fr-FR", { dateStyle: "short", timeStyle: "short" }) : "—");

// Le canal public renvoie le message de limite d'envoi en anglais : on le dit en clair
export const erreurPublique = (err, messageErreur) => (err.response?.status === 429
  ? "Trop d'envois depuis cette connexion : réessayez dans une heure." : messageErreur(err));

// Corps multipart : valeurs vides omises, fichiers sous la même clé
export function corpsMultipart(champs, fichiers = [], cle = "fichiers") {
  const corps = new FormData();
  Object.entries(champs).forEach(([nom, valeur]) => valeur !== "" && valeur !== null && corps.append(nom, valeur));
  fichiers.forEach((fichier) => corps.append(cle, fichier));
  return corps;
}
export const MULTIPART = { headers: { "Content-Type": "multipart/form-data" } };
