// Libellés des entités (IMPACT'LAB 360, M22) ; les codes sont ceux de l'API.
export const TYPES = { siege: "Siège", regionale: "Représentation régionale", pays: "Représentation pays", antenne: "Antenne" };

/** Corps multipart sans les champs laissés vides (l'acte de création part avec le formulaire). */
export const formulaire = (champs) => {
  const corps = new FormData();
  Object.entries(champs).forEach(([cle, valeur]) => { if (valeur !== "" && valeur !== null && valeur !== undefined) corps.append(cle, valeur); });
  return corps;
};
