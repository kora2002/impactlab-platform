import { useState } from "react";
import { Link } from "react-router-dom";
import { ArrowLeftRight, Link2, Plus, Upload } from "lucide-react";
import api from "../../services/api";
import { useAuth } from "../../contexts/useAuth";
import { Badge } from "../../components/ui/Badge";
import { Button } from "../../components/ui/Button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "../../components/ui/Card";
import { Input, Label, Select } from "../../components/ui/Input";
import { Etat } from "../conductor/ui";
import { useDonnees } from "../conductor/outils";
import { fcfa } from "../planification/outils";
import { messageErreur } from "./outils";

const aujourdhui = () => new Date().toISOString().slice(0, 10);
const dateFr = (iso) => new Date(iso).toLocaleDateString("fr-FR");

// Trésorerie (CDC §9) : banques, caisses et mobile money, soldes comptables, transferts internes et rapprochement bancaire
export default function Tresorerie() {
  const { utilisateur } = useAuth();
  const finances = utilisateur?.role === "finances";
  const comptes = useDonnees("comptabilite/tresorerie/");
  const [choisi, setChoisi] = useState(null);
  const [message, setMessage] = useState({ texte: "", erreur: false });
  const informer = (texte, erreur = false) => setMessage({ texte, erreur });

  return (
    <div className="mx-auto max-w-6xl">
      <div className="mb-5">
        <h1 className="text-[24px] font-semibold leading-tight tracking-[-0.015em]">Trésorerie</h1>
        <p className="mt-1 text-sm text-muted-foreground">Soldes issus des écritures validées de l'exercice en cours. Un transfert entre comptes n'est ni une recette ni une dépense.</p>
      </div>
      {message.texte && (
        <p role={message.erreur ? "alert" : "status"} className={`mb-4 rounded-md border px-4 py-3 text-sm ${message.erreur ? "border-destructive/30 bg-destructive-soft text-destructive" : "border-success/30 bg-success-soft text-success"}`}>
          {message.texte}
        </p>
      )}

      <Etat ressource={comptes}>
        {(liste) => (
          <>
            <div className="mb-5 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
              {liste.map((c) => (
                <button key={c.id} type="button" onClick={() => setChoisi(c.id)} aria-pressed={choisi === c.id}
                  className={`rounded-lg border bg-card p-4 text-left shadow-sm transition-colors hover:border-primary ${choisi === c.id ? "border-primary ring-2 ring-primary/20" : "border-border"}`}>
                  <span className="flex items-center justify-between gap-2">
                    <span className="font-semibold text-foreground">{c.libelle}</span>
                    <Badge variant={c.actif ? "primary" : "default"}>{c.actif ? c.type_libelle : "Désactivé"}</Badge>
                  </span>
                  <span className="block text-xs text-muted-foreground">Compte {c.compte_numero}</span>
                  <span className="mt-2 block text-2xl font-bold tabular-nums text-foreground">{fcfa(c.solde.valide)}</span>
                  <span className="block text-xs text-muted-foreground">
                    FCFA validés{c.solde.brouillard ? ` · ${fcfa(c.solde.brouillard)} en brouillard` : ""}{c.type === "banque" ? ` · relevé ${fcfa(c.solde.releve)}` : ""}
                  </span>
                </button>
              ))}
              {liste.length === 0 && <p className="text-sm text-muted-foreground">Aucun compte de trésorerie : créez la banque, la caisse ou le portefeuille mobile money.</p>}
            </div>

            {choisi && <Rapprochement compte={liste.find((c) => c.id === choisi)} finances={finances} informer={informer} onChange={comptes.recharger} />}

            {finances && (
              <div className="grid gap-5 lg:grid-cols-2">
                <Transfert comptes={liste.filter((c) => c.actif)} informer={informer} onFait={comptes.recharger} />
                <NouveauCompte informer={informer} onCree={comptes.recharger} />
              </div>
            )}
          </>
        )}
      </Etat>
    </div>
  );
}

