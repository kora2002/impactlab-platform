import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { Plus } from "lucide-react";
import { Badge } from "../../components/ui/Badge";
import { Button } from "../../components/ui/Button";
import { Card, CardContent } from "../../components/ui/Card";
import { Etat } from "../conductor/ui";
import { dateFr, pluriel, useDonnees } from "../conductor/outils";
import { fcfa } from "../planification/outils";
import { STATUTS } from "./outils";
import { cn } from "../../lib/utils";
import { useProjetActif } from "../../components/layout/projet";

const FILTRES = [["", "Toutes"], ["soumise", "À vérifier"], ["verifiee", "Mise en concurrence"], ["offre_retenue", "À approuver"],
  ["approuvee", "Approuvées"], ["facturee", "À payer"], ["payee", "Payées"],
  ["brouillon", "Brouillons"], ["rejetee", "Rejetées"]];

// Liste des réquisitions : chacun voit les siennes, la direction et les finances voient tout (règle côté serveur)
export default function Requisitions() {
  const navigate = useNavigate();
  const [statut, setStatut] = useState("");
  const [projet] = useProjetActif();
  const ressource = useDonnees("decaissements/requisitions/", { ...(statut && { statut }), ...(projet && { projet }) });

  return (
    <div className="mx-auto max-w-6xl">
      <div className="mb-5 flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold leading-tight">Réquisitions</h1>
          <p className="mt-1 text-sm text-muted-foreground">Les demandes de décaissement, de la demande à l'approbation.</p>
        </div>
        <Button onClick={() => navigate("/finances/requisitions/nouvelle")}><Plus aria-hidden="true" /> Nouvelle réquisition</Button>
      </div>

      <div className="mb-4 flex flex-wrap gap-2" role="group" aria-label="Filtrer par statut">
        {FILTRES.map(([code, libelle]) => (
          <button
            key={code}
            onClick={() => setStatut(code)}
            aria-pressed={statut === code}
            className={cn("h-8 rounded-full border px-3.5 py-0 text-[13px] font-semibold transition-colors",
              statut === code ? "border-primary bg-primary text-primary-foreground" : "border-border bg-card text-muted-foreground hover:bg-accent")}
          >
            {libelle}
          </button>
        ))}
      </div>

      <Card>
        <CardContent className="p-0">
          <Etat ressource={ressource}>
            {(requisitions) => (requisitions.length === 0 ? (
              <div className="px-6 py-14 text-center">
                <p className="font-semibold">{statut ? "Aucune demande à ce statut." : "Aucune réquisition pour l'instant."}</p>
                <p className="mt-1 text-sm text-muted-foreground">Une réquisition décrit le besoin et son coût estimé ; l'équipe finance l'impute ensuite sur le budget du projet.</p>
              </div>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-sm">
                  <thead>
                    <tr className="border-b border-border text-left text-xs uppercase tracking-wide text-muted-foreground">
                      {["Référence", "Objet", "Projet", "Demandeur", "Montant (FCFA)", "Statut", "Créée le"].map((col) => (
                        <th key={col} className={cn("whitespace-nowrap px-4 py-3 font-semibold", col.startsWith("Montant") && "text-right")}>{col}</th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {requisitions.map((r) => (
                      <tr key={r.id} className="border-b border-border/70 last:border-0">
                        <td className="whitespace-nowrap px-4 py-3">
                          <Link to={`/finances/requisitions/${r.id}`} className="font-semibold text-primary underline-offset-2 hover:underline">{r.reference}</Link>
                        </td>
                        <td className="px-4 py-3">{r.objet}</td>
                        <td className="px-4 py-3 text-muted-foreground">{r.projet_libelle}</td>
                        <td className="whitespace-nowrap px-4 py-3">{r.demandeur_nom}</td>
                        <td className="whitespace-nowrap px-4 py-3 text-right font-semibold tabular-nums">{fcfa(r.total)}</td>
                        <td className="px-4 py-3"><Badge variant={STATUTS[r.statut]?.variant}>{r.statut_libelle}</Badge></td>
                        <td className="whitespace-nowrap px-4 py-3 text-muted-foreground">{dateFr(r.created_at)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
                <p className="px-4 py-3 text-xs text-muted-foreground">{pluriel(requisitions.length, "demande")}</p>
              </div>
            ))}
          </Etat>
        </CardContent>
      </Card>
    </div>
  );
}
