import { useEffect, useRef, useState } from "react";
import { ChevronDown } from "lucide-react";

/** Bouton qui déroule un petit menu ; il se referme sur un choix, sur Échap ou sur un clic ailleurs.
 *  icone : le chevron du bouton (null pour aucun) ; versLeHaut : le menu s'ouvre au-dessus du bouton. */
export default function MenuDeroulant({ libelle, style, className, title, icone: Icone = ChevronDown, versLeHaut = false, children }) {
  const [ouvert, setOuvert] = useState(false);
  const ref = useRef(null);

  useEffect(() => {
    if (!ouvert) return undefined;
    const fermer = (e) => {
      if (e.key === "Escape" || (e.type === "mousedown" && !ref.current.contains(e.target))) setOuvert(false);
    };
    document.addEventListener("mousedown", fermer);
    document.addEventListener("keydown", fermer);
    return () => {
      document.removeEventListener("mousedown", fermer);
      document.removeEventListener("keydown", fermer);
    };
  }, [ouvert]);

  return (
    <div ref={ref} style={{ position: "relative" }}>
      <button type="button" aria-expanded={ouvert} onClick={() => setOuvert(!ouvert)} className={className} title={title}
        style={{ ...style, display: "inline-flex", alignItems: "center", gap: "8px" }}>
        {libelle}
        {Icone && <Icone size={15} aria-hidden="true" />}
      </button>
      {ouvert && <div className={versLeHaut ? "deroulant vers-le-haut" : "deroulant"} onClick={() => setOuvert(false)}>{children}</div>}
    </div>
  );
}
