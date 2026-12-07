import { Link } from "react-router-dom";
import { ClipboardCheck } from "lucide-react";
import { Badge } from "../../components/ui/Badge";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "../../components/ui/Card";
import { useProjetActif } from "../../components/layout/projet";
import { Etat } from "../conductor/ui";
import { dateFr, useDonnees } from "../conductor/outils";
import { fcfa } from "../planification/outils";
import { cn } from "../../lib/utils";

const STATUTS = {
  a_renseigner: "default", soumise: "warning", en_verification: "primary", a_regulariser: "warning", cloturee: "success",
};

// Fiche de suivi et de justification des dépenses (CDC trésorerie §8.5) : ce qui reste à justifier
export default function Justifications() {
  const [projet] = useProjetActif();
  const fiches = useDonnees("decaissements/fiches/", projet ? { projet } : undefined);

  return (
    <div className="mx-auto max-w-6xl">
      <div className="mb-5">
        <h1 className="text-[24px] font-semibold leading-tight tracking-[-0.015em]">Justifications</h1>
        <p className="mt-1 text-sm text-muted-foreground">
          Fiches de dépenses des décaissements payés : dépenses justifiées, décaissements complémentaires et retours de monnaie.
        </p>
      </div>

      <Etat ressource={fiches}>
        {(liste) => (
          <Card>
            <CardHeader>
              <CardTitle>Fiches de suivi</CardTitle>
              <CardDescription>{liste.length === 0 ? "Aucune fiche pour l'instant : elle s'ouvre depuis une demande payée." : `${liste.length} fiche(s).`}</CardDescription>
            </CardHeader>
            <CardContent className="p-0">
              {liste.length === 0 ? (
                <p className="px-6 pb-8 text-center text-sm text-muted-foreground">
                  <ClipboardCheck className="mx-auto mb-2 size-6" aria-hidden="true" />
                  Ouvrez la fiche depuis l'onglet Paiement d'une demande payée.
                </p>
              ) : (
                <div className="overflow-x-auto">
                  <table className="w-full text-sm">
                    <thead>
                      <tr className="border-b border-border text-left text-xs uppercase tracking-wide text-muted-foreground">
                        {["Fiche", "Demande", "Bénéficiaire", "Décaissé", "Justifié", "Reliquat", "Statut"].map((col) => (
                          <th key={col} className={cn("whitespace-nowrap px-4 py-3 font-semibold", ["Décaissé", "Justifié", "Reliquat"].includes(col) && "text-right")}>{col}</th>
                        ))}
                      </tr>
                    </thead>
                    <tbody>
                      {liste.map((fiche) => (
                        <tr key={fiche.id} className="border-b border-border/70 last:border-0">
                          <td className="whitespace-nowrap px-4 py-3">
                            <Link to={`/finances/justifications/${fiche.id}`} className="font-semibold text-primary hover:underline">{fiche.reference}</Link>
                            <span className="block text-xs text-muted-foreground">{dateFr(fiche.created_at)}</span>
                          </td>
                          <td className="px-4 py-3">
                            <Link to={`/finances/requisitions/${fiche.requisition}`} className="text-primary hover:underline">{fiche.requisition_reference}</Link>
                            <span className="block max-w-[18rem] truncate text-xs text-muted-foreground">{fiche.objet}</span>
                          </td>
                          <td className="whitespace-nowrap px-4 py-3">{fiche.beneficiaire}</td>
                          <td className="whitespace-nowrap px-4 py-3 text-right tabular-nums">{fcfa(fiche.decaisse)}</td>
                          <td className="whitespace-nowrap px-4 py-3 text-right tabular-nums">{fcfa(fiche.depenses_justifiees)}</td>
                          <td className={cn("whitespace-nowrap px-4 py-3 text-right font-semibold tabular-nums", fiche.reliquat > 0 && "text-warning")}>{fcfa(fiche.reliquat)}</td>
                          <td className="whitespace-nowrap px-4 py-3"><Badge variant={STATUTS[fiche.statut]}>{fiche.statut_libelle}</Badge></td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </CardContent>
          </Card>
        )}
      </Etat>
    </div>
  );
}
