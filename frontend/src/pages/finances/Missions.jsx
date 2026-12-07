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
        <NouvelleMission onCree={() => missions.recharger()} />
      </div>
    </div>
  );
}

function NouvelleMission({ onCree }) {
  const projets = useDonnees("decaissements/projets/");
  const vide = { destination: "", objet: "", debut: aujourdhui(), fin: aujourdhui(), projet: "", ligne: "", avance: "0" };
  const [form, setForm] = useState(vide);
  const [message, setMessage] = useState({ texte: "", erreur: false });
  const changer = (cle, valeur) => setForm((f) => ({ ...f, [cle]: valeur }));

  const envoyer = (e) => {
    e.preventDefault();
    setMessage({ texte: "", erreur: false });
    api.post("comptabilite/missions/", form)
      .then((res) => { setForm(vide); setMessage({ texte: `Mission ${res.data.reference} soumise à la Direction.`, erreur: false }); onCree(); })
      .catch((err) => setMessage({ texte: messageErreur(err), erreur: true }));
  };

  return (
    <Card className="max-w-xl self-start 2xl:max-w-none">
      <CardHeader><CardTitle>Demander une mission</CardTitle><CardDescription>La Direction l'approuve, puis les Finances versent l'avance.</CardDescription></CardHeader>
      <CardContent>
        <form onSubmit={envoyer} className="grid gap-3">
          {message.texte && <p role={message.erreur ? "alert" : "status"} className={`rounded-md border px-3 py-2 text-sm ${message.erreur ? "border-destructive/30 bg-destructive-soft text-destructive" : "border-success/30 bg-success-soft text-success"}`}>{message.texte}</p>}
          <div><Label htmlFor="m-destination">Destination</Label><Input id="m-destination" required maxLength={200} value={form.destination} onChange={(e) => changer("destination", e.target.value)} placeholder="Bouaké" /></div>
          <div><Label htmlFor="m-objet">Objet</Label><Input id="m-objet" required maxLength={255} value={form.objet} onChange={(e) => changer("objet", e.target.value)} /></div>
          <div className="grid grid-cols-2 gap-3">
            <div><Label htmlFor="m-debut">Départ</Label><Input id="m-debut" type="date" required value={form.debut} onChange={(e) => changer("debut", e.target.value)} /></div>
            <div><Label htmlFor="m-fin">Retour</Label><Input id="m-fin" type="date" required value={form.fin} onChange={(e) => changer("fin", e.target.value)} /></div>
          </div>
          <div>
            <Label htmlFor="m-projet">Projet</Label>
            <Select id="m-projet" required value={form.projet} onChange={(e) => setForm({ ...form, projet: e.target.value, ligne: "" })}>
              <option value="">Choisir…</option>
              {(projets.data || []).map((p) => <option key={p.id} value={p.id}>{p.libelle}</option>)}
            </Select>
          </div>
          <div>
            <Label htmlFor="m-ligne">Ligne budgétaire</Label>
            <Select id="m-ligne" required disabled={!form.projet} value={form.ligne} onChange={(e) => changer("ligne", e.target.value)}>
              <option value="">Choisir…</option>
              {((projets.data || []).find((p) => String(p.id) === form.projet)?.lignes || []).map((l) => <option key={l.id} value={l.id}>{l.libelle}</option>)}
            </Select>
          </div>
          <div>
            <Label htmlFor="m-avance">Avance demandée (FCFA)</Label>
            <Input id="m-avance" type="number" min="0" step="1" required value={form.avance} onChange={(e) => changer("avance", e.target.value)} aria-describedby="m-aide" />
            <p id="m-aide" className="mt-1 text-xs text-muted-foreground">Transport, hébergement, perdiems. Aucun barème n'est appliqué tant que la politique de mission n'est pas paramétrée.</p>
          </div>
          <Button type="submit"><Plus aria-hidden="true" /> Soumettre la mission</Button>
        </form>
      </CardContent>
    </Card>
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
            <p className="text-sm text-muted-foreground"><Link to="/finances/missions" className="hover:underline">Missions</Link></p>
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
