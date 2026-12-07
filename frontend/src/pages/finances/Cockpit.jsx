import { Link } from "react-router-dom";
import { ArrowRight, Banknote, Clock, Download, Signature, Wallet } from "lucide-react";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { useAuth } from "../../contexts/useAuth";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "../../components/ui/Card";
import { useProjetActif } from "../../components/layout/projet";
import { Etat } from "../conductor/ui";
import { exporterCsv, pluriel, useDonnees } from "../conductor/outils";
import { fcfa } from "../planification/outils";
import { moisFr } from "./outils";
import { cn } from "../../lib/utils";

const millions = (n) => (n >= 1_000_000 ? `${(n / 1_000_000).toLocaleString("fr-FR", { maximumFractionDigits: 1 })} M` : fcfa(n));
const compact = (n) => (n >= 1_000_000 ? `${Math.round(n / 100_000) / 10} M` : n >= 1_000 ? `${Math.round(n / 1_000)} k` : n);
const pourcent = (part, tout) => (tout ? Math.round((part / tout) * 100) : 0);
const joursDepuis = (iso) => Math.max(0, Math.floor((Date.now() - new Date(iso).getTime()) / 86_400_000));
const moisCourt = (cle) => {
  const [annee, mois] = cle.split("-").map(Number);
  return new Date(annee, mois - 1, 1).toLocaleDateString("fr-FR", { month: "short" }).replace(".", "");
};

// Cockpit Finances : où en est l'argent du projet actif, et ce qui attend la personne connectée
export default function Cockpit() {
  const { utilisateur } = useAuth();
  const [projet] = useProjetActif();
  const projets = useDonnees("decaissements/projets/");
  const cockpit = useDonnees("decaissements/cockpit/", projet ? { projet } : undefined);
  const libelleProjet = (projets.data || []).find((p) => String(p.id) === String(projet))?.libelle || "Tous les projets";
  const prenom = (utilisateur?.nom || utilisateur?.username || "").split(" ")[0];
  const mois = new Date().toLocaleDateString("fr-FR", { month: "long", year: "numeric" });

  return (
    <div className="mx-auto max-w-6xl">
      <div className="mb-6 flex flex-wrap items-end justify-between gap-4">
        <div className="min-w-0">
          <p className="max-w-[70ch] truncate text-xs font-semibold uppercase tracking-[0.06em] text-muted-foreground">{libelleProjet} · {mois}</p>
          <h1 className="text-[24px] font-semibold leading-tight tracking-[-0.015em]">Bonjour {prenom}</h1>
          <p className="mt-1.5 text-sm text-muted-foreground">Où en est l'argent du projet, et ce qui attend votre action.</p>
        </div>
        {cockpit.data?.par_ligne.length > 0 && (
          <button onClick={() => exporterRapport(cockpit.data, libelleProjet)}
            className="inline-flex h-9 items-center gap-1.5 rounded-md border border-input bg-card px-3 text-sm font-semibold hover:bg-accent">
            <Download className="size-4" aria-hidden="true" /> Rapport d'exécution
          </button>
        )}
      </div>

      <Etat ressource={cockpit}>
        {(c) => (
          <div className="grid grid-cols-1 gap-5">
            <Indicateurs c={c} />
            <div className="grid grid-cols-1 gap-5 lg:grid-cols-3">
              <PaiementsMois mois={c.paye_par_mois} />
              <Repartition totaux={c.totaux} />
            </div>
            <div className="grid grid-cols-1 gap-5 lg:grid-cols-[minmax(0,1.35fr)_minmax(0,1fr)]">
              <Execution lignes={c.par_ligne} />
              <ATraiter file={c.a_traiter} />
            </div>
          </div>
        )}
      </Etat>
    </div>
  );
}

// ─── Les quatre indicateurs ───────────────────────────────────────────────────

