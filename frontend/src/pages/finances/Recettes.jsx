import { useState } from "react";
import { HandCoins, Plus } from "lucide-react";
import api from "../../services/api";
import { useAuth } from "../../contexts/useAuth";
import { useProjetActif } from "../../components/layout/projet";
import { Badge } from "../../components/ui/Badge";
import { Button } from "../../components/ui/Button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "../../components/ui/Card";
import Fenetre from "../../components/ui/Fenetre";
import { Input, Label, Select } from "../../components/ui/Input";
import { Etat } from "../conductor/ui";
import { useDonnees } from "../conductor/outils";
import { fcfa } from "../planification/outils";
import { messageErreur } from "./outils";

const NATURES = {
  subvention: "Subvention ou financement de bailleur", cotisation: "Cotisation des membres", adhesion: "Frais d'adhésion",
  prestation: "Prestation ou vente de services", formation: "Formation ou atelier payant", autre: "Autre recette",
};
const ETATS = { attendue: ["Attendue", "default"], partielle: ["Partiellement encaissée", "warning"], encaissee: ["Encaissée", "success"], en_retard: ["En retard", "destructive"] };
const aujourdhui = () => new Date().toISOString().slice(0, 10);
const VIDE = { nature: "subvention", tiers: "", libelle: "", projet: "", tranche: "", montant: "", echeance: aujourdhui() };

// Recettes (CDC §6) : accordé ou facturé d'un côté, encaissé de l'autre ; le reste à recevoir n'est jamais une recette
export default function Recettes() {
  const { utilisateur } = useAuth();
  const finances = utilisateur?.role === "finances";
  const [projet] = useProjetActif();
  const recettes = useDonnees("comptabilite/recettes/", projet ? { projet } : undefined);
  const [encaisser, setEncaisser] = useState(null);
  const [succes, setSucces] = useState("");

  return (
    <div className="mx-auto max-w-6xl">
      <div className="mb-5">
        <h1 className="text-[24px] font-semibold leading-tight tracking-[-0.015em]">Recettes</h1>
        <p className="mt-1 text-sm text-muted-foreground">Subventions, cotisations et prestations : ce qui est accordé ou facturé, ce qui est réellement encaissé, et le reste à recevoir.</p>
      </div>
      {succes && <p role="status" className="mb-4 rounded-md border border-success/30 bg-success-soft px-4 py-3 text-sm text-success">{succes}</p>}

      <div className="grid gap-5 2xl:grid-cols-[minmax(0,1fr)_360px]">
        <Card>
          <CardContent className="p-0">
            <Etat ressource={recettes}>
              {(liste) => {
                const totaux = liste.reduce((t, r) => ({ attendu: t.attendu + r.montant, encaisse: t.encaisse + r.situation.encaisse, reste: t.reste + r.situation.reste }),
                  { attendu: 0, encaisse: 0, reste: 0 });
                return (
                  <>
                    <div className="grid grid-cols-3 gap-3 border-b border-border p-4">
                      {[["Accordé ou facturé", totaux.attendu], ["Encaissé", totaux.encaisse], ["Reste à recevoir", totaux.reste]].map(([libelle, montant]) => (
                        <div key={libelle}><p className="text-xs text-muted-foreground">{libelle}</p><p className="text-lg font-bold tabular-nums">{fcfa(montant)}</p></div>
                      ))}
                    </div>
                    {liste.length === 0 ? <p className="px-6 py-12 text-center text-sm text-muted-foreground">Aucune recette attendue pour l'instant.</p> : (
                      <div className="overflow-x-auto">
                        <table className="w-full text-sm">
                          <thead>
                            <tr className="border-b border-border text-left text-xs uppercase tracking-wide text-muted-foreground">
                              {["Recette", "Échéance", "Attendu", "Encaissé", "Reste", ""].map((c, i) => (
                                <th key={i} className={`whitespace-nowrap px-4 py-3 font-semibold ${i >= 2 && i <= 4 ? "text-right" : ""}`}>{c}</th>
                              ))}
                            </tr>
                          </thead>
                          <tbody>
                            {liste.map((r) => {
                              const [etat, variante] = ETATS[r.situation.etat];
                              return (
                                <tr key={r.id} className="border-b border-border/70 align-top last:border-0">
                                  <td className="px-4 py-3">
                                    <span className="font-semibold">{r.reference}</span> <Badge variant={variante}>{etat}</Badge>
                                    <span className="block">{r.tiers} · {r.libelle}</span>
                                    <span className="block text-xs text-muted-foreground">{NATURES[r.nature] || r.nature_libelle}{r.projet_code && ` · ${r.projet_code}`}{r.tranche_libelle && ` · ${r.tranche_libelle}`}</span>
                                    {r.encaissements.map((e) => (
                                      <span key={e.id} className="block text-xs text-muted-foreground">
                                        Encaissé le {new Date(e.date).toLocaleDateString("fr-FR")} : {fcfa(e.montant)} sur {e.compte} (réf. {e.reference})
                                      </span>
                                    ))}
                                  </td>
                                  <td className="whitespace-nowrap px-4 py-3">{new Date(r.echeance).toLocaleDateString("fr-FR")}</td>
                                  <td className="whitespace-nowrap px-4 py-3 text-right tabular-nums">{fcfa(r.montant)}</td>
                                  <td className="whitespace-nowrap px-4 py-3 text-right tabular-nums">{fcfa(r.situation.encaisse)}</td>
                                  <td className="whitespace-nowrap px-4 py-3 text-right font-semibold tabular-nums">{fcfa(r.situation.reste)}</td>
                                  <td className="whitespace-nowrap px-4 py-3 text-right">
                                    {finances && r.situation.reste > 0 && <Button size="sm" variant="outline" onClick={() => setEncaisser(r)}><HandCoins aria-hidden="true" /> Encaisser</Button>}
                                  </td>
                                </tr>
                              );
                            })}
                          </tbody>
                        </table>
                      </div>
                    )}
                  </>
                );
              }}
            </Etat>
          </CardContent>
        </Card>
        {finances && <NouvelleRecette onCree={(r) => { setSucces(`Recette ${r.reference} enregistrée.`); recettes.recharger(); }} />}
      </div>

      {encaisser && (
        <Encaisser recette={encaisser} onFermer={() => setEncaisser(null)}
          onFait={() => { setSucces(`Encaissement enregistré sur ${encaisser.reference}. Il apparaît dans Comptabilité, À comptabiliser.`); setEncaisser(null); recettes.recharger(); }} />
      )}
    </div>
  );
}

