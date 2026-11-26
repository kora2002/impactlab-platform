import { useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { Plus, Search } from "lucide-react";
import { Badge } from "../../components/ui/Badge";
import { Button } from "../../components/ui/Button";
import { Card, CardContent } from "../../components/ui/Card";
import { Onglets } from "../../components/ui/Onglets";
import { useProjetActif } from "../../components/layout/projet";
import { Etat } from "../conductor/ui";
import { pluriel, useDonnees } from "../conductor/outils";
import { fcfa } from "../planification/outils";
import { Initiales, MiniFrise } from "./Frise";
import { ETAPES, etapeCourante } from "./outils";
import { cn } from "../../lib/utils";

// Onglets par étape du circuit ; « À traiter » regroupe ce qui attend la personne connectée
const ONGLETS = [
  ["moi", "À traiter", null],
  ["toutes", "Toutes", () => true],
  ["verification", "À vérifier", (r) => r.statut === "soumise"],
  ["concurrence", "Mise en concurrence", (r) => r.statut === "verifiee"],
  ["approbation", "À approuver", (r) => r.statut === "offre_retenue"],
  ["achat", "Achat en cours", (r) => ["approuvee", "commandee", "receptionnee"].includes(r.statut)],
  ["paiement", "À payer", (r) => r.statut === "facturee"],
  ["payees", "Payées", (r) => r.statut === "payee"],
  ["brouillons", "Brouillons", (r) => r.statut === "brouillon"],
  ["rejetees", "Rejetées", (r) => r.statut === "rejetee"],
];

const age = (iso) => {
  const jours = Math.floor((Date.now() - new Date(iso).getTime()) / 86_400_000);
  return jours <= 0 ? "aujourd'hui" : `${jours} j`;
};

// Liste des réquisitions : chacun voit les siennes, la direction et les finances voient tout (règle côté serveur)
export default function Requisitions() {
  const navigate = useNavigate();
  const [params, setParams] = useSearchParams();
  const [recherche, setRecherche] = useState("");
  const [projet] = useProjetActif();
  const ressource = useDonnees("decaissements/requisitions/", projet ? { projet } : undefined);
  const aTraiter = useDonnees("decaissements/a-traiter/");
  const pourMoi = new Set((aTraiter.data || []).map((r) => r.id));

  const toutes = ressource.data || [];
  const filtres = Object.fromEntries(ONGLETS.map(([id, , garder]) => [id, garder || ((r) => pourMoi.has(r.id))]));
  const comptes = Object.fromEntries(ONGLETS.map(([id]) => [id, toutes.filter(filtres[id]).length]));
  // Par défaut, ce qui attend la personne ; sinon toutes les demandes
  const actif = params.get("onglet") || (comptes.moi ? "moi" : "toutes");
  const onglets = ONGLETS.filter(([id]) => ["moi", "toutes"].includes(id) || comptes[id] || id === actif)
    .map(([id, libelle]) => ({ id, libelle, compte: comptes[id] }));

  const terme = recherche.trim().toLowerCase();
  const visibles = toutes.filter(filtres[actif] || filtres.toutes)
    .filter((r) => !terme || [r.reference, r.objet, r.demandeur_nom].some((v) => v.toLowerCase().includes(terme)));

  return (
    <div className="mx-auto max-w-6xl">
      <div className="mb-5 flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold leading-tight">Réquisitions</h1>
          <p className="mt-1 text-sm text-muted-foreground">Les demandes de décaissement, de la demande au paiement.</p>
        </div>
        <Button onClick={() => navigate("/finances/requisitions/nouvelle")}><Plus aria-hidden="true" /> Nouvelle réquisition</Button>
      </div>

      <Card>
        <div className="flex flex-wrap items-end justify-between gap-3 px-4 pt-3">
          <div className="min-w-0 flex-1">
            <Onglets label="Étapes du circuit" onglets={onglets} actif={actif} onChange={(id) => setParams({ onglet: id })} />
          </div>
          <label className="relative mb-2 w-full sm:w-60">
            <span className="sr-only">Rechercher une réquisition</span>
            <Search className="pointer-events-none absolute left-2.5 top-1/2 size-4 -translate-y-1/2 text-muted-foreground" aria-hidden="true" />
            <input type="search" value={recherche} onChange={(e) => setRecherche(e.target.value)} placeholder="Référence, objet, demandeur"
              className="h-9 w-full rounded-md border border-input bg-card pl-8 pr-3 text-sm" />
          </label>
        </div>
        <CardContent className="p-0">
          <Etat ressource={ressource}>
            {() => (visibles.length === 0 ? (
              <div className="px-6 py-14 text-center">
                <p className="font-semibold">
                  {terme ? "Aucune demande ne correspond à cette recherche." : actif === "moi" ? "Rien ne vous attend pour le moment." : toutes.length ? "Aucune demande à cette étape." : "Aucune réquisition pour l'instant."}
                </p>
                <p className="mt-1 text-sm text-muted-foreground">Une réquisition décrit le besoin et son coût estimé ; l'équipe finance l'impute ensuite sur le budget du projet.</p>
              </div>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-sm">
                  <thead>
                    <tr className="border-b border-border text-left text-xs uppercase tracking-wide text-muted-foreground">
                      <th className="px-4 py-3 font-semibold">Demande</th>
                      <th className="px-4 py-3 font-semibold">Demandeur</th>
                      <th className="px-4 py-3 font-semibold">Avancement</th>
                      <th className="whitespace-nowrap px-4 py-3 text-right font-semibold">Montant (FCFA)</th>
                      <th className="px-4 py-3 text-right font-semibold">Âge</th>
                    </tr>
                  </thead>
                  <tbody>
                    {visibles.map((r) => {
                      const etape = etapeCourante(r);
                      return (
                        <tr key={r.id} className={cn("border-b border-border/70 last:border-0", pourMoi.has(r.id) && "bg-warning-soft/40")}>
                          <td className="max-w-80 px-4 py-3">
                            <Link to={`/finances/requisitions/${r.id}`} className="font-semibold text-primary underline-offset-2 hover:underline">{r.reference}</Link>
                            <span className="block truncate text-muted-foreground" title={r.objet}>{r.objet}</span>
                          </td>
                          <td className="px-4 py-3">
                            <span className="flex items-center gap-2 whitespace-nowrap"><Initiales nom={r.demandeur_nom} className="size-7" />{r.demandeur_nom}</span>
                          </td>
                          <td className="px-4 py-3">
                            <MiniFrise statut={r.statut} />
                            <span className="mt-1 flex items-center gap-1.5 whitespace-nowrap text-xs text-muted-foreground">
                              {etape >= 0 ? ETAPES[etape] : <Badge variant="destructive">Rejetée</Badge>}
                              {pourMoi.has(r.id) && <Badge variant="warning">Pour vous</Badge>}
                            </span>
                          </td>
                          <td className="whitespace-nowrap px-4 py-3 text-right font-semibold tabular-nums">{fcfa(r.total)}</td>
                          <td className="whitespace-nowrap px-4 py-3 text-right text-muted-foreground">{age(r.created_at)}</td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
                <p className="px-4 py-3 text-xs text-muted-foreground">
                  {pluriel(visibles.length, "demande")}{projet ? " · projet actif seulement" : ""}
                  {" · "}<span className="inline-flex items-center gap-1">légende : <MiniLegende /></span>
                </p>
              </div>
            ))}
          </Etat>
        </CardContent>
      </Card>
    </div>
  );
}

function MiniLegende() {
  return (
    <>
      <span className="inline-block size-2 rounded-full bg-success" aria-hidden="true" /> franchie
      <span className="ml-1.5 inline-block size-2 rounded-full bg-primary" aria-hidden="true" /> en cours
      <span className="ml-1.5 inline-block size-2 rounded-full bg-muted-foreground/25" aria-hidden="true" /> à venir
    </>
  );
}