function Indicateurs({ c }) {
  const { totaux, caisse } = c;
  const payeSurLeMois = c.paye_par_mois.at(-1)?.montant || 0;
  const aDesPaiements = c.paye_par_mois.some((m) => m.montant > 0);
  return (
    <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
      <Indicateur icone={Wallet} libelle="Budget payé" valeur={millions(totaux.paye)}
        detail={`${pourcent(totaux.paye, totaux.prevu)} % du budget prévu (${millions(totaux.prevu)})`}>
        {aDesPaiements && (
          <Courbe valeurs={c.paye_par_mois.map((m) => m.montant)} titre={`Payé par mois depuis ${moisFr(c.paye_par_mois[0].mois)} ; ce mois-ci : ${fcfa(payeSurLeMois)} FCFA`} />
        )}
      </Indicateur>
      <Indicateur icone={Signature} libelle="Engagé" valeur={millions(totaux.engage)}
        detail={`${pluriel(c.nb_bons, "bon")} de commande · ${millions(totaux.reserve)} réservés`} />
      <Indicateur icone={Clock} libelle="Délai moyen" valeur={c.delai_moyen === null ? "—" : `${c.delai_moyen.toLocaleString("fr-FR")} j`}
        alerte={c.delais_incoherents > 0}
        detail={c.delais_incoherents
          ? `${pluriel(c.delais_incoherents, "paiement")} daté(s) avant leur demande, écarté(s) de la moyenne`
          : c.nb_payees ? `de la demande au paiement, sur ${pluriel(c.nb_payees, "paiement")}` : "Aucun paiement encore"} />
      <Indicateur icone={Banknote} libelle="Caisse" valeur={fcfa(caisse.solde)} alerte={caisse.alertes.length > 0}
        detail={caisse.alertes[0] || `Fonds ${fcfa(caisse.fonds)} · plafond ${fcfa(caisse.plafond)}`}>
        {/* Jauge jusqu'au plafond, avec un repère au fonds de caisse */}
        <div className="relative mt-3 h-1.5 rounded-full bg-muted" role="img" aria-label={`Solde ${fcfa(caisse.solde)} sur un plafond de ${fcfa(caisse.plafond)} FCFA`}>
          <div className={cn("h-full rounded-full", caisse.alertes.length ? "bg-warning" : "bg-success")}
            style={{ width: `${Math.min(100, pourcent(caisse.solde, caisse.plafond))}%` }} />
          <div className="absolute -top-1 h-3.5 w-px bg-muted-foreground" style={{ left: `${pourcent(caisse.fonds, caisse.plafond)}%` }} />
        </div>
      </Indicateur>
    </div>
  );
}

function Indicateur({ icone: Icone, libelle, valeur, detail, alerte, children }) {
  return (
    <Card className="p-5">
      <div className="flex items-center gap-2.5">
        <span className="flex size-8 shrink-0 items-center justify-center rounded-md border border-border bg-muted/40 text-muted-foreground">
          <Icone className="size-4" aria-hidden="true" />
        </span>
        <p className="text-[12.5px] font-medium text-muted-foreground">{libelle}</p>
      </div>
      <p className={cn("mt-4 text-[26px] font-semibold leading-none tracking-[-0.02em] tabular-nums", alerte ? "text-warning" : "text-foreground")}>
        {valeur}
      </p>
      <p className={cn("mt-2 text-xs", alerte ? "font-semibold text-warning" : "text-muted-foreground")}>{detail}</p>
      {children}
    </Card>
  );
}

/** Petite courbe des six derniers mois ; le titre en donne la lecture aux lecteurs d'écran. */
function Courbe({ valeurs, titre }) {
  const max = Math.max(1, ...valeurs);
  const points = valeurs.map((v, i) => `${(i / (valeurs.length - 1)) * 100},${28 - (v / max) * 24}`).join(" ");
  return (
    <svg viewBox="0 0 100 30" preserveAspectRatio="none" className="mt-3 h-8 w-full" role="img" aria-label={titre}>
      <title>{titre}</title>
      <polyline points={points} fill="none" stroke="var(--vert)" strokeWidth="2" vectorEffect="non-scaling-stroke" strokeLinejoin="round" />
    </svg>
  );
}

// ─── Graphiques de la période ─────────────────────────────────────────────────

