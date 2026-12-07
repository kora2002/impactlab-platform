import { cn } from "../../lib/utils";

/** Onglets façon shadcn/ui (Tabs) : une pastille blanche sur fond gris marque l'onglet actif ; compteur facultatif. */
export function Onglets({ onglets, actif, onChange, label }) {
  return (
    <div role="tablist" aria-label={label} className="inline-flex h-9 max-w-full items-center gap-0.5 overflow-x-auto overflow-y-hidden rounded-lg bg-muted p-[3px]">
      {onglets.map((o) => (
        <button
          key={o.id}
          role="tab"
          aria-selected={o.id === actif}
          onClick={() => onChange(o.id)}
          className={cn("inline-flex h-full shrink-0 items-center gap-2 whitespace-nowrap rounded-md px-3 py-0 text-[13.5px] font-medium transition-colors",
            o.id === actif ? "bg-card text-foreground shadow-[0_1px_3px_rgba(0,0,0,0.1),0_1px_2px_rgba(0,0,0,0.06)]" : "bg-transparent text-muted-foreground hover:text-foreground")}
        >
          {o.libelle}
          {o.compte !== undefined && (
            <span className={cn("rounded-md px-1.5 text-[11.5px] tabular-nums", o.id === actif ? "bg-primary-soft text-primary" : "bg-card/70 text-muted-foreground")}>
              {o.compte}
            </span>
          )}
        </button>
      ))}
    </div>
  );
}
