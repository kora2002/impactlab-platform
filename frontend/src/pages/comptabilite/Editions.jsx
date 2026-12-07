import { Link, useSearchParams } from "react-router-dom";
import { Download } from "lucide-react";
import { Badge } from "../../components/ui/Badge";
import { Button } from "../../components/ui/Button";
import { Card, CardContent } from "../../components/ui/Card";
import { Input, Label, Select } from "../../components/ui/Input";
import { Onglets } from "../../components/ui/Onglets";
import { Etat } from "../conductor/ui";
import { exporterCsv, useDonnees } from "../conductor/outils";
import { fcfa } from "../planification/outils";
import { cn } from "../../lib/utils";

const dateFr = (iso) => new Date(iso).toLocaleDateString("fr-FR");
const montant = (n) => (n ? fcfa(n) : "");
const TH = "whitespace-nowrap px-3 py-2.5 font-semibold";
const NUM = "whitespace-nowrap px-3 py-2 text-right tabular-nums";

// Éditions comptables (CDC §12) : balance et grand livre, en 4 ou 6 colonnes, sur les écritures validées
export default function Editions() {
  const [params, setParams] = useSearchParams();
  const exercices = useDonnees("comptabilite/exercices/");
  const onglet = params.get("onglet") || "balance";
  const colonnes = params.get("colonnes") || "6";
  const filtres = Object.fromEntries(["exercice", "du", "au", "compte"].map((c) => [c, params.get(c) || ""]));
  const changer = (cle, valeur) => setParams((p) => { const n = new URLSearchParams(p); if (valeur) n.set(cle, valeur); else n.delete(cle); return n; }, { replace: true });
  const requete = Object.fromEntries(Object.entries(filtres).filter(([c, v]) => v && (c !== "compte" || onglet === "grand-livre")));

  return (
    <div className="mx-auto max-w-6xl">
      <div className="mb-5">
        <h1 className="text-[24px] font-semibold leading-tight tracking-[-0.015em]">Balance et grand livre</h1>
        <p className="mt-1 text-sm text-muted-foreground">Écritures validées seulement. Les à-nouveaux reprennent le journal AN et les mouvements de l'exercice antérieurs à la période.</p>
      </div>

      <Card className="mb-5">
        <CardContent className="flex flex-wrap items-end gap-3 pt-4">
          <div>
            <Label htmlFor="exercice">Exercice</Label>
            <Select id="exercice" value={filtres.exercice} onChange={(e) => changer("exercice", e.target.value)} className="h-9">
              <option value="">Le plus récent</option>
              {(exercices.data || []).map((ex) => <option key={ex.id} value={ex.id}>{ex.code}{ex.cloture ? " (clôturé)" : ""}</option>)}
            </Select>
          </div>
          <div><Label htmlFor="du">Du</Label><Input id="du" type="date" className="h-9" value={filtres.du} onChange={(e) => changer("du", e.target.value)} /></div>
          <div><Label htmlFor="au">Au</Label><Input id="au" type="date" className="h-9" value={filtres.au} onChange={(e) => changer("au", e.target.value)} /></div>
          {onglet === "grand-livre" && (
            <div><Label htmlFor="compte">Compte</Label><Input id="compte" inputMode="numeric" className="h-9 w-36" placeholder="571 ou 5711" value={filtres.compte} onChange={(e) => changer("compte", e.target.value.replace(/\D/g, ""))} /></div>
          )}
          <fieldset className="flex rounded-md border border-input p-0.5">
            <legend className="sr-only">Présentation</legend>
            {["4", "6"].map((n) => (
              <button key={n} type="button" aria-pressed={colonnes === n} onClick={() => changer("colonnes", n)}
                className={cn("h-8 rounded px-3 text-sm font-semibold", colonnes === n ? "bg-primary text-primary-foreground" : "bg-transparent text-muted-foreground hover:text-foreground")}>
                {n} colonnes
              </button>
            ))}
          </fieldset>
        </CardContent>
      </Card>

      <Card>
        <div className="px-4 pt-3">
          <Onglets label="Édition" actif={onglet} onChange={(id) => changer("onglet", id)}
            onglets={[{ id: "balance", libelle: "Balance" }, { id: "grand-livre", libelle: "Grand livre" }, { id: "analytique", libelle: "Analytique par projet" }]} />
        </div>
        <CardContent className="p-0">
          {onglet === "balance" ? <Balance requete={requete} six={colonnes === "6"} />
            : onglet === "analytique" ? <Analytique requete={requete} /> : <GrandLivre requete={requete} six={colonnes === "6"} />}
        </CardContent>
      </Card>
    </div>
  );
}