/** Paiements effectués mois par mois : les six derniers mois, en barres. */
function PaiementsMois({ mois }) {
  const donnees = mois.map((m) => ({ mois: moisCourt(m.mois), montant: m.montant }));
  const total = donnees.reduce((somme, m) => somme + m.montant, 0);
  return (
    <Card className="lg:col-span-2">
      <CardHeader>
        <CardTitle>Paiements des six derniers mois</CardTitle>
        <CardDescription>Total payé sur la période : {fcfa(total)} FCFA.</CardDescription>
      </CardHeader>
      <CardContent>
        {total === 0 ? (
          <p className="flex h-[228px] flex-col items-center justify-center gap-2 rounded-lg border border-dashed border-border text-sm text-muted-foreground">
            <Banknote className="size-5" aria-hidden="true" />
            Aucun paiement sur les six derniers mois.
          </p>
        ) : (
        <div role="img" aria-label={`Paiements par mois de ${moisFr(mois[0].mois)} à ${moisFr(mois.at(-1).mois)}, ${fcfa(total)} FCFA au total.`}>
          <ResponsiveContainer width="100%" height={228}>
            <BarChart data={donnees} margin={{ top: 4, right: 4, bottom: 0, left: 0 }}>
              <defs>
                <linearGradient id="paiements" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="0%" stopColor="#1F75BE" />
                  <stop offset="100%" stopColor="#155A94" />
                </linearGradient>
              </defs>
              <CartesianGrid stroke="var(--bordure)" vertical={false} />
              <XAxis dataKey="mois" tickLine={false} axisLine={false} tickMargin={8} fontSize={12} stroke="#8A94A0" />
              <YAxis tickLine={false} axisLine={false} width={62} fontSize={12} tickFormatter={compact} stroke="#8A94A0" />
              <Tooltip
                cursor={{ fill: "rgba(31, 117, 190, 0.06)" }}
                formatter={(v) => [`${fcfa(v)} FCFA`, "Payé"]}
                contentStyle={{ borderRadius: 10, border: "1px solid var(--bordure)", fontSize: 12, boxShadow: "var(--ombre)" }}
              />
              <Bar dataKey="montant" fill="url(#paiements)" radius={[6, 6, 0, 0]} maxBarSize={46} />
            </BarChart>
          </ResponsiveContainer>
        </div>
        )}
      </CardContent>
    </Card>
  );
}

/** Où est parti le budget prévu : payé, engagé non payé, encore disponible. */
function Repartition({ totaux }) {
  const parts = [
    { cle: "paye", label: "Payé", montant: totaux.paye, couleur: "bg-success" },
    { cle: "engage", label: "Engagé, non payé", montant: Math.max(0, totaux.engage - totaux.paye), couleur: "bg-primary/45" },
    { cle: "disponible", label: "Encore disponible", montant: Math.max(0, totaux.disponible), couleur: "bg-muted" },
  ];
  const total = Math.max(1, parts.reduce((somme, p) => somme + p.montant, 0));
  return (
    <Card>
      <CardHeader>
        <CardTitle>Répartition du budget</CardTitle>
        <CardDescription>{fcfa(totaux.prevu)} FCFA prévus sur le projet.</CardDescription>
      </CardHeader>
      <CardContent>
        <div className="flex h-3 overflow-hidden rounded-full bg-muted" role="img"
          aria-label={parts.map((p) => `${p.label} ${pourcent(p.montant, total)} %`).join(", ")}>
          {parts.map((p) => (
            <div key={p.cle} className={p.couleur} style={{ width: `${pourcent(p.montant, total)}%` }} />
          ))}
        </div>
        <ul className="mt-5 grid list-none gap-3">
          {parts.map((p) => (
            <li key={p.cle} className="flex items-center gap-2.5 text-sm">
              <span className={cn("size-2.5 shrink-0 rounded-full", p.couleur)} aria-hidden="true" />
              <span className="min-w-0 flex-1 truncate text-muted-foreground">{p.label}</span>
              <span className="shrink-0 font-semibold tabular-nums">{fcfa(p.montant)}</span>
              <span className="w-9 shrink-0 text-right text-xs tabular-nums text-muted-foreground">{pourcent(p.montant, total)} %</span>
            </li>
          ))}
        </ul>
      </CardContent>
    </Card>
  );
}

// ─── Exécution par ligne budgétaire ───────────────────────────────────────────

