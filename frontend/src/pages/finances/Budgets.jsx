import { useState } from "react";
import { Download, Plus, Trash2 } from "lucide-react";
import api from "../../services/api";
import { useAuth } from "../../contexts/useAuth";
import { Button } from "../../components/ui/Button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "../../components/ui/Card";
import { Input, Label, Select } from "../../components/ui/Input";
import { Etat } from "../conductor/ui";
import { exporterCsv, useDonnees } from "../conductor/outils";
import { fcfa } from "../planification/outils";
import { GERENT_LES_BUDGETS, messageErreur } from "./outils";
import { cn } from "../../lib/utils";
import { useProjetActif } from "../../components/layout/projet";

const LIGNE_VIDE = { code: "", libelle: "", montant_prevu: "" };

// Budget de chaque projet, ligne par ligne au format du bailleur : prévu, réservé, engagé, disponible
export default function Budgets() {
  const { utilisateur } = useAuth();
  const gere = GERENT_LES_BUDGETS.includes(utilisateur?.role);
  const projets = useDonnees("decaissements/projets/");
  const [projet, setProjet] = useProjetActif();
  const lignes = useDonnees("decaissements/lignes/", { projet: projet || 0 });
  const [nouvelle, setNouvelle] = useState(LIGNE_VIDE);
  const [erreur, setErreur] = useState("");

  const ajouter = (e) => {
    e.preventDefault();
    setErreur("");
    api.post("decaissements/lignes/", { ...nouvelle, projet: Number(projet), montant_prevu: Number(nouvelle.montant_prevu) })
      .then(() => { setNouvelle(LIGNE_VIDE); lignes.recharger(); })
      .catch((err) => setErreur(messageErreur(err)));
  };

  const supprimer = (ligne) => {
    if (!window.confirm(`Supprimer la ligne ${ligne.code} ${ligne.libelle} ?`)) return;
    api.delete(`decaissements/lignes/${ligne.id}/`)
      .then(lignes.recharger)
      .catch((err) => setErreur(messageErreur(err)));
  };

  return (
    <div className="mx-auto max-w-6xl">
      <div className="mb-5">
        <h1 className="text-[24px] font-semibold leading-tight tracking-[-0.015em]">Budgets des projets</h1>
        <p className="mt-1 text-sm text-muted-foreground">Les lignes budgétaires sur lesquelles l'équipe finance impute chaque réquisition.</p>
      </div>

      <Card className="mb-5">
        <CardContent className="flex flex-wrap items-end gap-3 p-5">
          <div className="min-w-64 flex-1">
            <Label htmlFor="projet">Projet</Label>
            <Select id="projet" value={projet} onChange={(e) => { setProjet(e.target.value); setErreur(""); }}>
              <option value="">Choisir un projet</option>
              {(projets.data || []).map((p) => <option key={p.id} value={p.id}>{p.libelle}</option>)}
            </Select>
          </div>
        </CardContent>
      </Card>

      {projet && (
        <Card>
          <CardHeader>
            <CardTitle>Lignes budgétaires</CardTitle>
            <CardDescription>Réservé : demandes vérifiées ou approuvées, pas encore commandées. Engagé : bons de commande signés. Liquidé : factures enregistrées. Payé : paiements exécutés. L'exécution compare le payé au prévu.</CardDescription>
          </CardHeader>
          <CardContent>
            {erreur && <p role="alert" className="mb-3 rounded-md border border-destructive/30 bg-destructive-soft px-4 py-3 text-sm text-destructive">{erreur}</p>}
            <Etat ressource={lignes}>
              {(liste) => <Tableau liste={liste} gere={gere} supprimer={supprimer} />}
            </Etat>

            {lignes.data?.length > 0 && (
              <Button variant="outline" size="sm" className="mt-4" onClick={() => exporterCsv(`execution_budgetaire_${projet}.csv`, [
                ["Code", "Ligne", "Prévu", "Réservé", "Engagé", "Liquidé", "Payé", "Disponible", "Exécution (%)"],
                ...lignes.data.map((l) => [l.code, l.libelle, l.situation.prevu, l.situation.reserve, l.situation.engage, l.situation.liquide,
                  l.situation.paye, l.situation.disponible, l.situation.prevu ? Math.round((l.situation.paye / l.situation.prevu) * 100) : 0]),
              ])}>
                <Download aria-hidden="true" /> Exporter le rapport d'exécution
              </Button>
            )}

            {gere && (
              <form onSubmit={ajouter} className="mt-5 grid gap-3 border-t border-border pt-5 sm:grid-cols-[120px_minmax(0,1fr)_180px_auto] sm:items-end">
                <div><Label htmlFor="code">Code</Label><Input id="code" required maxLength={30} value={nouvelle.code} onChange={(e) => setNouvelle({ ...nouvelle, code: e.target.value })} placeholder="1.1" /></div>
                <div><Label htmlFor="libelle">Libellé</Label><Input id="libelle" required maxLength={200} value={nouvelle.libelle} onChange={(e) => setNouvelle({ ...nouvelle, libelle: e.target.value })} placeholder="Formations des Jeunes Pairs" /></div>
                <div><Label htmlFor="prevu">Montant prévu (FCFA)</Label><Input id="prevu" required type="number" min="0" value={nouvelle.montant_prevu} onChange={(e) => setNouvelle({ ...nouvelle, montant_prevu: e.target.value })} /></div>
                <Button type="submit"><Plus aria-hidden="true" /> Ajouter la ligne</Button>
              </form>
            )}
          </CardContent>
        </Card>
      )}
    </div>
  );
}

