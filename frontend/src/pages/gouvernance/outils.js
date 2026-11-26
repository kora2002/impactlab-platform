// Libellés de la gouvernance (mêmes codes que backend/apps/gouvernance/models.py)
export const TYPES_REUNION = { ordinaire: "Ordinaire", extraordinaire: "Extraordinaire" };
export const STATUTS_REUNION = { planifiee: "Planifiée", convoquee: "Convoquée", tenue: "Tenue et clôturée" };
export const PRESENCES = { non_pointe: "Non pointé", present: "Présent", represente: "Représenté", excuse: "Excusé", absent: "Absent" };
export const STATUTS_MANDAT = { actif: "Actif", provisoire: "Provisoire, à ratifier", demissionnaire: "Démissionnaire", termine: "Terminé" };
export const STATUTS_ACTION = { a_lancer: "À lancer", en_cours: "En cours", realisee: "Réalisée", abandonnee: "Abandonnée" };
export const TYPES_RESOLUTION = {
  comptes: "Approbation des comptes", quitus: "Quitus", election: "Élection", nomination: "Nomination",
  cotisation: "Cotisations", budget: "Budget", radiation: "Radiation", textes: "Modification des statuts ou du RI",
  autre: "Autre",
};
export const CHOIX = { pour: "Pour", contre: "Contre", abstention: "Abstention" };
export const NIVEAU_ALERTE = { "Échu": "rouge", "Moins d'un mois": "rouge", "Moins de 3 mois": "orange", "Moins de 6 mois": "orange" };
export const RESULTATS = {
  adoptee: ["vert", "Adoptée"], rejetee: ["rouge", "Rejetée"], non_votee: ["", "Non votée"],
};