function NouvelleRecette({ onCree }) {
  const projets = useDonnees("decaissements/projets/");
  const tranches = useDonnees("comptabilite/tranches/");
  const [form, setForm] = useState(VIDE);
  const [erreur, setErreur] = useState("");
  const changer = (cle, valeur) => setForm((f) => ({ ...f, [cle]: valeur }));
  const tranchesDuProjet = (tranches.data || []).filter((t) => !form.projet || !t.projet || String(t.projet) === form.projet);

  const envoyer = (e) => {
    e.preventDefault();
    setErreur("");
    api.post("comptabilite/recettes/", { ...form, projet: form.projet || null, tranche: form.tranche || null })
      .then((res) => { setForm(VIDE); onCree(res.data); })
      .catch((err) => setErreur(messageErreur(err)));
  };

  return (
    <Card className="max-w-xl self-start 2xl:max-w-none">
      <CardHeader><CardTitle>Nouvelle recette attendue</CardTitle><CardDescription>Une subvention notifiée, un appel de cotisation, une facture émise.</CardDescription></CardHeader>
      <CardContent>
        <form onSubmit={envoyer} className="grid gap-3">
          {erreur && <p role="alert" className="rounded-md border border-destructive/30 bg-destructive-soft px-3 py-2 text-sm text-destructive">{erreur}</p>}
          <div>
            <Label htmlFor="r-nature">Nature</Label>
            <Select id="r-nature" value={form.nature} onChange={(e) => setForm({ ...form, nature: e.target.value, tranche: "" })}>
              {Object.entries(NATURES).map(([v, l]) => <option key={v} value={v}>{l}</option>)}
            </Select>
          </div>
          <div><Label htmlFor="r-tiers">Tiers (bailleur, membre, client)</Label><Input id="r-tiers" required maxLength={200} value={form.tiers} onChange={(e) => changer("tiers", e.target.value)} /></div>
          <div><Label htmlFor="r-libelle">Libellé</Label><Input id="r-libelle" required maxLength={255} value={form.libelle} onChange={(e) => changer("libelle", e.target.value)} placeholder="Tranche 2 de la convention" /></div>
          <div>
            <Label htmlFor="r-projet">Projet <span className="font-normal text-muted-foreground">(vide : fonctionnement général)</span></Label>
            <Select id="r-projet" value={form.projet} onChange={(e) => setForm({ ...form, projet: e.target.value, tranche: "" })}>
              <option value="">Hors projet</option>
              {(projets.data || []).map((p) => <option key={p.id} value={p.id}>{p.libelle}</option>)}
            </Select>
          </div>
          {form.nature === "subvention" && (
            <div>
              <Label htmlFor="r-tranche">Tranche de convention <span className="font-normal text-muted-foreground">(facultatif)</span></Label>
              <Select id="r-tranche" value={form.tranche} onChange={(e) => {
                const t = tranchesDuProjet.find((x) => String(x.id) === e.target.value);
                setForm({ ...form, tranche: e.target.value, ...(t && !form.montant ? { montant: String(Math.round(t.montant)), echeance: t.date } : {}) });
              }}>
                <option value="">Aucune</option>
                {tranchesDuProjet.map((t) => <option key={t.id} value={t.id}>{t.libelle}</option>)}
              </Select>
            </div>
          )}
          <div className="grid grid-cols-2 gap-3">
            <div><Label htmlFor="r-montant">Montant attendu</Label><Input id="r-montant" type="number" min="1" step="1" required value={form.montant} onChange={(e) => changer("montant", e.target.value)} /></div>
            <div><Label htmlFor="r-echeance">Échéance</Label><Input id="r-echeance" type="date" required value={form.echeance} onChange={(e) => changer("echeance", e.target.value)} /></div>
          </div>
          <Button type="submit"><Plus aria-hidden="true" /> Enregistrer la recette</Button>
        </form>
      </CardContent>
    </Card>
  );
}

