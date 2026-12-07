import { cn } from "../../lib/utils";

/** Navigation entre les pages d'une liste paginée par le serveur, avec le total. */
export default function Pagination({ page, pages, total, taille, libelle = "élément", onChange, className }) {
  if (!total) return null;

  const debut = (page - 1) * taille + 1;
  const fin = Math.min(page * taille, total);
  const numeros = Array.from({ length: pages }, (_, i) => i + 1)
    .filter((p) => p === 1 || p === pages || Math.abs(p - page) <= 1);

  const bouton = "inline-flex h-8 min-w-8 items-center justify-center rounded-md bg-transparent px-2 text-[13px] font-medium text-foreground hover:bg-muted disabled:cursor-not-allowed disabled:opacity-40";
  const courant = "inline-flex h-8 min-w-8 items-center justify-center rounded-md border border-border bg-card px-2 text-[13px] font-medium text-foreground shadow-[0_1px_2px_rgba(0,0,0,0.05)]";

  return (
    <nav
      aria-label="Pagination"
      className={cn("no-print flex flex-wrap items-center justify-between gap-3 border-t border-border px-4 py-3", className)}
    >
      <p className="text-xs text-muted-foreground">
        {debut} à {fin} sur {total} {libelle}{total > 1 ? "s" : ""} · page {page} sur {pages}
      </p>
      <div className="flex items-center gap-1">
        <button type="button" className={bouton} onClick={() => onChange(page - 1)} disabled={page <= 1} aria-label="Page précédente">
          Précédent
        </button>
        {numeros.map((p, i) => (
          <span key={p} className="flex items-center gap-1">
            {i > 0 && numeros[i - 1] !== p - 1 && <span className="px-1 text-muted-foreground">…</span>}
            {p === page ? (
              <span className={courant} aria-current="page">{p}</span>
            ) : (
              <button type="button" className={bouton} onClick={() => onChange(p)} aria-label={`Page ${p}`}>{p}</button>
            )}
          </span>
        ))}
        <button type="button" className={bouton} onClick={() => onChange(page + 1)} disabled={page >= pages} aria-label="Page suivante">
          Suivant
        </button>
      </div>
    </nav>
  );
}