function Periode({ data, children }) {
  return (
    <div className="flex flex-wrap items-center justify-between gap-2 px-4 py-3 text-sm">
      <span className="text-muted-foreground">Exercice {data.exercice} · du {dateFr(data.du)} au {dateFr(data.au)}</span>
      {children}
    </div>
  );
}

function Balance({ requete, six }) {
  const balance = useDonnees("comptabilite/balance/", requete);
  return (
    <Etat ressource={balance}>
      {(data) => {
        const cols = six
          ? [["an_debit", "À nouveau débit"], ["an_credit", "À nouveau crédit"], ["debit", "Mouvements débit"], ["credit", "Mouvements crédit"], ["solde_debit", "Solde débiteur"], ["solde_credit", "Solde créditeur"]]
          : [["debit", "Mouvements débit"], ["credit", "Mouvements crédit"], ["solde_debit", "Solde débiteur"], ["solde_credit", "Solde créditeur"]];
        const exporter = () => exporterCsv(`balance-${data.exercice}-${six ? 6 : 4}-colonnes.csv`, [
          ["Compte", "Intitulé", ...cols.map(([, l]) => l)],
          ...data.lignes.map((l) => [l.compte, l.intitule, ...cols.map(([c]) => l[c])]),
          ["Total", "", ...cols.map(([c]) => data.totaux[c])]]);
        return (
          <>
            <Periode data={data}>
              <span className="flex items-center gap-2">
                {data.equilibre ? <Badge variant="success">Équilibrée</Badge> : <Badge variant="destructive">Déséquilibrée</Badge>}
                <Button variant="outline" size="sm" onClick={exporter} disabled={!data.lignes.length}><Download aria-hidden="true" /> Exporter</Button>
              </span>
            </Periode>
            {data.lignes.length === 0 ? <p className="px-6 pb-12 pt-4 text-center text-sm text-muted-foreground">Aucune écriture validée sur cette période.</p> : (
              <div className="overflow-x-auto">
                <table className="w-full text-sm">
                  <thead>
                    <tr className="border-y border-border text-left text-xs uppercase tracking-wide text-muted-foreground">
                      <th className={TH}>Compte</th><th className={TH}>Intitulé</th>
                      {cols.map(([c, l]) => <th key={c} className={cn(TH, "text-right")}>{l}</th>)}
                    </tr>
                  </thead>
                  <tbody>
                    {data.lignes.map((l) => (
                      <tr key={l.compte} className="border-b border-border/60">
                        <td className="whitespace-nowrap px-3 py-2 font-semibold tabular-nums">
                          <Link to={`/comptabilite/editions?onglet=grand-livre&compte=${l.compte}`} className="text-primary hover:underline">{l.compte}</Link>
                        </td>
                        <td className="min-w-48 px-3 py-2">{l.intitule}</td>
                        {cols.map(([c]) => <td key={c} className={NUM}>{montant(l[c])}</td>)}
                      </tr>
                    ))}
                    <tr className="bg-muted/60 font-semibold">
                      <td className="px-3 py-2.5" colSpan={2}>Total</td>
                      {cols.map(([c]) => <td key={c} className={NUM}>{fcfa(data.totaux[c])}</td>)}
                    </tr>
                  </tbody>
                </table>
              </div>
            )}
          </>
        );
      }}
    </Etat>
  );
}

