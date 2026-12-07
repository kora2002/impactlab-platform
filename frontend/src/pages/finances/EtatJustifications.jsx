import { useState } from "react";
import { Download } from "lucide-react";
import { Button } from "../../components/ui/Button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "../../components/ui/Card";
import { Input, Label, Select } from "../../components/ui/Input";
import { Onglets } from "../../components/ui/Onglets";
import { Etat } from "../conductor/ui";
import { exporterCsv, useDonnees } from "../conductor/outils";
import { fcfa } from "../planification/outils";
import { cn } from "../../lib/utils";

// État de justification des décaissements (CDC §14) : par fiche, par bénéficiaire et par projet
const COLONNES_DETAIL = ["Fiche", "Statut", "Demande", "Projet", "Bénéficiaire", "Décaissement initial",
  "Compléments", "Total décaissé", "Dépenses justifiées", "Retours confirmés", "Retours en attente", "Reliquat"];

export default function EtatJustifications() {
  const [filtres, setFiltres] = useState({ projet: "", du: "", au: "" });
  const [onglet, setOnglet] = useState("details");
  const projets = useDonnees("decaissements/projets/");
  const parametres = Object.fromEntries(Object.entries(filtres).filter(([, valeur]) => valeur));
  const etat = useDonnees("decaissements/etats/justifications/", parametres);

  const changer = (champ, valeur) => setFiltres((f) => ({ ...f, [champ]: valeur }));
  const suffixe = [filtres.projet ? `projet-${filtres.projet}` : "tous-projets", filtres.du || "debut", filtres.au || "fin"].join("_");

  return (
    <div className="mx-auto max-w-6xl">
      <div className="mb-5">
        <h1 className="text-[24px] font-semibold leading-tight tracking-[-0.015em]">État de justification des décaissements</h1>
        <p className="mt-1 text-sm text-muted-foreground">
          Décaissements initiaux et complémentaires, dépenses justifiées, retours de monnaie et reliquats, par bénéficiaire et par projet.
        </p>
      </div>

      <Card className="mb-5">
        <CardHeader className="pb-3"><CardTitle className="text-base">Filtres</CardTitle></CardHeader>
        <CardContent className="grid gap-3 sm:grid-cols-3">
          <div>
            <Label htmlFor="e-projet">Projet</Label>
            <Select id="e-projet" value={filtres.projet} onChange={(e) => changer("projet", e.target.value)}>
              <option value="">Tous les projets</option>
              {(projets.data || []).map((projet) => <option key={projet.id} value={projet.id}>{projet.libelle}</option>)}
            </Select>
          </div>
          <div>
            <Label htmlFor="e-du">Décaissements du</Label>
            <Input id="e-du" type="date" value={filtres.du} onChange={(e) => changer("du", e.target.value)} />
          </div>
          <div>
            <Label htmlFor="e-au">au</Label>
            <Input id="e-au" type="date" value={filtres.au} onChange={(e) => changer("au", e.target.value)} />
          </div>
        </CardContent>
      </Card>

      <Etat ressource={etat}>
        {(e) => (
          <>
            <div className="mb-5 grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
              <Chiffre libelle="Total décaissé" valeur={e.totaux.decaisse}
                note={`${fcfa(e.totaux.decaisse_initial)} initiaux · ${fcfa(e.totaux.decaisse_complements)} compléments`} />
              <Chiffre libelle="Dépenses justifiées" valeur={e.totaux.depenses_justifiees} note={`${e.totaux.nb_fiches} fiche(s)`} />
              <Chiffre libelle="Retours confirmés" valeur={e.totaux.retours_confirmes}
                note={e.totaux.retours_en_attente ? `${fcfa(e.totaux.retours_en_attente)} FCFA en attente` : "Encaissés par la trésorerie"} />
              <Chiffre libelle="Reliquat à retourner" valeur={e.totaux.reliquat}
                note={e.totaux.reliquat > 0 ? "Retour ou régularisation attendu" : "Tout est justifié"} alerte={e.totaux.reliquat > 0} />
            </div>

            <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
              <Onglets label="Vues de l'état" actif={onglet} onChange={setOnglet} onglets={[
                { id: "details", libelle: "Par fiche", compte: e.lignes.length },
                { id: "beneficiaires", libelle: "Par bénéficiaire", compte: e.par_beneficiaire.length },
                { id: "projets", libelle: "Par projet", compte: e.par_projet.length },
              ]} />
              <Exporter onglet={onglet} etat={e} suffixe={suffixe} />
            </div>

            {onglet === "details" && (
              <Tableau entetes={COLONNES_DETAIL} vide="Aucun décaissement justifié sur ces filtres." pied={[
                "", "", "", "Total", `${e.totaux.nb_fiches} fiche(s)`, fcfa(e.totaux.decaisse_initial), fcfa(e.totaux.decaisse_complements),
                fcfa(e.totaux.decaisse), fcfa(e.totaux.depenses_justifiees), fcfa(e.totaux.retours_confirmes),
                fcfa(e.totaux.retours_en_attente), fcfa(e.totaux.reliquat)]}
                lignes={e.lignes.map((l) => [
                  l.reference, l.statut_libelle, `${l.requisition_reference} · ${l.objet}`, `${l.projet_code} ${l.projet_intitule}`,
                  l.beneficiaire_nom, fcfa(l.decaisse_initial), fcfa(l.decaisse_complements), fcfa(l.decaisse),
                  fcfa(l.depenses_justifiees), fcfa(l.retours_confirmes), fcfa(l.retours_en_attente), fcfa(l.reliquat)])} />
            )}

            {onglet === "beneficiaires" && (
              <Tableau entetes={["Bénéficiaire", "Fiches", "Décaissement initial", "Compléments", "Total décaissé",
                "Dépenses justifiées", "Retours confirmés", "Retours en attente", "Reliquat"]}
                debutNombre={1}
                vide="Aucun bénéficiaire sur ces filtres."
                pied={["Total", `${e.totaux.nb_fiches}`, fcfa(e.totaux.decaisse_initial), fcfa(e.totaux.decaisse_complements),
                  fcfa(e.totaux.decaisse), fcfa(e.totaux.depenses_justifiees), fcfa(e.totaux.retours_confirmes),
                  fcfa(e.totaux.retours_en_attente), fcfa(e.totaux.reliquat)]}
                lignes={e.par_beneficiaire.map((g) => [
                  g.nom, g.nb_fiches, fcfa(g.decaisse_initial), fcfa(g.decaisse_complements), fcfa(g.decaisse),
                  fcfa(g.depenses_justifiees), fcfa(g.retours_confirmes), fcfa(g.retours_en_attente), fcfa(g.reliquat)])} />
            )}

            {onglet === "projets" && (
              <Tableau entetes={["Code", "Projet", "Fiches", "Décaissement initial", "Compléments", "Total décaissé",
                "Dépenses justifiées", "Retours confirmés", "Retours en attente", "Reliquat"]}
                debutNombre={2}
                vide="Aucun projet sur ces filtres."
                pied={["", "Total", `${e.totaux.nb_fiches}`, fcfa(e.totaux.decaisse_initial), fcfa(e.totaux.decaisse_complements),
                  fcfa(e.totaux.decaisse), fcfa(e.totaux.depenses_justifiees), fcfa(e.totaux.retours_confirmes),
                  fcfa(e.totaux.retours_en_attente), fcfa(e.totaux.reliquat)]}
                lignes={e.par_projet.map((g) => [
                  g.code, g.intitule, g.nb_fiches, fcfa(g.decaisse_initial), fcfa(g.decaisse_complements), fcfa(g.decaisse),
                  fcfa(g.depenses_justifiees), fcfa(g.retours_confirmes), fcfa(g.retours_en_attente), fcfa(g.reliquat)])} />
            )}
          </>
        )}
      </Etat>
    </div>
  );
}

