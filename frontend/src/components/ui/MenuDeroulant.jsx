import { useEffect, useRef, useState } from "react";
import { ChevronDown } from "lucide-react";

/** Bouton qui déroule un petit menu ; il se referme sur un choix, sur Échap ou sur un clic ailleurs. */
export default function MenuDeroulant({ libelle, style, children }) {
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
      <button type="button" aria-expanded={ouvert} onClick={() => setOuvert(!ouvert)}
        style={{ ...style, display: "inline-flex", alignItems: "center", gap: "8px" }}>
        {libelle}
        <ChevronDown size={15} aria-hidden="true" />
      </button>
      {ouvert && <div className="deroulant" onClick={() => setOuvert(false)}>{children}</div>}
    </div>
  );
}