function GrandLivre({ requete, six }) {
  const livre = useDonnees("comptabilite/grand-livre/", requete);
  return (
    <Etat ressource={livre}>
      {(data) => {
        const exporter = () => exporterCsv(`grand-livre-${data.exercice}.csv`, [
          ["Compte", "Date", ...(six ? ["Journal", "N° pièce"] : []), "Libellé", "Débit", "Crédit", "Solde"],
          ...data.comptes.flatMap((c) => [
            [c.compte, "", ...(six ? ["", ""] : []), `${c.intitule} · report à nouveau`, "", "", c.report],
            ...c.mouvements.map((m) => [c.compte, m.date, ...(six ? [m.journal, m.piece] : []), m.libelle, m.debit, m.credit, m.solde])])]);
        return (
          <>
            <Periode data={data}>
              <Button variant="outline" size="sm" onClick={exporter} disabled={!data.comptes.length}><Download aria-hidden="true" /> Exporter</Button>
            </Periode>
            {data.comptes.length === 0 ? <p className="px-6 pb-12 pt-4 text-center text-sm text-muted-foreground">Aucun mouvement validé pour ce compte sur cette période.</p> : (
              <div className="overflow-x-auto">
                <table className="w-full text-sm">
                  <thead>
                    <tr className="border-y border-border text-left text-xs uppercase tracking-wide text-muted-foreground">
                      <th className={TH}>Date</th>
                      {six && <><th className={TH}>Journal</th><th className={TH}>N° pièce</th></>}
                      <th className={TH}>Libellé de l'opération</th>
                      <th className={cn(TH, "text-right")}>Débit</th><th className={cn(TH, "text-right")}>Crédit</th><th className={cn(TH, "text-right")}>Solde</th>
                    </tr>
                  </thead>
                  {data.comptes.map((c) => (
                    <tbody key={c.compte}>
                      <tr className="border-b border-border bg-secondary/60">
                        <th scope="rowgroup" colSpan={six ? 7 : 5} className="px-3 py-2 text-left font-semibold">{c.compte} · {c.intitule}</th>
                      </tr>
                      <tr className="border-b border-border/60 text-muted-foreground">
                        <td className="px-3 py-2" colSpan={six ? 6 : 4}>Report à nouveau</td>
                        <td className={NUM}>{fcfa(c.report)}</td>
                      </tr>
                      {c.mouvements.map((m, i) => (
                        <tr key={i} className="border-b border-border/60">
                          <td className="whitespace-nowrap px-3 py-2">{dateFr(m.date)}</td>
                          {six && <><td className="px-3 py-2">{m.journal}</td><td className="whitespace-nowrap px-3 py-2">{m.piece}</td></>}
                          <td className="min-w-48 px-3 py-2">
                            <Link to={`/comptabilite/ecritures/${m.ecriture}`} className="hover:underline">{m.libelle}</Link>
                            <span className="block text-xs text-muted-foreground">{m.numero}</span>
                          </td>
                          <td className={NUM}>{montant(m.debit)}</td><td className={NUM}>{montant(m.credit)}</td><td className={NUM}>{fcfa(m.solde)}</td>
                        </tr>
                      ))}
                      <tr className="border-b-2 border-border font-semibold">
                        <td className="px-3 py-2" colSpan={six ? 4 : 2}>Total {c.compte}</td>
                        <td className={NUM}>{fcfa(c.debit)}</td><td className={NUM}>{fcfa(c.credit)}</td><td className={NUM}>{fcfa(c.solde)}</td>
                      </tr>
                    </tbody>
                  ))}
                </table>
                <p className="px-4 py-3 text-xs text-muted-foreground">Solde positif : débiteur ; négatif : créditeur. Cliquez sur un libellé pour ouvrir l'écriture d'origine.</p>
              </div>
            )}
          </>
        );
      }}
    </Etat>
  );
}

