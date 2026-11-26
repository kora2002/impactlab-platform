import { cn } from "../../lib/utils";

/** Onglets façon shadcn/ui : une rangée de boutons role="tab", avec un compteur facultatif. */
export function Onglets({ onglets, actif, onChange, label }) {
  return (
    <div role="tablist" aria-label={label} className="flex gap-1 overflow-x-auto overflow-y-hidden border-b border-border">
      {onglets.map((o) => (
        <button
          key={o.id}
          role="tab"
          aria-selected={o.id === actif}
          onClick={() => onChange(o.id)}
          className={cn("-mb-px inline-flex shrink-0 items-center gap-2 whitespace-nowrap rounded-none border-b-2 bg-transparent px-3 pb-2.5 pt-1 text-sm font-semibold transition-colors",
            o.id === actif ? "border-primary text-foreground" : "border-transparent text-muted-foreground hover:text-foreground")}
        >
          {o.libelle}
          {o.compte !== undefined && (
            <span className={cn("rounded-full px-1.5 text-xs tabular-nums", o.id === actif ? "bg-secondary text-secondary-foreground" : "bg-muted text-muted-foreground")}>
              {o.compte}
            </span>
          )}
        </button>
      ))}
    </div>
  );
}