function Chiffre({ libelle, valeur, note, alerte }) {
  return (
    <Card>
      <CardHeader className="pb-1"><CardDescription>{libelle}</CardDescription></CardHeader>
      <CardContent>
        <p className={cn("text-2xl font-bold tabular-nums", alerte ? "text-warning" : "text-foreground")}>
          {fcfa(valeur)} <span className="text-sm font-semibold text-muted-foreground">FCFA</span>
        </p>
        <p className="mt-1 text-xs text-muted-foreground">{note}</p>
      </CardContent>
    </Card>
  );
}

function Tableau({ entetes, lignes, pied, vide, debutNombre = 5 }) {
  if (lignes.length === 0) return <p className="rounded-lg border border-border bg-card px-6 py-8 text-center text-sm text-muted-foreground">{vide}</p>;
  return (
    <Card>
      <CardContent className="overflow-x-auto p-0">
        <table className="w-full text-sm">
          <thead>
            <tr className="border-b border-border text-left text-xs uppercase tracking-wide text-muted-foreground">
              {entetes.map((entete, i) => (
                <th key={entete} className={cn("whitespace-nowrap px-4 py-3 font-semibold", i >= debutNombre && "text-right")}>{entete}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {lignes.map((ligne, index) => (
              <tr key={`${ligne[0]}-${index}`} className="border-b border-border/70 last:border-0">
                {ligne.map((cellule, i) => (
                  <td key={i} className={cn("px-4 py-2.5", i < debutNombre ? "whitespace-nowrap" : "text-right tabular-nums", i === 0 && "font-semibold")}>
                    {cellule}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
          {pied && (
            <tfoot>
              <tr className="border-t-2 border-border bg-muted/40 text-sm font-bold">
                {pied.map((cellule, i) => (
                  <td key={i} className={cn("px-4 py-3", i < debutNombre ? "whitespace-nowrap" : "text-right tabular-nums")}>{cellule}</td>
                ))}
              </tr>
            </tfoot>
          )}
        </table>
      </CardContent>
    </Card>
  );
}

function Exporter({ onglet, etat, suffixe }) {
  const exporter = () => {
    const e = etat;
    if (onglet === "details") {
      exporterCsv(`etat-justifications_${suffixe}.csv`, [COLONNES_DETAIL, ...e.lignes.map((l) => [
        l.reference, l.statut_libelle, l.requisition_reference, `${l.projet_code} ${l.projet_intitule}`, l.beneficiaire_nom,
        l.decaisse_initial, l.decaisse_complements, l.decaisse, l.depenses_justifiees, l.retours_confirmes,
        l.retours_en_attente, l.reliquat])]);
      return;
    }
    const parBeneficiaire = onglet === "beneficiaires";
    const entetes = parBeneficiaire
      ? ["Bénéficiaire", "Fiches", "Décaissement initial", "Compléments", "Total décaissé", "Dépenses justifiées", "Retours confirmés", "Retours en attente", "Reliquat"]
      : ["Code", "Projet", "Fiches", "Décaissement initial", "Compléments", "Total décaissé", "Dépenses justifiées", "Retours confirmés", "Retours en attente", "Reliquat"];
    const groupes = parBeneficiaire ? e.par_beneficiaire : e.par_projet;
    exporterCsv(`etat-justifications_${parBeneficiaire ? "beneficiaires" : "projets"}_${suffixe}.csv`, [entetes, ...groupes.map((g) => [
      ...(parBeneficiaire ? [g.nom] : [g.code, g.intitule]),
      g.nb_fiches, g.decaisse_initial, g.decaisse_complements, g.decaisse, g.depenses_justifiees, g.retours_confirmes,
      g.retours_en_attente, g.reliquat])]);
  };

  return (
    <Button variant="outline" size="sm" onClick={exporter}>
      <Download aria-hidden="true" /> Exporter ({onglet === "details" ? "fiches" : onglet === "beneficiaires" ? "bénéficiaires" : "projets"})
    </Button>
  );
}
