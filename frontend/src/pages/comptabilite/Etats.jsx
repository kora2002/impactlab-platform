import { useSearchParams } from "react-router-dom";
import { Download } from "lucide-react";
import { useProjetActif } from "../../components/layout/projet";
import { Badge } from "../../components/ui/Badge";
import { Button } from "../../components/ui/Button";
import { Card, CardContent } from "../../components/ui/Card";
import { Input, Label, Select } from "../../components/ui/Input";
import { Onglets } from "../../components/ui/Onglets";
import { Etat } from "../conductor/ui";
import { exporterCsv, useDonnees } from "../conductor/outils";
import { fcfa } from "../planification/outils";

const NUM = "whitespace-nowrap px-3 py-2 text-right tabular-nums";
const dateFr = (iso) => new Date(iso).toLocaleDateString("fr-FR");
const pourcent = (t) => (t === null || t === undefined ? "—" : `${Math.round(t * 100)} %`);

// États financiers (CDC §13) : compte de résultat, bilan et rapport financier par projet, sur les écritures validées
export default function Etats() {
  const [params, setParams] = useSearchParams();
  const [projetActif] = useProjetActif();
  const exercices = useDonnees("comptabilite/exercices/");
  const onglet = params.get("onglet") || "resultat";
  const changer = (cle, valeur) => setParams((p) => { const n = new URLSearchParams(p); if (valeur) n.set(cle, valeur); else n.delete(cle); return n; }, { replace: true });
  const requete = Object.fromEntries(["exercice", "du", "au"].map((c) => [c, params.get(c)]).filter(([, v]) => v));
  const projet = params.get("projet") || projetActif || "";

  return (
    <div className="mx-auto max-w-6xl">
      <div className="mb-5">
        <h1 className="text-[24px] font-semibold leading-tight tracking-[-0.015em]">États financiers</h1>
        <p className="mt-1 text-sm text-muted-foreground">
          Présentation par rubrique du plan SYCEBNL. Le modèle officiel (système normal ou minimal de trésorerie) sera appliqué une fois le régime de l'association validé par le RAF et le professionnel comptable.
        </p>
      </div>

      <Card>
        <div className="px-4 pt-3">
          <Onglets label="État" actif={onglet} onChange={(id) => changer("onglet", id)}
            onglets={[{ id: "resultat", libelle: "Compte de résultat" }, { id: "bilan", libelle: "Bilan" }, { id: "projet", libelle: "Rapport financier projet" }]} />
        </div>
        <CardContent className="flex flex-wrap items-end gap-3 pt-4">
          {onglet === "projet" ? <ChoixProjet valeur={projet} onChange={(v) => changer("projet", v)} /> : (
            <>
              <div>
                <Label htmlFor="exercice">Exercice</Label>
                <Select id="exercice" className="h-9" value={params.get("exercice") || ""} onChange={(e) => changer("exercice", e.target.value)}>
                  <option value="">Le plus récent</option>
                  {(exercices.data || []).map((ex) => <option key={ex.id} value={ex.id}>{ex.code}{ex.cloture ? " (clôturé)" : ""}</option>)}
                </Select>
              </div>
              {onglet === "resultat" && <div><Label htmlFor="du">Du</Label><Input id="du" type="date" className="h-9" value={params.get("du") || ""} onChange={(e) => changer("du", e.target.value)} /></div>}
              <div><Label htmlFor="au">{onglet === "bilan" ? "Situation au" : "Au"}</Label><Input id="au" type="date" className="h-9" value={params.get("au") || ""} onChange={(e) => changer("au", e.target.value)} /></div>
            </>
          )}
        </CardContent>
        <CardContent className="p-0">
          {onglet === "resultat" && <CompteResultat requete={requete} />}
          {onglet === "bilan" && <Bilan requete={requete} />}
          {onglet === "projet" && (projet ? <RapportProjet key={projet} id={projet} />
            : <p className="px-6 py-12 text-center text-sm text-muted-foreground">Choisissez un projet.</p>)}
        </CardContent>
      </Card>
    </div>
  );
}

function ChoixProjet({ valeur, onChange }) {
  const projets = useDonnees("decaissements/projets/");
  return (
    <div className="min-w-72">
      <Label htmlFor="projet">Projet</Label>
      <Select id="projet" className="h-9" value={valeur} onChange={(e) => onChange(e.target.value)}>
        <option value="">Choisir…</option>
        {(projets.data || []).map((p) => <option key={p.id} value={p.id}>{p.libelle}</option>)}
      </Select>
    </div>
  );
}

