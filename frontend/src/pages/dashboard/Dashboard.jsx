import { useEffect, useState } from "react";
import { CircleCheck, ClipboardList, FileSpreadsheet, FileText, TrendingUp, TriangleAlert, Users, Wallet } from "lucide-react";
import api from "../../services/api";
import { Button } from "../../components/ui/Button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "../../components/ui/Card";
import { pluriel } from "../conductor/outils";
import { cn } from "../../lib/utils";

export default function Dashboard() {
  const [data, setData] = useState(null);
  const [chargement, setChargement] = useState(true);

  useEffect(() => {
    api.get("dashboard/").then((res) => {
      setData(res.data);
    }).finally(() => setChargement(false));
  }, []);

  const handleExport = (format) => {
    api.get(`dashboard/export/${format}/`, { responseType: "blob" })
      .then((res) => {
        const url = window.URL.createObjectURL(res.data);
        const a = document.createElement("a");
        a.href = url;
        a.download = `rapport_impact_impactlab.${format === "excel" ? "xlsx" : "pdf"}`;
        a.click();
        window.URL.revokeObjectURL(url);
      })
      .catch(() => alert("L'export n'a pas abouti. Réessayez dans un instant."));
  };

  if (chargement) return <div className="squelette" style={{ height: "220px" }} role="status" aria-label="Chargement en cours" />;
  if (!data) return <div className="p-8 text-center text-sm text-muted-foreground" role="alert">Le tableau de bord n'a pas pu se charger. Vérifiez votre connexion, puis rechargez la page.</div>;

  const { beneficiaires, programmes, inscriptions, insertion, financements, repartition_localite } = data;

  return (
    <div>
      <div className="mb-6 flex flex-wrap items-end justify-between gap-4">
        <div className="min-w-0">
          <p className="text-[11px] font-semibold uppercase tracking-[0.07em] text-muted-foreground">Impact</p>
          <h1 className="mt-1 text-[24px] font-semibold leading-tight tracking-[-0.015em]">Tableau de bord</h1>
          <p className="mt-1 text-[13.5px] text-muted-foreground">Ce que nos programmes changent, en un coup d'œil.</p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Button variant="outline" onClick={() => handleExport("excel")}>
            <FileSpreadsheet aria-hidden="true" /> Export Excel
          </Button>
          <Button variant="outline" onClick={() => handleExport("pdf")}>
            <FileText aria-hidden="true" /> Export PDF
          </Button>
        </div>
      </div>

      {/* Les quatre chiffres clés, groupés dans une seule carte comme le bandeau d'indicateurs du template */}
      <Card className="overflow-hidden">
        <div className="grid gap-px bg-border sm:grid-cols-2 xl:grid-cols-4">
          <Metrique icone={Users} libelle="Bénéficiaires accompagnés" valeur={beneficiaires.total}
            note={`${pluriel(beneficiaires.femmes, "femme")} · ${pluriel(beneficiaires.hommes, "homme")}`} />
          <Metrique icone={ClipboardList} libelle="Programmes actifs" valeur={programmes.actifs}
            note={`sur ${pluriel(programmes.total, "programme")}`} />
          <Metrique icone={TrendingUp} libelle="Taux d'insertion" valeur={`${insertion.taux_insertion} %`}
            note={`${pluriel(insertion.total_inseres, "bénéficiaire")} inséré(s)`} />
          <Metrique icone={Wallet} libelle="Financements réalisés" valeur={formatMontant(financements.total_realise)}
            note={`Taux d'exécution : ${financements.taux_execution} %`} />
        </div>
      </Card>

      <div className="mt-5 grid gap-5 lg:grid-cols-3">
        <Card>
          <CardHeader>
            <CardTitle>Indicateur de parité</CardTitle>
            <CardDescription>Part des femmes parmi les bénéficiaires.</CardDescription>
          </CardHeader>
          <CardContent>
            <div className="flex items-center gap-5">
              <svg viewBox="0 0 120 120" className="size-28 shrink-0" role="img"
                aria-label={`${beneficiaires.taux_parite} % de femmes, ${beneficiaires.femmes} femmes et ${beneficiaires.hommes} hommes`}>
                <circle cx="60" cy="60" r="50" fill="none" stroke="var(--bordure)" strokeWidth="10" />
                <circle cx="60" cy="60" r="50" fill="none" stroke="var(--bleu)" strokeWidth="10"
                  strokeDasharray={`${(beneficiaires.taux_parite / 100) * 314} 314`}
                  strokeLinecap="round" transform="rotate(-90 60 60)" />
                <text x="60" y="57" textAnchor="middle" fontSize="22" fontWeight="600" fill="#16181D">{beneficiaires.taux_parite} %</text>
                <text x="60" y="73" textAnchor="middle" fontSize="10" fill="#62676F">femmes</text>
              </svg>
              <div className="min-w-0 flex-1 space-y-2">
                <p className="flex items-center gap-2 text-[13px]">
                  <span className="size-2.5 shrink-0 rounded-full bg-primary" aria-hidden="true" />
                  Femmes <span className="ml-auto font-semibold tabular-nums">{beneficiaires.femmes}</span>
                </p>
                <p className="flex items-center gap-2 text-[13px]">
                  <span className="size-2.5 shrink-0 rounded-full bg-muted" aria-hidden="true" />
                  Hommes <span className="ml-auto font-semibold tabular-nums">{beneficiaires.hommes}</span>
                </p>
              </div>
            </div>
            <p className={cn("mt-4 flex items-center gap-2 rounded-lg px-3 py-2 text-[12.5px] font-medium",
              beneficiaires.parite_atteinte ? "bg-success-soft text-success" : "bg-warning-soft text-warning")}>
              {beneficiaires.parite_atteinte
                ? <><CircleCheck className="size-4 shrink-0" aria-hidden="true" /> Objectif de 43 % atteint</>
                : <><TriangleAlert className="size-4 shrink-0" aria-hidden="true" /> Objectif de 43 % pas encore atteint</>}
            </p>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Inscriptions</CardTitle>
            <CardDescription>La vie des inscriptions aux programmes.</CardDescription>
          </CardHeader>
          <CardContent>
            <Ligne libelle="Total inscriptions" valeur={inscriptions.total} />
            <Ligne libelle="Validées" valeur={inscriptions.validees} teinte="success" />
            <Ligne libelle="En attente" valeur={inscriptions.en_attente} teinte="warning" />
            <Ligne libelle="Taux d'abandon" valeur={`${inscriptions.taux_abandon} %`} teinte={inscriptions.taux_abandon > 0 ? "destructive" : undefined} />
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Suivi insertion 3/6/12 mois</CardTitle>
            <CardDescription>Ce que deviennent les bénéficiaires suivis.</CardDescription>
          </CardHeader>
          <CardContent>
            {insertion.par_statut.length === 0 ? (
              <p className="py-6 text-center text-[13.5px] text-muted-foreground">Aucun suivi d'insertion enregistré.</p>
            ) : insertion.par_statut.map((s) => (
              <Ligne key={s.statut_insertion} libelle={formatStatut(s.statut_insertion)} valeur={s.total} />
            ))}
          </CardContent>
        </Card>
      </div>

      {repartition_localite.length > 0 && (
        <Card className="mt-5">
          <CardHeader>
            <CardTitle>Répartition géographique</CardTitle>
            <CardDescription>Les localités qui rassemblent le plus de bénéficiaires.</CardDescription>
          </CardHeader>
          <CardContent>
            <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 xl:grid-cols-6">
              {repartition_localite.slice(0, 6).map((loc) => (
                <div key={loc.localite} className="rounded-lg border border-border bg-muted/40 px-3 py-3 text-center">
                  <p className="truncate text-[12px] text-muted-foreground">{loc.localite || "Non renseigné"}</p>
                  <p className="mt-1 text-[22px] font-semibold leading-none tracking-[-0.02em] tabular-nums">{loc.total}</p>
                  <p className="mt-1 text-[11.5px] text-muted-foreground">bénéficiaires</p>
                </div>
              ))}
            </div>
          </CardContent>
        </Card>
      )}
    </div>
  );
}

