import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import { Plane, Plus } from "lucide-react";
import api from "../../services/api";
import { Badge } from "../../components/ui/Badge";
import { Button } from "../../components/ui/Button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "../../components/ui/Card";
import { Input, Label, Select, Textarea } from "../../components/ui/Input";
import { Etat } from "../conductor/ui";
import { useDonnees } from "../conductor/outils";
import { fcfa } from "../planification/outils";
import { messageErreur } from "./outils";

const STATUTS = { soumise: "warning", approuvee: "primary", avance: "primary", justifiee: "warning", regularisee: "success", rejetee: "destructive" };
const dateFr = (iso) => (iso ? new Date(iso).toLocaleDateString("fr-FR") : "—");
const aujourdhui = () => new Date().toISOString().slice(0, 10);

// Ordres de mission (CDC §8) : demande, approbation, avance à justifier, rapport, régularisation du reliquat
export default function Missions() {
  const { id } = useParams();
  return id ? <FicheMission key={id} id={id} /> : <ListeMissions />;
}

function ListeMissions() {
  const missions = useDonnees("comptabilite/missions/");
  return (
    <div className="mx-auto max-w-6xl">
      <div className="mb-5">
        <h1 className="text-[24px] font-semibold leading-tight tracking-[-0.015em]">Missions</h1>
        <p className="mt-1 text-sm text-muted-foreground">Une avance de mission est une avance à justifier : elle devient une charge du projet seulement à la régularisation, sur pièces.</p>
      </div>
      <div className="grid gap-5 2xl:grid-cols-[minmax(0,1fr)_380px]">
        <Card>
          <CardContent className="p-0">
            <Etat ressource={missions}>
              {(liste) => liste.length === 0 ? <p className="px-6 py-12 text-center text-sm text-muted-foreground">Aucune mission pour l'instant.</p> : (
                <div className="overflow-x-auto">
                  <table className="w-full text-sm">
                    <thead>
                      <tr className="border-b border-border text-left text-xs uppercase tracking-wide text-muted-foreground">
                        {["Mission", "Missionnaire", "Dates", "Projet"].map((c) => <th key={c} className="whitespace-nowrap px-4 py-3 font-semibold">{c}</th>)}
                        <th className="whitespace-nowrap px-4 py-3 text-right font-semibold">Avance</th>
                      </tr>
                    </thead>
                    <tbody>
                      {liste.map((m) => (
                        <tr key={m.id} className="border-b border-border/70 last:border-0">
                          <td className="px-4 py-3">
                            <Link to={`/finances/missions/${m.id}`} className="font-semibold text-primary hover:underline">{m.reference}</Link>{" "}
                            <Badge variant={STATUTS[m.statut]}>{m.statut_libelle}</Badge>
                            {m.actions.length > 0 && <Badge variant="warning" className="ml-1">Pour vous</Badge>}
                            <span className="block">{m.destination} · {m.objet}</span>
                          </td>
                          <td className="whitespace-nowrap px-4 py-3">{m.missionnaire_nom}</td>
                          <td className="whitespace-nowrap px-4 py-3">{dateFr(m.debut)} au {dateFr(m.fin)} <span className="text-muted-foreground">({m.duree} j)</span></td>
                          <td className="whitespace-nowrap px-4 py-3">{m.projet_code} · {m.ligne_code}</td>
                          <td className="whitespace-nowrap px-4 py-3 text-right tabular-nums">{fcfa(m.avance)}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </Etat>
          </CardContent>
        </Card>
        <Card className="max-w-xl self-start 2xl:max-w-none">
          <CardHeader><CardTitle>Demander une mission</CardTitle><CardDescription>Frais calculés au barème, ordre de mission et visa d'accueil : la demande se fait dans Logistique.</CardDescription></CardHeader>
          <CardContent><Link to="/logistique?onglet=missions" className="font-semibold text-primary hover:underline"><Plus aria-hidden="true" className="inline size-4" /> Demander une mission</Link></CardContent>
        </Card>
      </div>
    </div>
  );
}

function FicheMission({ id }) {
  const mission = useDonnees(`comptabilite/missions/${id}/`);
  const comptes = useDonnees("comptabilite/tresorerie/");
  const [form, setForm] = useState({ motif: "", compte_tresorerie: "", date: aujourdhui(), depenses: "", rapport: "" });
  const [erreur, setErreur] = useState("");
  const agir = (action) => {
    setErreur("");
    api.post(`comptabilite/missions/${id}/${action}/`, form).then(() => mission.recharger()).catch((err) => setErreur(messageErreur(err)));
  };
  const choixCompte = (
    <Select aria-label="Compte de trésorerie" value={form.compte_tresorerie} onChange={(e) => setForm({ ...form, compte_tresorerie: e.target.value })}>
      <option value="">Compte de trésorerie…</option>
      {(comptes.data || []).filter((c) => c.actif).map((c) => <option key={c.id} value={c.id}>{c.libelle}</option>)}
    </Select>
  );

  return (
    <Etat ressource={mission}>
      {(m) => {
        const ecart = m.depenses === null ? null : m.avance - m.depenses;
        return (
          <div className="mx-auto max-w-6xl">
            <p className="text-sm text-muted-foreground"><Link to="/finances/missions" className="hover:underline">Missions</Link> · <Link to={`/logistique/missions/${m.id}`} className="hover:underline">Ordre de mission, frais au barème et visa d'accueil</Link></p>
            <h1 className="mb-1 flex flex-wrap items-center gap-2 text-[24px] font-semibold leading-tight tracking-[-0.015em]">{m.reference} <Badge variant={STATUTS[m.statut]}>{m.statut_libelle}</Badge></h1>
            <p className="mb-5 text-sm text-muted-foreground">{m.missionnaire_nom} · {m.destination} · {dateFr(m.debut)} au {dateFr(m.fin)} ({m.duree} jours)</p>
            <div className="grid gap-5 2xl:grid-cols-[minmax(0,1fr)_360px]">
              <Card>
                <CardHeader><CardTitle>{m.objet}</CardTitle></CardHeader>
                <CardContent>
                  <dl className="grid grid-cols-[auto_minmax(0,1fr)] gap-x-4 gap-y-2 text-sm">
                    <dt className="text-muted-foreground">Projet</dt><dd>{m.projet_code} · ligne {m.ligne_code}</dd>
                    <dt className="text-muted-foreground">Avance demandée</dt><dd className="tabular-nums">{fcfa(m.avance)} FCFA</dd>
                    {m.approuve_par_nom && <><dt className="text-muted-foreground">Approuvée par</dt><dd>{m.approuve_par_nom}</dd></>}
                    {m.avance_le && <><dt className="text-muted-foreground">Avance versée</dt><dd>le {dateFr(m.avance_le)} depuis {m.compte_avance_libelle}</dd></>}
                    {m.depenses !== null && <><dt className="text-muted-foreground">Dépenses justifiées</dt><dd className="tabular-nums">{fcfa(m.depenses)} FCFA</dd></>}
                    {ecart !== null && <><dt className="text-muted-foreground">{ecart >= 0 ? "Reliquat à reverser" : "Complément dû au missionnaire"}</dt><dd className="font-semibold tabular-nums">{fcfa(Math.abs(ecart))} FCFA</dd></>}
                    {m.regularise_le && <><dt className="text-muted-foreground">Régularisée</dt><dd>le {dateFr(m.regularise_le)}</dd></>}
                    {m.motif_rejet && <><dt className="text-muted-foreground">Motif du rejet</dt><dd>{m.motif_rejet}</dd></>}
                  </dl>
                  {m.rapport && <><h2 className="mb-1 mt-5 text-sm font-semibold">Rapport de mission</h2><p className="whitespace-pre-line text-sm">{m.rapport}</p></>}
                </CardContent>
              </Card>

              <Card className="self-start">
                <CardHeader><CardTitle>À faire</CardTitle></CardHeader>
                <CardContent className="grid gap-3 text-sm">
                  {erreur && <p role="alert" className="rounded-md border border-destructive/30 bg-destructive-soft px-3 py-2 text-destructive">{erreur}</p>}
                  {m.actions.length === 0 && <p className="text-muted-foreground">Rien ne vous attend sur cette mission.</p>}
                  {m.actions.includes("approuver") && (
                    <>
                      <Button variant="success" onClick={() => agir("approuver")}>Approuver la mission</Button>
                      <Textarea aria-label="Motif du rejet" rows={2} placeholder="Motif du rejet" value={form.motif} onChange={(e) => setForm({ ...form, motif: e.target.value })} />
                      <Button variant="destructive-outline" disabled={!form.motif.trim()} onClick={() => agir("rejeter")}>Rejeter</Button>
                    </>
                  )}
                  {m.actions.includes("verser") && (
                    <>
                      {choixCompte}
                      <Input type="date" aria-label="Date du versement" value={form.date} onChange={(e) => setForm({ ...form, date: e.target.value })} />
                      <Button onClick={() => agir("verser")}><Plane aria-hidden="true" /> Verser l'avance de {fcfa(m.avance)} FCFA</Button>
                    </>
                  )}
                  {m.actions.includes("justifier") && (
                    <>
                      <Label htmlFor="j-depenses">Dépenses justifiées (FCFA)</Label>
                      <Input id="j-depenses" type="number" min="0" step="1" value={form.depenses} onChange={(e) => setForm({ ...form, depenses: e.target.value })} />
                      <Label htmlFor="j-rapport">Rapport de mission</Label>
                      <Textarea id="j-rapport" rows={4} value={form.rapport} onChange={(e) => setForm({ ...form, rapport: e.target.value })} placeholder="Activités menées, résultats, pièces remises aux Finances" />
                      <Button onClick={() => agir("justifier")}>Déposer le rapport et les dépenses</Button>
                      <p className="text-xs text-muted-foreground">Remettez les pièces justificatives originales aux Finances.</p>
                    </>
                  )}
                  {m.actions.includes("regulariser") && (
                    <>
                      <p>{ecart > 0 ? `Le missionnaire reverse ${fcfa(ecart)} FCFA.` : ecart < 0 ? `Impact'Lab rembourse ${fcfa(-ecart)} FCFA au missionnaire.` : "L'avance est exactement consommée."}</p>
                      {ecart !== 0 && choixCompte}
                      <Input type="date" aria-label="Date de la régularisation" value={form.date} onChange={(e) => setForm({ ...form, date: e.target.value })} />
                      <Button variant="success" onClick={() => agir("regulariser")}>Régulariser la mission</Button>
                    </>
                  )}
                </CardContent>
              </Card>
            </div>
          </div>
        );
      }}
    </Etat>
  );
}