function Tableau({ liste, gere, supprimer }) {
  if (!liste.length) return <p className="py-8 text-center text-sm text-muted-foreground">Ce projet n'a pas encore de ligne budgétaire.</p>;
  const somme = (cle) => liste.reduce((total, l) => total + l.situation[cle], 0);
  const colonnes = ["prevu", "reserve", "engage", "liquide", "paye", "disponible"];
  return (
    <div className="overflow-x-auto">
      <table className="w-full text-sm">
        <thead>
          <tr className="border-b border-border text-left text-xs uppercase tracking-wide text-muted-foreground">
            <th className="pb-2 pr-3 font-semibold">Ligne</th>
            {["Prévu", "Réservé", "Engagé", "Liquidé", "Payé", "Disponible"].map((c) => <th key={c} className="pb-2 pr-3 text-right font-semibold">{c}</th>)}
            <th className="w-40 pb-2 pr-3 font-semibold">Exécution</th>
            {gere && <th className="w-10 pb-2" aria-label="Actions" />}
          </tr>
        </thead>
        <tbody>
          {liste.map((l) => {
            const { prevu, disponible, paye } = l.situation;
            const part = prevu ? Math.min(100, ((prevu - disponible) / prevu) * 100) : 0;
            const execution = prevu ? Math.round((paye / prevu) * 100) : 0;
            return (
              <tr key={l.id} className="border-b border-border/70">
                <td className="py-2.5 pr-3"><span className="font-semibold">{l.code}</span> {l.libelle}</td>
                {colonnes.map((c) => (
                  <td key={c} className={cn("whitespace-nowrap py-2.5 pr-3 text-right tabular-nums", c === "disponible" && "font-semibold", c === "disponible" && disponible < 0 && "text-destructive")}>
                    {fcfa(l.situation[c])}
                  </td>
                ))}
                <td className="py-2.5 pr-3">
                  {/* Barre claire : engagé ou réservé ; barre verte : payé */}
                  <div className="relative h-2 rounded-full bg-muted">
                    <div className={cn("absolute inset-y-0 left-0 rounded-full", disponible < 0 ? "bg-destructive" : "bg-primary/35")} style={{ width: `${part}%` }} />
                    <div className="absolute inset-y-0 left-0 rounded-full bg-success" style={{ width: `${Math.min(100, execution)}%` }} />
                  </div>
                  <span className="text-xs text-muted-foreground">{execution} % payé</span>
                </td>
                {gere && (
                  <td className="py-2.5">
                    <Button variant="ghost" size="icon" aria-label={`Supprimer la ligne ${l.code}`} onClick={() => supprimer(l)}><Trash2 aria-hidden="true" /></Button>
                  </td>
                )}
              </tr>
            );
          })}
          <tr className="font-semibold">
            <td className="pt-3 pr-3">Total</td>
            {colonnes.map((c) => <td key={c} className="whitespace-nowrap pt-3 pr-3 text-right tabular-nums">{fcfa(somme(c))}</td>)}
            <td colSpan={gere ? 2 : 1} />
          </tr>
        </tbody>
      </table>
    </div>
  );
}
