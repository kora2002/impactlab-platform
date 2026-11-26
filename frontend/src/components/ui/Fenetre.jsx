import { useEffect, useRef } from "react";
import { X } from "lucide-react";

/** Fenêtre modale sur le <dialog> natif : Échap, piège du focus et fond grisé viennent du navigateur. */
export default function Fenetre({ titre, onFermer, largeur = "520px", children }) {
  const ref = useRef(null);

  // « open » vérifié : en mode strict React rejoue l'effet, et un second showModal() lève une erreur
  // showModal() place le focus sur le premier bouton : on le rend au champ marqué data-autofocus s'il y en a un
  useEffect(() => {
    if (!ref.current.open) ref.current.showModal();
    ref.current.querySelector("[data-autofocus]")?.focus();
  }, []);

  return (
    <dialog ref={ref} className="fenetre" style={{ maxWidth: largeur }} onClose={onFermer} aria-labelledby="fenetre-titre">
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: "1rem", marginBottom: "1.25rem" }}>
        <h2 id="fenetre-titre" style={{ fontSize: "18px", fontWeight: "700", color: "var(--texte)" }}>{titre}</h2>
        <button type="button" onClick={onFermer} aria-label="Fermer" style={{ display: "flex", padding: "8px", background: "none", color: "var(--texte-doux)", borderRadius: "8px" }}>
          <X size={20} aria-hidden="true" />
        </button>
      </div>
      {children}
    </dialog>
  );
}