function Rubriques({ titre, lignes, total }) {
  return (
    <table className="w-full text-sm">
      <thead>
        <tr className="border-y border-border bg-secondary/60 text-left"><th className="px-3 py-2 font-semibold" colSpan={2}>{titre}</th><th className="px-3 py-2 text-right font-semibold">FCFA</th></tr>
      </thead>
      <tbody>
        {lignes.map((l) => (
          <tr key={l.rubrique} className="border-b border-border/60">
            <td className="w-12 px-3 py-2 font-semibold tabular-nums">{l.rubrique}</td><td className="px-3 py-2">{l.intitule}</td><td className={NUM}>{fcfa(l.montant)}</td>
          </tr>
        ))}
        {lignes.length === 0 && <tr><td colSpan={3} className="px-3 py-3 text-muted-foreground">Aucun mouvement.</td></tr>}
        <tr className="font-semibold"><td className="px-3 py-2.5" colSpan={2}>Total</td><td className={NUM}>{fcfa(total)}</td></tr>
      </tbody>
    </table>
  );
}

function CompteResultat({ requete }) {
  const ressource = useDonnees("comptabilite/etats/resultat/", requete);
  return (
    <Etat ressource={ressource}>
      {(d) => (
        <>
          <div className="flex flex-wrap items-center justify-between gap-2 px-4 py-3 text-sm">
            <span className="text-muted-foreground">Exercice {d.exercice} · du {dateFr(d.du)} au {dateFr(d.au)}</span>
            <Button variant="outline" size="sm" onClick={() => exporterCsv(`compte-de-resultat-${d.exercice}.csv`, [["Côté", "Rubrique", "Intitulé", "Montant"],
              ...d.charges.map((l) => ["Charges", l.rubrique, l.intitule, l.montant]), ...d.produits.map((l) => ["Produits", l.rubrique, l.intitule, l.montant]),
              ["Résultat", "", d.resultat >= 0 ? "Excédent" : "Déficit", d.resultat]])}><Download aria-hidden="true" /> Exporter</Button>
          </div>
          <div className="grid gap-0 lg:grid-cols-2 lg:gap-4">
            <Rubriques titre="Charges" lignes={d.charges} total={d.total_charges} />
            <Rubriques titre="Produits" lignes={d.produits} total={d.total_produits} />
          </div>
          <p className="flex items-center justify-between border-t border-border px-4 py-3 text-base font-bold">
            <span>Résultat de la période <Badge variant={d.resultat >= 0 ? "success" : "destructive"} className="ml-2">{d.resultat >= 0 ? "Excédent" : "Déficit"}</Badge></span>
            <span className="tabular-nums">{fcfa(d.resultat)} FCFA</span>
          </p>
        </>
      )}
    </Etat>
  );
}

function Bilan({ requete }) {
  const ressource = useDonnees("comptabilite/etats/bilan/", requete);
  return (
    <Etat ressource={ressource}>
      {(d) => (
        <>
          <div className="flex flex-wrap items-center justify-between gap-2 px-4 py-3 text-sm">
            <span className="text-muted-foreground">Exercice {d.exercice} · situation au {dateFr(d.au)}</span>
            <span className="flex items-center gap-2">
              {d.equilibre ? <Badge variant="success">Actif = passif</Badge> : <Badge variant="destructive">Écart de {fcfa(d.total_actif - d.total_passif)} FCFA</Badge>}
              <Button variant="outline" size="sm" onClick={() => exporterCsv(`bilan-${d.exercice}.csv`, [["Côté", "Rubrique", "Intitulé", "Montant"],
                ...d.actif.map((l) => ["Actif", l.rubrique, l.intitule, l.montant]), ...d.passif.map((l) => ["Passif", l.rubrique, l.intitule, l.montant]),
                ["Passif", "", "Résultat de l'exercice", d.resultat]])}><Download aria-hidden="true" /> Exporter</Button>
            </span>
          </div>
          <div className="grid gap-0 lg:grid-cols-2 lg:gap-4">
            <Rubriques titre="Actif" lignes={d.actif} total={d.total_actif} />
            <Rubriques titre="Passif" lignes={[...d.passif, { rubrique: "", intitule: "Résultat de l'exercice (excédent ou déficit)", montant: d.resultat }]} total={d.total_passif} />
          </div>
          <p className="px-4 py-3 text-xs text-muted-foreground">Un compte de tiers ou de trésorerie figure à l'actif s'il est débiteur, au passif s'il est créditeur. La classe 9 (contributions volontaires en nature) est hors bilan.</p>
        </>
      )}
    </Etat>
  );
}

