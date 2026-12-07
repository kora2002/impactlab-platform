import { useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { Plus, Search } from "lucide-react";
import { Badge } from "../../components/ui/Badge";
import { Button } from "../../components/ui/Button";
import { Card, CardContent } from "../../components/ui/Card";
import { Onglets } from "../../components/ui/Onglets";
import Pagination from "../../components/ui/Pagination";
import useListePaginee, { TAILLE_PAGE } from "../../hooks/useListePaginee";
import { useProjetActif } from "../../components/layout/projet";
import { Etat } from "../conductor/ui";
import { pluriel, useDonnees } from "../conductor/outils";
import { fcfa } from "../planification/outils";
import { Initiales, MiniFrise } from "./Frise";
import { ETAPES, etapeCourante } from "./outils";
import { cn } from "../../lib/utils";

// Onglets par étape du circuit ; chaque onglet est un filtre appliqué par le serveur,
// et son effectif vient des compteurs renvoyés par l'API.
const ONGLETS = [
  ["moi", "À traiter", { a_traiter: 1 }, (c) => c.a_traiter || 0],
  ["toutes", "Toutes", {}, (c) => Object.values(c.statuts || {}).reduce((total, n) => total + n, 0)],
  ["verification", "À vérifier", { statut: "soumise" }, (c) => c.statuts?.soumise || 0],
  ["concurrence", "Mise en concurrence", { statut: "verifiee" }, (c) => c.statuts?.verifiee || 0],
  ["approbation", "À approuver", { statut: "offre_retenue" }, (c) => c.statuts?.offre_retenue || 0],
  ["achat", "Achat en cours", { statut: "approuvee,commandee,receptionnee" }, (c) => ["approuvee", "commandee", "receptionnee"].reduce((total, s) => total + (c.statuts?.[s] || 0), 0)],
  ["paiement", "À payer", { statut: "facturee" }, (c) => c.statuts?.facturee || 0],
  ["payees", "Payées", { statut: "payee" }, (c) => c.statuts?.payee || 0],
  ["brouillons", "Brouillons", { statut: "brouillon" }, (c) => c.statuts?.brouillon || 0],
  ["rejetees", "Rejetées", { statut: "rejetee" }, (c) => c.statuts?.rejetee || 0],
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
  const [terme, setTerme] = useState("");
  const [projet] = useProjetActif();

  const filtresProjet = projet ? { projet } : {};
  const compteurs = useDonnees("decaissements/requisitions/compteurs/", projet ? { projet } : undefined);
  const file = useDonnees("decaissements/a-traiter/");
  const compte = compteurs.data || {};
  const pourMoi = new Set((file.data || []).map((r) => r.id));

  const actif = params.get("onglet") || (compte.a_traiter ? "moi" : "toutes");
  const [, , filtreOnglet, effectif] = ONGLETS.find(([id]) => id === actif) || ONGLETS[1];

  const ressource = useListePaginee("decaissements/requisitions/", {
    params: { ...filtreOnglet, ...filtresProjet, ...(terme ? { q: terme } : {}) },
  });

  const onglets = ONGLETS
    .map(([id, libelle, , nombre]) => ({ id, libelle, compte: nombre(compte) }))
    .filter(({ id, compte: nombre }) => ["moi", "toutes"].includes(id) || nombre || id === actif);

  const changerOnglet = (id) => { setParams({ onglet: id }); ressource.setPage(1); };

  const chercher = (e) => {
    e.preventDefault();
    setTerme(recherche.trim());
    ressource.setPage(1);
  };

  const effacerRecherche = () => { setRecherche(""); setTerme(""); ressource.setPage(1); };

  return (
    <div className="mx-auto max-w-6xl">
      <div className="mb-5 flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-[24px] font-semibold leading-tight tracking-[-0.015em]">Réquisitions</h1>
          <p className="mt-1 text-sm text-muted-foreground">Les demandes de décaissement, de la demande au paiement.</p>
        </div>
        <Button onClick={() => navigate("/finances/requisitions/nouvelle")}><Plus aria-hidden="true" /> Nouvelle réquisition</Button>
      </div>

      <Card>
        <div className="flex flex-wrap items-end justify-between gap-3 px-4 pt-3">
          <div className="min-w-0 flex-1">
            <Onglets label="Étapes du circuit" onglets={onglets} actif={actif} onChange={changerOnglet} />
          </div>
          <form onSubmit={chercher} className="mb-2 flex w-full items-center gap-2 sm:w-auto">
            <label className="relative flex-1 sm:w-60">
              <span className="sr-only">Rechercher une réquisition</span>
              <Search className="pointer-events-none absolute left-2.5 top-1/2 size-4 -translate-y-1/2 text-muted-foreground" aria-hidden="true" />
              <input type="search" value={recherche} onChange={(e) => setRecherche(e.target.value)} placeholder="Référence, objet, demandeur"
                className="h-9 w-full rounded-md border border-input bg-card pl-8 pr-3 text-sm" />
            </label>
            <Button type="submit" size="sm" variant="outline">Chercher</Button>
            {terme && <Button type="button" size="sm" variant="ghost" onClick={effacerRecherche}>Effacer</Button>}
          </form>
        </div>
        <CardContent className="p-0">
          <Etat ressource={{ chargement: ressource.chargement, erreur: ressource.erreur, data: ressource.lignes, recharger: ressource.recharger }}>
            {() => (ressource.lignes.length === 0 ? (
              <div className="px-6 py-14 text-center">
                <p className="font-semibold">
                  {terme ? "Aucune demande ne correspond à cette recherche." : effectif(compte) === 0 && actif !== "moi" ? "Aucune demande à cette étape." : "Rien à afficher pour le moment."}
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
                    {ressource.lignes.map((r) => {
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
                  {pluriel(ressource.total, "demande")}{projet ? " · projet actif seulement" : ""}
                  {" · "}<span className="inline-flex items-center gap-1">légende : <MiniLegende /></span>
                </p>
                <Pagination
                  page={ressource.page}
                  pages={ressource.pages}
                  total={ressource.total}
                  taille={TAILLE_PAGE}
                  libelle="demande"
                  onChange={ressource.setPage}
                />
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