function Rapprochement({ compte, finances, informer, onChange }) {
  const etat = useDonnees(`comptabilite/tresorerie/${compte.id}/releve/`);
  const [associer, setAssocier] = useState(null);

  const importer = (fichier) => {
    const corps = new FormData();
    corps.append("fichier", fichier);
    api.post(`comptabilite/tresorerie/${compte.id}/releve/`, corps)
      .then((res) => { informer(`${res.data.importees} ligne(s) importée(s), ${res.data.ignorees} déjà connue(s), ${res.data.rapprochees} rapprochée(s) automatiquement.`); etat.recharger(); onChange(); })
      .catch((err) => informer(messageErreur(err), true));
  };
  const rapprocher = (releve, ligne) => {
    api.post(`comptabilite/tresorerie/${compte.id}/rapprocher/`, { releve, ligne })
      .then(() => { setAssocier(null); etat.recharger(); })
      .catch((err) => informer(messageErreur(err), true));
  };

  return (
    <Card className="mb-5">
      <CardHeader className="flex flex-row flex-wrap items-start justify-between gap-3">
        <div>
          <CardTitle>Rapprochement · {compte.libelle}</CardTitle>
          <CardDescription>Relevé CSV : date ; libellé ; montant (négatif pour une sortie). Les opérations de même montant à 10 jours près sont rapprochées automatiquement.</CardDescription>
        </div>
        {finances && (
          <label className="inline-flex h-9 cursor-pointer items-center gap-2 rounded-md border border-input bg-card px-3 text-sm font-semibold hover:bg-accent">
            <Upload className="size-4" aria-hidden="true" /> Importer un relevé
            <input type="file" accept=".csv,text/csv" className="sr-only" onChange={(e) => { if (e.target.files[0]) importer(e.target.files[0]); e.target.value = ""; }} />
          </label>
        )}
      </CardHeader>
      <CardContent>
        <Etat ressource={etat}>
          {(d) => (
            <div className="grid gap-5 lg:grid-cols-2">
              <section>
                <h3 className="mb-2 text-sm font-semibold">Au relevé, pas en comptabilité ({d.releve_non_rapproche.length})</h3>
                <ul className="grid list-none gap-2 p-0">
                  {d.releve_non_rapproche.map((r) => (
                    <li key={r.id} className={`rounded-md border px-3 py-2 text-sm ${associer === r.id ? "border-primary" : "border-border"}`}>
                      <span className="flex justify-between gap-2"><span>{dateFr(r.date)} · {r.libelle}</span><span className="font-semibold tabular-nums">{fcfa(r.montant)}</span></span>
                      {finances && (
                        <Button size="sm" variant="ghost" className="mt-1 h-7 px-2" onClick={() => setAssocier(associer === r.id ? null : r.id)}>
                          <Link2 aria-hidden="true" /> {associer === r.id ? "Choisissez l'opération à droite" : "Associer"}
                        </Button>
                      )}
                    </li>
                  ))}
                  {d.releve_non_rapproche.length === 0 && <li className="text-sm text-muted-foreground">Tout le relevé est rapproché.</li>}
                </ul>
              </section>
              <section>
                <h3 className="mb-2 text-sm font-semibold">En comptabilité, pas au relevé ({d.comptable_non_rapproche.length})</h3>
                <ul className="grid list-none gap-2 p-0">
                  {d.comptable_non_rapproche.map((l) => (
                    <li key={l.id} className="rounded-md border border-border px-3 py-2 text-sm">
                      <span className="flex justify-between gap-2">
                        <span>{dateFr(l.date)} · <Link to={`/comptabilite/ecritures/${l.ecriture}`} className="hover:underline">{l.libelle}</Link></span>
                        <span className="font-semibold tabular-nums">{fcfa(l.montant)}</span>
                      </span>
                      <span className="text-xs text-muted-foreground">{l.numero} · pièce {l.piece}</span>
                      {associer && <Button size="sm" variant="outline" className="ml-2 h-7 px-2" onClick={() => rapprocher(associer, l.id)}><Link2 aria-hidden="true" /> Rapprocher</Button>}
                    </li>
                  ))}
                  {d.comptable_non_rapproche.length === 0 && <li className="text-sm text-muted-foreground">Aucune opération en attente.</li>}
                </ul>
              </section>
              <p className="text-xs text-muted-foreground lg:col-span-2">
                {d.rapproches} ligne(s) rapprochée(s). Écart relevé moins comptabilité : {fcfa(compte.solde.releve - compte.solde.valide)} FCFA
                (à-nouveaux et opérations antérieures au relevé compris).
              </p>
            </div>
          )}
        </Etat>
      </CardContent>
    </Card>
  );
}

