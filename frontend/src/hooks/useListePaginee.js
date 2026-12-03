import { useCallback, useEffect, useRef, useState } from "react";
import api from "../services/api";

export const TAILLE_PAGE = 25;

/**
 * Liste paginée par le serveur : une page à la fois, avec le total renvoyé par l'API.
 * L'état porte la requête qu'il décrit, ce qui donne l'indicateur de chargement sans
 * poser de state dans le corps de l'effet (même modèle que useDonnees).
 */
export default function useListePaginee(chemin, { params, taille = TAILLE_PAGE } = {}) {
  const filtres = JSON.stringify(params || {});
  const requete = JSON.stringify([chemin, filtres, taille]);
  const [page, setPage] = useState(1);
  const [etat, setEtat] = useState({ requete: null, page: 1, lignes: [], total: 0, erreur: "" });
  const [version, setVersion] = useState(0);
  // Numéro de la requête courante : une réponse dont l'identifiant n'est plus le
  // courant vient d'un filtre ou d'une page déjà quittés, on l'ignore.
  const idRequete = useRef(0);

  useEffect(() => {
    let actif = true;
    const identifiant = ++idRequete.current;
    const obsolete = () => !actif || identifiant !== idRequete.current;
    api.get(chemin, {
      params: { ...JSON.parse(filtres), page, page_size: taille },
      _sansPagination: true, // l'écran navigue lui-même : une page par requête
    })
      .then((res) => {
        if (obsolete()) return;
        const nombre = res.data?.count ?? 0;
        setEtat({ requete, page, lignes: res.data?.results || [], total: nombre, erreur: "" });
        // Une suppression peut vider la dernière page : on recule d'une page.
        const derniere = Math.max(1, Math.ceil(nombre / taille));
        if (page > derniere) setPage(derniere);
      })
      .catch((err) => {
        if (obsolete()) return;
        setEtat({
          requete,
          page,
          lignes: [],
          total: 0,
          erreur: err.response?.status === 403
            ? "Cette liste n'est pas ouverte à votre profil. Si vous en avez besoin, parlez-en à la direction."
            : "La liste n'a pas pu se charger. Vérifiez votre connexion, puis réessayez.",
        });
      });

    return () => { actif = false; };
  }, [chemin, filtres, requete, page, taille, version]);

  const recharger = useCallback(() => setVersion((v) => v + 1), []);

  const chargement = etat.requete !== requete || etat.page !== page;
  const pages = Math.max(1, Math.ceil(etat.total / taille));

  return {
    lignes: chargement ? [] : etat.lignes,
    total: etat.total,
    page,
    pages,
    chargement,
    erreur: chargement ? "" : etat.erreur,
    setPage: (demandee) => setPage(Math.min(Math.max(1, demandee), pages)),
    recharger,
  };
}