/** Un chiffre du bandeau : icône discrète, libellé, valeur, note. */
function Metrique({ icone: Icone, libelle, valeur, note }) {
  return (
    <div className="bg-card p-5">
      <div className="flex items-center gap-2.5">
        <span className="flex size-8 shrink-0 items-center justify-center rounded-md border border-border bg-muted/40 text-muted-foreground">
          <Icone className="size-4" aria-hidden="true" />
        </span>
        <p className="text-[12.5px] font-medium text-muted-foreground">{libelle}</p>
      </div>
      <p className="mt-4 text-[26px] font-semibold leading-none tracking-[-0.02em] tabular-nums">{valeur}</p>
      {note && <p className="mt-2 text-[12px] text-muted-foreground">{note}</p>}
    </div>
  );
}

const TEINTES = {
  success: "bg-success-soft text-success",
  warning: "bg-warning-soft text-warning",
  destructive: "bg-destructive-soft text-destructive",
};

/** Ligne « libellé — valeur » d'une carte de synthèse. */
function Ligne({ libelle, valeur, teinte }) {
  return (
    <div className="flex items-center justify-between gap-3 border-b border-border/70 py-2.5 text-[13.5px] last:border-0">
      <span className="min-w-0 truncate text-muted-foreground">{libelle}</span>
      <span className={cn("shrink-0 rounded-md px-2 py-0.5 font-semibold tabular-nums", teinte ? TEINTES[teinte] : "text-foreground")}>
        {valeur}
      </span>
    </div>
  );
}

function formatMontant(montant) {
  if (!montant) return "0 FCFA";
  if (montant >= 1000000) return `${(montant / 1000000).toFixed(1)}M FCFA`;
  if (montant >= 1000) return `${(montant / 1000).toFixed(0)}K FCFA`;
  return `${montant} FCFA`;
}

function formatStatut(statut) {
  const map = {
    emploi_salarie: "Emploi salarié",
    entrepreneuriat: "Entrepreneuriat",
    formation: "Formation continue",
    sans_solution: "Sans solution",
    non_repondu: "Non répondu",
  };
  return map[statut] || statut;
}
