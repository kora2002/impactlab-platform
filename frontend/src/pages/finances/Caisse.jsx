import { useState } from "react";
import { Link } from "react-router-dom";
import { ArrowDownLeft, ArrowUpRight, Plus, TriangleAlert } from "lucide-react";
import api from "../../services/api";
import { useAuth } from "../../contexts/useAuth";
import { Button } from "../../components/ui/Button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "../../components/ui/Card";
import { Input, Label } from "../../components/ui/Input";
import { Etat } from "../conductor/ui";
import { dateFr, useDonnees } from "../conductor/outils";
import { fcfa } from "../planification/outils";
import { messageErreur } from "./outils";
import { cn } from "../../lib/utils";

// Caisse (M17-04) : solde, alertes au fonds et au plafond, brouillard ; les sorties naissent des paiements en espèces
export default function Caisse() {
  const { utilisateur } = useAuth();
  const caisse = useDonnees("decaissements/caisse/");
  const [form, setForm] = useState({ montant: "", libelle: "" });
  const [erreur, setErreur] = useState("");

  const approvisionner = (e) => {
    e.preventDefault();
    setErreur("");
    api.post("decaissements/caisse/", form)
      .then(() => { setForm({ montant: "", libelle: "" }); caisse.recharger(); })
      .catch((err) => setErreur(messageErreur(err)));
  };

  return (
    <div className="mx-auto max-w-6xl">
      <div className="mb-5">
        <h1 className="text-[24px] font-semibold leading-tight tracking-[-0.015em]">Caisse</h1>
        <p className="mt-1 text-sm text-muted-foreground">Le brouillard de caisse : approvisionnements et paiements en espèces.</p>
      </div>

      <Etat ressource={caisse}>
        {(c) => (
          <div className="grid gap-5">
            <div className="grid gap-4 sm:grid-cols-3">
              <Card className="sm:col-span-1">
                <CardHeader className="pb-1"><CardDescription>Solde de la caisse</CardDescription></CardHeader>
                <CardContent>
                  <p className={cn("text-3xl font-bold tabular-nums", c.alertes.length ? "text-warning" : "text-foreground")}>{fcfa(c.solde)} <span className="text-base font-semibold text-muted-foreground">FCFA</span></p>
                </CardContent>
              </Card>
              <Card className="sm:col-span-2">
                <CardHeader className="pb-1"><CardDescription>Règles de la caisse (manuel VI)</CardDescription></CardHeader>
                <CardContent className="grid gap-1 text-sm">
                  <p>Fonds de caisse {fcfa(c.fonds)} FCFA · plafond {fcfa(c.plafond)} FCFA.</p>
                  <p>Espèces jusqu'à {fcfa(c.seuil_especes)} FCFA par paiement, avec le visa préalable de la Direction ; au-delà, chèque ou virement avec double signature.</p>
                </CardContent>
              </Card>
            </div>

            {c.alertes.map((alerte) => (
              <p key={alerte} role="status" className="flex items-center gap-2 rounded-md border border-warning/30 bg-warning-soft px-4 py-3 text-sm font-semibold text-warning">
                <TriangleAlert className="size-4 shrink-0" aria-hidden="true" /> {alerte}
              </p>
            ))}

            <Card>
              <CardHeader><CardTitle>Brouillard de caisse</CardTitle><CardDescription>Chaque mouvement est numéroté et ne se modifie pas.</CardDescription></CardHeader>
              <CardContent className="p-0">
                {c.mouvements.length === 0 ? (
                  <p className="px-6 pb-8 text-center text-sm text-muted-foreground">Aucun mouvement pour l'instant.</p>
                ) : (
                  <div className="overflow-x-auto">
                    <table className="w-full text-sm">
                      <thead>
                        <tr className="border-b border-border text-left text-xs uppercase tracking-wide text-muted-foreground">
                          {["N°", "Date", "Libellé", "Par", "Entrée", "Sortie"].map((col) => (
                            <th key={col} className={cn("whitespace-nowrap px-4 py-3 font-semibold", ["Entrée", "Sortie"].includes(col) && "text-right")}>{col}</th>
                          ))}
                        </tr>
                      </thead>
                      <tbody>
                        {c.mouvements.map((m) => (
                          <tr key={m.id} className="border-b border-border/70 last:border-0">
                            <td className="whitespace-nowrap px-4 py-3 font-semibold">{m.numero}</td>
                            <td className="whitespace-nowrap px-4 py-3 text-muted-foreground">{dateFr(m.date)}</td>
                            <td className="px-4 py-3">
                              {m.requisition ? <Link to={`/finances/requisitions/${m.requisition}`} className="text-primary hover:underline">{m.libelle}</Link> : m.libelle}
                            </td>
                            <td className="whitespace-nowrap px-4 py-3 text-muted-foreground">{m.auteur}</td>
                            <td className="whitespace-nowrap px-4 py-3 text-right tabular-nums text-success">
                              {m.sens === "entree" && <><ArrowDownLeft className="mr-1 inline size-3.5" aria-hidden="true" />{fcfa(m.montant)}</>}
                            </td>
                            <td className="whitespace-nowrap px-4 py-3 text-right tabular-nums text-destructive">
                              {m.sens === "sortie" && <><ArrowUpRight className="mr-1 inline size-3.5" aria-hidden="true" />{fcfa(m.montant)}</>}
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
              </CardContent>
            </Card>

            {utilisateur?.role === "finances" && (
              <Card className="max-w-xl">
                <CardHeader><CardTitle>Approvisionner la caisse</CardTitle><CardDescription>Indiquez l'origine des fonds, par exemple le retrait bancaire.</CardDescription></CardHeader>
                <CardContent>
                  <form onSubmit={approvisionner} className="grid gap-3 sm:grid-cols-[160px_minmax(0,1fr)_auto] sm:items-end">
                    <div><Label htmlFor="montant">Montant (FCFA)</Label><Input id="montant" required type="number" min="1" value={form.montant} onChange={(e) => setForm({ ...form, montant: e.target.value })} /></div>
                    <div><Label htmlFor="libelle">Origine des fonds</Label><Input id="libelle" required value={form.libelle} onChange={(e) => setForm({ ...form, libelle: e.target.value })} placeholder="Retrait bancaire n°…" /></div>
                    <Button type="submit"><Plus aria-hidden="true" /> Approvisionner</Button>
                  </form>
                  {erreur && <p role="alert" className="mt-3 text-sm font-semibold text-destructive">{erreur}</p>}
                </CardContent>
              </Card>
            )}
          </div>
        )}
      </Etat>
    </div>
  );
}
