import { useState } from "react";
import { Lock, Plus, Search } from "lucide-react";
import api from "../../services/api";
import { Badge } from "../../components/ui/Badge";
import { Button } from "../../components/ui/Button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "../../components/ui/Card";
import { Input, Label, Select } from "../../components/ui/Input";
import { Etat } from "../conductor/ui";
import { useDonnees } from "../conductor/outils";
import { messageErreur } from "../finances/outils";

// Intitulés des classes tels qu'ils figurent dans le fichier SYCEBNL transmis
const CLASSES = {
  1: "Ressources durables", 2: "Actif immobilisé", 3: "Stocks", 4: "Tiers", 5: "Trésorerie",
  6: "Charges des activités ordinaires", 7: "Produits des activités ordinaires", 8: "Autres charges et autres produits",
  9: "Contributions volontaires en nature",
};
const dateFr = (iso) => new Date(iso).toLocaleDateString("fr-FR", { day: "numeric", month: "long", year: "numeric" });

// Plan comptable SYCEBNL importé tel quel (CDC §10.1) et exercices comptables
export default function PlanComptable() {
  const plan = useDonnees("comptabilite/plan/");
  const comptes = useDonnees("comptabilite/comptes/");
  const [terme, setTerme] = useState("");
  const [classe, setClasse] = useState("");
  const [imputables, setImputables] = useState(false);

  const t = terme.trim().toLowerCase();
  const filtrer = (liste) => liste.filter((c) => (!classe || String(c.classe) === classe) && (!imputables || c.imputable)
    && (!t || (/^\d+$/.test(t) ? c.numero.startsWith(t) : c.intitule.toLowerCase().includes(t))));

  return (
    <div className="mx-auto max-w-6xl">
      <div className="mb-5">
        <h1 className="text-[24px] font-semibold leading-tight tracking-[-0.015em]">Plan comptable</h1>
        <p className="mt-1 text-sm text-muted-foreground">Le référentiel SYCEBNL transmis par Impact'Lab, importé sans modification. Seuls les comptes sans sous-compte reçoivent des écritures.</p>
      </div>

      <div className="grid gap-5 2xl:grid-cols-[minmax(0,1fr)_360px]">
        <Card>
          <div className="flex flex-wrap items-end gap-3 border-b border-border px-4 py-3">
            <label className="relative min-w-52 flex-1">
              <span className="sr-only">Rechercher un compte</span>
              <Search className="pointer-events-none absolute left-2.5 top-1/2 size-4 -translate-y-1/2 text-muted-foreground" aria-hidden="true" />
              <input type="search" value={terme} onChange={(e) => setTerme(e.target.value)} placeholder="Numéro (début) ou intitulé"
                className="h-9 w-full rounded-md border border-input bg-card pl-8 pr-3 text-sm" />
            </label>
            <Select aria-label="Classe" value={classe} onChange={(e) => setClasse(e.target.value)} className="h-9 w-auto">
              <option value="">Toutes les classes</option>
              {Object.entries(CLASSES).map(([n, libelle]) => <option key={n} value={n}>{n} · {libelle}</option>)}
            </Select>
            <label className="flex h-9 items-center gap-2 text-sm">
              <input type="checkbox" checked={imputables} onChange={(e) => setImputables(e.target.checked)} /> Imputables seulement
            </label>
          </div>
          <CardContent className="p-0">
            <Etat ressource={comptes}>
              {(liste) => {
                const visibles = filtrer(liste);
                return liste.length === 0 ? (
                  <p className="px-6 py-12 text-center text-sm text-muted-foreground">
                    Le plan comptable n'est pas encore importé. Il se charge depuis le fichier Excel validé par le RAF (commande importer_plan_comptable).
                  </p>
                ) : (
                  <div className="max-h-[70vh] overflow-auto">
                    <table className="w-full text-sm">
                      <thead className="sticky top-0 bg-card">
                        <tr className="border-b border-border text-left text-xs uppercase tracking-wide text-muted-foreground">
                          <th className="px-4 py-3 font-semibold">Compte</th>
                          <th className="px-4 py-3 font-semibold">Intitulé</th>
                          <th className="px-4 py-3 font-semibold">Classe</th>
                        </tr>
                      </thead>
                      <tbody>
                        {visibles.map((c) => (
                          <tr key={c.id} className="border-b border-border/60 last:border-0">
                            <td className="whitespace-nowrap px-4 py-2 font-semibold tabular-nums" style={{ paddingLeft: `${1 + (c.numero.length - 2) * 0.75}rem` }}>{c.numero}</td>
                            <td className={c.imputable ? "px-4 py-2" : "px-4 py-2 font-semibold"}>
                              {c.intitule}
                              {c.imputable && <Badge variant="success" className="ml-2">Imputable</Badge>}
                            </td>
                            <td className="px-4 py-2 text-muted-foreground">{c.classe}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                    <p className="px-4 py-3 text-xs text-muted-foreground">{visibles.length} compte(s) affiché(s) sur {liste.length}</p>
                  </div>
                );
              }}
            </Etat>
          </CardContent>
        </Card>

        <div className="flex flex-col gap-5">
          <Card>
            <CardHeader><CardTitle>Fichier source</CardTitle><CardDescription>Dernier import du plan, conservé avec son empreinte pour l'audit.</CardDescription></CardHeader>
            <CardContent>
              <Etat ressource={plan}>
                {({ import: trace, classes }) => (trace ? (
                  <div className="grid gap-3 text-sm">
                    <dl className="grid grid-cols-[auto_minmax(0,1fr)] gap-x-3 gap-y-1">
                      <dt className="text-muted-foreground">Fichier</dt><dd className="break-all font-semibold">{trace.nom_fichier}</dd>
                      <dt className="text-muted-foreground">Importé le</dt><dd>{dateFr(trace.date)}</dd>
                      <dt className="text-muted-foreground">Par</dt><dd>{trace.auteur}</dd>
                      <dt className="text-muted-foreground">Comptes</dt><dd className="tabular-nums">{trace.nb_comptes.toLocaleString("fr-FR")}</dd>
                      <dt className="text-muted-foreground">Empreinte</dt><dd className="truncate font-mono text-xs" title={trace.empreinte}>{trace.empreinte}</dd>
                    </dl>
                    <p className="whitespace-pre-line rounded-md bg-muted px-3 py-2 text-xs text-muted-foreground">{trace.rapport}</p>
                    <ul className="grid list-none gap-1 p-0">
                      {classes.map((k) => (
                        <li key={k.classe}>
                          <button type="button" onClick={() => setClasse(String(k.classe))}
                            className="flex w-full justify-between gap-2 rounded-md bg-transparent px-2 py-1 text-left text-sm text-foreground hover:bg-secondary">
                            <span>{k.classe} · {CLASSES[k.classe]}</span><span className="tabular-nums text-muted-foreground">{k.comptes}</span>
                          </button>
                        </li>
                      ))}
                    </ul>
                  </div>
                ) : <p className="text-sm text-muted-foreground">Aucun import pour l'instant.</p>)}
              </Etat>
            </CardContent>
          </Card>
          <Exercices />
        </div>
      </div>
    </div>
  );
}

function Exercices() {
  const exercices = useDonnees("comptabilite/exercices/");
  const annee = new Date().getFullYear() + 1;
  const [nouveau, setNouveau] = useState({ code: String(annee), debut: `${annee}-01-01`, fin: `${annee}-12-31` });
  const [erreur, setErreur] = useState("");

  const envoyer = (requete) => {
    setErreur("");
    requete.then(() => exercices.recharger()).catch((err) => setErreur(messageErreur(err)));
  };
  const reporter = (ex) => {
    const suivant = (exercices.data || []).find((e) => !e.cloture && e.debut > ex.fin);
    if (!suivant) { setErreur(`Ouvrez d'abord l'exercice qui suit ${ex.code}.`); return; }
    envoyer(api.post(`comptabilite/exercices/${ex.id}/a-nouveaux/`, { suivant: suivant.id }));
  };
  const cloturer = (ex) => {
    if (window.confirm(`Clôturer l'exercice ${ex.code} ? Plus aucune écriture ne pourra y être validée ; la réouverture n'est pas prévue.`)) {
      envoyer(api.post(`comptabilite/exercices/${ex.id}/cloturer/`));
    }
  };

  return (
    <Card>
      <CardHeader><CardTitle>Exercices</CardTitle><CardDescription>Une écriture n'est validée que dans un exercice ouvert. La clôture verrouille la période.</CardDescription></CardHeader>
      <CardContent className="grid gap-3">
        {erreur && <p role="alert" className="rounded-md border border-destructive/30 bg-destructive-soft px-3 py-2 text-sm text-destructive">{erreur}</p>}
        <Etat ressource={exercices}>
          {(liste) => (
            <ul className="grid list-none gap-2 p-0">
              {liste.map((ex) => (
                <li key={ex.id} className="flex items-center justify-between gap-2 rounded-md border border-border px-3 py-2 text-sm">
                  <span>
                    <span className="font-semibold">{ex.code}</span>
                    <span className="block text-xs text-muted-foreground">{new Date(ex.debut).toLocaleDateString("fr-FR")} au {new Date(ex.fin).toLocaleDateString("fr-FR")}</span>
                  </span>
                  {ex.cloture ? (
                    <span className="flex items-center gap-2">
                      <Badge><Lock className="mr-1 size-3" aria-hidden="true" />Clôturé</Badge>
                      <Button variant="outline" size="sm" onClick={() => reporter(ex)}>Reporter les à-nouveaux</Button>
                    </span>
                  )
                    : <Button variant="outline" size="sm" onClick={() => cloturer(ex)}><Lock aria-hidden="true" /> Clôturer</Button>}
                </li>
              ))}
              {liste.length === 0 && <li className="text-sm text-muted-foreground">Aucun exercice : créez le premier pour saisir des écritures.</li>}
            </ul>
          )}
        </Etat>
        <form onSubmit={(e) => { e.preventDefault(); envoyer(api.post("comptabilite/exercices/", nouveau)); }} className="grid gap-2 border-t border-border pt-3">
          <div className="grid grid-cols-3 gap-2">
            <div><Label htmlFor="ex-code">Code</Label><Input id="ex-code" required maxLength={10} value={nouveau.code} onChange={(e) => setNouveau({ ...nouveau, code: e.target.value })} /></div>
            <div><Label htmlFor="ex-debut">Début</Label><Input id="ex-debut" type="date" required value={nouveau.debut} onChange={(e) => setNouveau({ ...nouveau, debut: e.target.value })} /></div>
            <div><Label htmlFor="ex-fin">Fin</Label><Input id="ex-fin" type="date" required value={nouveau.fin} onChange={(e) => setNouveau({ ...nouveau, fin: e.target.value })} /></div>
          </div>
          <Button type="submit" variant="outline"><Plus aria-hidden="true" /> Ouvrir l'exercice</Button>
        </form>
      </CardContent>
    </Card>
  );
}