function Encaisser({ recette, onFermer, onFait }) {
  const comptes = useDonnees("comptabilite/tresorerie/");
  const [form, setForm] = useState({ date: aujourdhui(), montant: String(recette.situation.reste), compte_tresorerie: "", reference: "" });
  const [erreur, setErreur] = useState("");
  const envoyer = (e) => {
    e.preventDefault();
    setErreur("");
    api.post(`comptabilite/recettes/${recette.id}/encaisser/`, form).then(onFait).catch((err) => setErreur(messageErreur(err)));
  };
  return (
    <Fenetre titre={`Encaisser ${recette.reference}`} onFermer={onFermer} largeur="460px">
      <form onSubmit={envoyer} className="grid gap-3">
        <p className="text-sm text-muted-foreground">{recette.tiers} · reste à recevoir {fcfa(recette.situation.reste)} FCFA.</p>
        {erreur && <p role="alert" className="rounded-md border border-destructive/30 bg-destructive-soft px-3 py-2 text-sm text-destructive">{erreur}</p>}
        <div className="grid grid-cols-2 gap-3">
          <div><Label htmlFor="e-date">Date</Label><Input id="e-date" data-autofocus type="date" required value={form.date} onChange={(e) => setForm({ ...form, date: e.target.value })} /></div>
          <div><Label htmlFor="e-montant">Montant reçu</Label><Input id="e-montant" type="number" min="1" step="1" required value={form.montant} onChange={(e) => setForm({ ...form, montant: e.target.value })} /></div>
        </div>
        <div>
          <Label htmlFor="e-compte">Compte de trésorerie</Label>
          <Select id="e-compte" required value={form.compte_tresorerie} onChange={(e) => setForm({ ...form, compte_tresorerie: e.target.value })}>
            <option value="">Choisir…</option>
            {(comptes.data || []).filter((c) => c.actif).map((c) => <option key={c.id} value={c.id}>{c.libelle} ({c.type_libelle})</option>)}
          </Select>
        </div>
        <div><Label htmlFor="e-ref">Preuve d'encaissement</Label><Input id="e-ref" required maxLength={100} placeholder="Avis de crédit, reçu, n° de transaction" value={form.reference} onChange={(e) => setForm({ ...form, reference: e.target.value })} /></div>
        <div className="flex justify-end gap-2">
          <Button variant="outline" onClick={onFermer}>Annuler</Button>
          <Button type="submit"><HandCoins aria-hidden="true" /> Enregistrer l'encaissement</Button>
        </div>
      </form>
    </Fenetre>
  );
}
