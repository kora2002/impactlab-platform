import { ETAPES, etapeCourante } from "./outils";
import { cn } from "../../lib/utils";

/** Les 9 étapes du circuit en pastilles : vert franchie, bleu en cours, gris à venir ; le libellé est lu par les lecteurs d'écran. */
export function MiniFrise({ statut }) {
  const etape = etapeCourante({ statut });
  const finie = etape === ETAPES.length - 1;
  const libelle = etape < 0 ? "Demande rejetée" : `Étape ${etape + 1} sur ${ETAPES.length} : ${ETAPES[etape]}`;
  return (
    <span className="flex items-center gap-1" role="img" aria-label={libelle} title={libelle}>
      {ETAPES.map((nom, i) => (
        <span key={nom} className={cn("size-2 shrink-0 rounded-full",
          etape < 0 ? "bg-destructive/35"
            : i < etape || finie ? "bg-success"
              : i === etape ? "bg-primary ring-2 ring-primary/25"
                : "bg-muted-foreground/25")} />
      ))}
    </span>
  );
}

/** Rond aux initiales d'une personne. */
export function Initiales({ nom, className }) {
  const lettres = (nom || "").split(/\s+/).filter(Boolean).slice(0, 2).map((mot) => mot[0].toUpperCase()).join("");
  return (
    <span className={cn("flex size-8 shrink-0 items-center justify-center rounded-full bg-secondary text-xs font-bold text-secondary-foreground", className)} aria-hidden="true">
      {lettres}
    </span>
  );
}