function Transfert({ comptes, informer, onFait }) {
  const journaux = useDonnees("comptabilite/journaux/");
  const [form, setForm] = useState({ source: "", destination: "", montant: "", date: aujourdhui(), piece: "", journal: "" });
  const changer = (cle, valeur) => setForm((f) => ({ ...f, [cle]: valeur }));
  const envoyer = (e) => {
    e.preventDefault();
    api.post("comptabilite/tresorerie/transfert/", form)
      .then((res) => { informer(`Transfert enregistré en brouillard (écriture ${res.data.id}) : une autre personne habilitée doit le valider.`); onFait(); })
      .catch((err) => informer(messageErreur(err), true));
  };
  const choix = (cle, libelle) => (
    <div>
      <Label htmlFor={`t-${cle}`}>{libelle}</Label>
      <Select id={`t-${cle}`} required value={form[cle]} onChange={(e) => changer(cle, e.target.value)}>
        <option value="">Choisir…</option>
        {comptes.map((c) => <option key={c.id} value={c.id}>{c.libelle}</option>)}
      </Select>
    </div>
  );
  return (
    <Card>
      <CardHeader><CardTitle>Transfert entre comptes</CardTitle><CardDescription>Approvisionnement de caisse, virement interne, retrait.</CardDescription></CardHeader>
      <CardContent>
        <form onSubmit={envoyer} className="grid gap-3 sm:grid-cols-2">
          {choix("source", "Depuis")}{choix("destination", "Vers")}
          <div><Label htmlFor="t-montant">Montant</Label><Input id="t-montant" type="number" min="1" step="1" required value={form.montant} onChange={(e) => changer("montant", e.target.value)} /></div>
          <div><Label htmlFor="t-date">Date</Label><Input id="t-date" type="date" required value={form.date} onChange={(e) => changer("date", e.target.value)} /></div>
          <div><Label htmlFor="t-piece">Pièce</Label><Input id="t-piece" required maxLength={50} placeholder="N° de chèque, bordereau" value={form.piece} onChange={(e) => changer("piece", e.target.value)} /></div>
          <div>
            <Label htmlFor="t-journal">Journal</Label>
            <Select id="t-journal" required value={form.journal} onChange={(e) => changer("journal", e.target.value)}>
              <option value="">Choisir…</option>
              {(journaux.data || []).map((j) => <option key={j.id} value={j.id}>{j.code} · {j.libelle}</option>)}
            </Select>
          </div>
          <Button type="submit" className="sm:col-span-2"><ArrowLeftRight aria-hidden="true" /> Enregistrer le transfert</Button>
        </form>
      </CardContent>
    </Card>
  );
}

function NouveauCompte({ informer, onCree }) {
  const comptes = useDonnees("comptabilite/comptes/", { classe: 5, imputable: 1 });
  const [form, setForm] = useState({ libelle: "", type: "banque", compte: "" });
  const envoyer = (e) => {
    e.preventDefault();
    api.post("comptabilite/tresorerie/", form)
      .then(() => { informer(`Compte « ${form.libelle} » créé.`); setForm({ libelle: "", type: "banque", compte: "" }); onCree(); })
      .catch((err) => informer(messageErreur(err), true));
  };
  return (
    <Card>
      <CardHeader><CardTitle>Nouveau compte de trésorerie</CardTitle><CardDescription>Chaque compte est adossé à un compte imputable de la classe 5 du plan SYCEBNL.</CardDescription></CardHeader>
      <CardContent>
        <form onSubmit={envoyer} className="grid gap-3">
          <div><Label htmlFor="c-libelle">Nom</Label><Input id="c-libelle" required maxLength={100} placeholder="Banque Going Beyond, Wave, Caisse principale" value={form.libelle} onChange={(e) => setForm({ ...form, libelle: e.target.value })} /></div>
          <div>
            <Label htmlFor="c-type">Type</Label>
            <Select id="c-type" value={form.type} onChange={(e) => setForm({ ...form, type: e.target.value })}>
              <option value="banque">Banque</option><option value="caisse">Caisse</option><option value="mobile">Mobile money</option>
            </Select>
          </div>
          <div>
            <Label htmlFor="c-compte">Compte comptable</Label>
            <Select id="c-compte" required value={form.compte} onChange={(e) => setForm({ ...form, compte: e.target.value })}>
              <option value="">Choisir…</option>
              {(comptes.data || []).map((c) => <option key={c.id} value={c.id}>{c.numero} {c.intitule}</option>)}
            </Select>
          </div>
          <Button type="submit" variant="outline"><Plus aria-hidden="true" /> Créer le compte</Button>
        </form>
      </CardContent>
    </Card>
  );
}