// Balance analytique (CDC §11.3) : les mêmes écritures, ventilées par projet et ligne budgétaire, rapprochées du général
function Analytique({ requete }) {
  const ressource = useDonnees("comptabilite/analytique/", requete);
  return (
    <Etat ressource={ressource}>
      {(data) => {
        const exporter = () => exporterCsv(`analytique-${data.exercice}.csv`, [
          ["Projet", "Ligne budgétaire", "Compte", "Intitulé", "Charges", "Produits"],
          ...data.projets.flatMap((p) => p.lignes.map((l) => [p.code, l.ligne_budgetaire, l.compte, l.intitule, l.charge, l.produit]))]);
        return (
          <>
            <Periode data={data}>
              <span className="flex items-center gap-2">
                {data.rapproche ? <Badge variant="success">Rapprochée du général</Badge>
                  : <Badge variant="destructive">Écart : {fcfa(data.general.charges - data.analytique.charges)} FCFA de charges</Badge>}
                <Button variant="outline" size="sm" onClick={exporter} disabled={!data.projets.length}><Download aria-hidden="true" /> Exporter</Button>
              </span>
            </Periode>
            {!data.rapproche && (
              <p className="mx-4 mb-3 rounded-md border border-warning/30 bg-warning-soft px-3 py-2 text-sm text-warning">
                Des charges ou produits validés n'ont pas de ventilation (écritures antérieures au moteur analytique). Contrepassez-les puis ressaisissez-les pour les rattacher.
              </p>
            )}
            {data.projets.length === 0 ? <p className="px-6 pb-12 pt-4 text-center text-sm text-muted-foreground">Aucune charge ni produit ventilé sur cette période.</p> : (
              <div className="overflow-x-auto">
                <table className="w-full text-sm">
                  <thead>
                    <tr className="border-y border-border text-left text-xs uppercase tracking-wide text-muted-foreground">
                      <th className={TH}>Ligne budgétaire</th><th className={TH}>Compte</th>
                      <th className={cn(TH, "text-right")}>Charges</th><th className={cn(TH, "text-right")}>Produits</th>
                    </tr>
                  </thead>
                  {data.projets.map((p) => (
                    <tbody key={p.code}>
                      <tr className="border-b border-border bg-secondary/60">
                        <th scope="rowgroup" colSpan={4} className="px-3 py-2 text-left font-semibold">{p.code} · {p.intitule}</th>
                      </tr>
                      {p.lignes.map((l, i) => (
                        <tr key={i} className="border-b border-border/60">
                          <td className="px-3 py-2">{l.ligne_budgetaire ? `${l.ligne_budgetaire} ${l.libelle_ligne}` : <span className="text-muted-foreground">Sans ligne</span>}</td>
                          <td className="px-3 py-2"><span className="font-semibold tabular-nums">{l.compte}</span> {l.intitule}</td>
                          <td className={NUM}>{montant(l.charge)}</td><td className={NUM}>{montant(l.produit)}</td>
                        </tr>
                      ))}
                      <tr className="border-b-2 border-border font-semibold">
                        <td className="px-3 py-2" colSpan={2}>Total {p.code}</td><td className={NUM}>{fcfa(p.charges)}</td><td className={NUM}>{fcfa(p.produits)}</td>
                      </tr>
                    </tbody>
                  ))}
                  <tbody>
                    <tr className="bg-muted/60 font-semibold">
                      <td className="px-3 py-2.5" colSpan={2}>Total analytique · comptabilité générale</td>
                      <td className={NUM}>{fcfa(data.analytique.charges)} · {fcfa(data.general.charges)}</td>
                      <td className={NUM}>{fcfa(data.analytique.produits)} · {fcfa(data.general.produits)}</td>
                    </tr>
                  </tbody>
                </table>
              </div>
            )}
          </>
        );
      }}
    </Etat>
  );
}
