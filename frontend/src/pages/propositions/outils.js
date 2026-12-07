// Libellés, droits et règles d'affichage des propositions (IMPACT'LAB 360, M29) ; les codes sont ceux de l'API.
export const ROLES_REDACTION = ["direction", "responsable", "merl", "finances"];
export const ROLES_VALIDATION = ["direction", "responsable"];  // valident les sections, tiennent modèles et bibliothèque
export const ROLES_ETAPE = { programmes: ["responsable", "direction"], raf: ["finances", "direction"], de: ["direction"] };

export const STATUTS = {
  redaction: "En rédaction", programmes: "Chez le Responsable Programmes", raf: "Chez le RAF", de: "Chez la DE",
  validee: "Validée, à soumettre", soumise: "Soumise au bailleur", retenue: "Retenue", rejetee: "Rejetée", abandonnee: "Abandonnée",
};
export const NIVEAU_STATUT = { redaction: "", programmes: "orange", raf: "orange", de: "orange", validee: "vert", soumise: "orange", retenue: "vert", rejetee: "rouge", abandonnee: "" };
export const TYPES = { complete: "Proposition complète", note: "Note conceptuelle" };
export const DEVISES = { XOF: "FCFA", EUR: "Euro", USD: "Dollar US" };
export const UNITES = { mots: "mots", caracteres: "caractères" };
export const CATEGORIES_BUDGET = {
  personnel: "Personnel", honoraires: "Honoraires et consultants", activites: "Activités", equipements: "Équipements",
  deplacements: "Déplacements", fonctionnement: "Fonctionnement", autre: "Autre",
};
export const CATEGORIES_CONTENU = {
  presentation: "Présentation institutionnelle", chiffres: "Chiffres clés", references: "Références de projets", cv: "CV",
  methodologie: "Méthodologies", politiques: "Politiques et pièces institutionnelles", autre: "Autre",
};

// Même règle que le serveur : mots séparés par des espaces, ou longueur du texte
export const compter = (texte, unite) => (unite === "caracteres" ? texte.length : texte.split(/\s+/).filter(Boolean).length);