function RapportProjet({ id }) {
  const ressource = useDonnees(`comptabilite/etats/projet/${id}/`);
  return (
    <Etat ressource={ressource}>
      {(d) => (
        <>
          <div className="grid gap-3 border-y border-border p-4 sm:grid-cols-4">
            {[["Financement accordé", fcfa(d.accorde)], ["Financement reçu", fcfa(d.recu)], ["Réalisé comptable", fcfa(d.totaux.realise)], ["Taux d'exécution", pourcent(d.taux_execution)]].map(([l, v]) => (
              <div key={l}><p className="text-xs text-muted-foreground">{l}</p><p className="text-lg font-bold tabular-nums">{v}</p></div>
            ))}
          </div>
          <div className="flex justify-end px-4 py-3">
            <Button variant="outline" size="sm" onClick={() => exporterCsv(`rapport-financier-${d.projet.code}.csv`, [
              ["Ligne", "Libellé", "Budget prévu", "Engagé", "Payé", "Réalisé comptable", "Écart", "Taux"],
              ...d.lignes.map((l) => [l.code, l.libelle, l.prevu, l.engage, l.paye, l.realise, l.ecart, l.taux === null ? "" : l.taux])])}>
              <Download aria-hidden="true" /> Exporter le rapport
            </Button>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-y border-border text-left text-xs uppercase tracking-wide text-muted-foreground">
                  {["Ligne budgétaire", "Prévu", "Engagé", "Payé", "Réalisé comptable", "Écart", "Taux"].map((c, i) => (
                    <th key={c} className={`whitespace-nowrap px-3 py-2.5 font-semibold ${i ? "text-right" : ""}`}>{c}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {d.lignes.map((l) => (
                  <tr key={l.code} className="border-b border-border/60">
                    <td className="px-3 py-2"><span className="font-semibold">{l.code}</span> {l.libelle}</td>
                    <td className={NUM}>{fcfa(l.prevu)}</td><td className={NUM}>{fcfa(l.engage)}</td><td className={NUM}>{fcfa(l.paye)}</td>
                    <td className={NUM}>{fcfa(l.realise)}</td>
                    <td className={`${NUM} ${l.ecart < 0 ? "font-semibold text-destructive" : ""}`}>{fcfa(l.ecart)}</td>
                    <td className={NUM}>{pourcent(l.taux)}</td>
                  </tr>
                ))}
                <tr className="bg-muted/60 font-semibold">
                  <td className="px-3 py-2.5">Total</td>
                  {["prevu", "engage", "paye", "realise"].map((c) => <td key={c} className={NUM}>{fcfa(d.totaux[c])}</td>)}
                  <td className={NUM}>{fcfa(d.totaux.prevu - d.totaux.realise)}</td><td className={NUM}>{pourcent(d.taux_execution)}</td>
                </tr>
              </tbody>
            </table>
          </div>
          <div className="grid gap-5 p-4 lg:grid-cols-2">
            <section>
              <h3 className="mb-2 text-sm font-semibold">Financements et recettes du projet</h3>
              {d.recettes.length === 0 ? <p className="text-sm text-muted-foreground">Aucune recette attendue rattachée au projet.</p> : (
                <ul className="grid list-none gap-1 p-0 text-sm">
                  {d.recettes.map((r) => (
                    <li key={r.reference} className="flex justify-between gap-2 border-b border-border/60 py-1">
                      <span>{r.reference} · {r.tiers} · {r.libelle}</span>
                      <span className="whitespace-nowrap tabular-nums">{fcfa(r.encaisse)} / {fcfa(r.attendu)}</span>
                    </li>
                  ))}
                </ul>
              )}
            </section>
            <section>
              <h3 className="mb-2 text-sm font-semibold">Avances de mission non régularisées</h3>
              {d.avances_non_regularisees.length === 0 ? <p className="text-sm text-muted-foreground">Aucune.</p> : (
                <ul className="grid list-none gap-1 p-0 text-sm">
                  {d.avances_non_regularisees.map((a) => (
                    <li key={a.reference} className="flex justify-between gap-2 border-b border-border/60 py-1"><span>{a.reference} · {a.missionnaire}</span><span className="tabular-nums">{fcfa(a.avance)}</span></li>
                  ))}
                </ul>
              )}
            </section>
          </div>
          <p className="px-4 pb-4 text-xs text-muted-foreground">
            Engagé et payé viennent du circuit des réquisitions ; le réalisé vient des écritures validées ventilées sur le projet (factures et missions régularisées). Une dépense payée n'est pas automatiquement justifiée auprès du bailleur.
          </p>
        </>
      )}
    </Etat>
  );
}