function Execution({ lignes }) {
  return (
    <Card>
      <CardHeader>
        <CardTitle>Exécution par ligne budgétaire</CardTitle>
        <CardDescription>Payé en vert, engagé et réservé en bleu clair ; en orange au-delà de 90 % du prévu.</CardDescription>
      </CardHeader>
      <CardContent>
        {lignes.length === 0 ? (
          <p className="py-6 text-center text-sm text-muted-foreground">
            Aucune ligne budgétaire. <Link to="/finances/budgets" className="font-semibold text-primary hover:underline">Saisir le budget</Link>
          </p>
        ) : (
          <ul className="grid list-none gap-4">
            {lignes.map((l) => {
              const consomme = pourcent(l.prevu - l.disponible, l.prevu);
              const paye = pourcent(l.paye, l.prevu);
              return (
                <li key={l.id}>
                  <div className="mb-1.5 flex items-baseline justify-between gap-3 text-sm">
                    <span className="truncate"><span className="font-semibold">{l.code}</span> {l.libelle}</span>
                    <span className={cn("shrink-0 tabular-nums", consomme > 90 ? "font-semibold text-warning" : "text-muted-foreground")}>
                      {paye} % payé{consomme > paye ? ` · ${consomme} % utilisé` : ""}
                    </span>
                  </div>
                  <div className="relative h-2.5 rounded-full bg-muted" role="img"
                    aria-label={`${l.code} : ${fcfa(l.paye)} payés et ${fcfa(l.prevu - l.disponible)} utilisés sur ${fcfa(l.prevu)} FCFA prévus`}>
                    <div className={cn("absolute inset-y-0 left-0 rounded-full", consomme > 90 ? "bg-warning/40" : "bg-primary/25")} style={{ width: `${Math.min(100, consomme)}%` }} />
                    <div className="absolute inset-y-0 left-0 rounded-full bg-success" style={{ width: `${Math.min(100, paye)}%` }} />
                  </div>
                </li>
              );
            })}
          </ul>
        )}
      </CardContent>
    </Card>
  );
}

// ─── Ce qui attend la personne connectée ──────────────────────────────────────

function ATraiter({ file }) {
  return (
    <Card>
      <CardHeader>
        <div className="flex items-center justify-between">
          <CardTitle>À traiter</CardTitle>
          <span className="rounded-full bg-muted px-2.5 py-0.5 text-xs font-semibold text-muted-foreground">{file.length}</span>
        </div>
        <CardDescription>Les demandes qui attendent votre action, les plus anciennes d'abord.</CardDescription>
      </CardHeader>
      <CardContent>
        {file.length === 0 ? (
          <p className="py-6 text-center text-sm text-muted-foreground">Rien ne vous attend pour le moment.</p>
        ) : (
          <ul className="grid list-none grid-cols-1 gap-1">
            {file.map((r) => {
              const jours = joursDepuis(r.depuis);
              const initiales = r.demandeur.split(/\s+/).slice(0, 2).map((m) => m[0]?.toUpperCase()).join("");
              return (
                <li key={r.id}>
                  <Link to={`/finances/requisitions/${r.id}`} className="flex items-center gap-3 rounded-md px-2 py-2 hover:bg-accent">
                    <span className="flex size-8 shrink-0 items-center justify-center rounded-full bg-secondary text-xs font-bold text-secondary-foreground" aria-hidden="true">{initiales}</span>
                    <span className="min-w-0 flex-1">
                      <span className="block truncate text-sm font-semibold">{r.action} · {r.reference}</span>
                      <span className="block truncate text-xs text-muted-foreground">{r.objet} · {r.demandeur}</span>
                    </span>
                    <span className={cn("shrink-0 text-xs tabular-nums", jours > 3 ? "font-semibold text-destructive" : "text-muted-foreground")}>
                      {jours === 0 ? "aujourd'hui" : `${jours} j`}
                    </span>
                    <ArrowRight className="size-4 shrink-0 text-muted-foreground" aria-hidden="true" />
                  </Link>
                </li>
              );
            })}
          </ul>
        )}
      </CardContent>
    </Card>
  );
}

function exporterRapport(c, libelleProjet) {
  exporterCsv(`execution_${libelleProjet.replace(/\W+/g, "_")}.csv`, [
    ["Code", "Ligne", "Prévu", "Réservé", "Engagé", "Liquidé", "Payé", "Disponible", "Exécution (%)"],
    ...c.par_ligne.map((l) => [l.code, l.libelle, l.prevu, l.reserve, l.engage, l.liquide, l.paye, l.disponible, pourcent(l.paye, l.prevu)]),
    ["", "Total", c.totaux.prevu, c.totaux.reserve, c.totaux.engage, c.totaux.liquide, c.totaux.paye, c.totaux.disponible, pourcent(c.totaux.paye, c.totaux.prevu)],
  ]);
}
