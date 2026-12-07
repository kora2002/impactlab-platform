import { useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { CheckCircle2, Plus, RotateCcw, Save, Trash2 } from "lucide-react";
import api from "../../services/api";
import { useAuth } from "../../contexts/useAuth";
import { Badge } from "../../components/ui/Badge";
import { Button } from "../../components/ui/Button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "../../components/ui/Card";
import { Input, Label, Select, Textarea } from "../../components/ui/Input";
import { Etat } from "../conductor/ui";
import { useDonnees } from "../conductor/outils";
import { fcfa } from "../planification/outils";
import { messageErreur } from "../finances/outils";
import { cn } from "../../lib/utils";

const LIGNE_VIDE = () => ({ compte: "", libelle: "", tiers: "", debit: "", credit: "" });
const aujourdhui = () => new Date().toISOString().slice(0, 10);
const entier = (v) => Math.max(0, Math.round(Number(v) || 0));

// Saisie d'une écriture (brouillard) ou consultation d'une écriture validée
export default function Ecriture() {
  const { id } = useParams();
  const { utilisateur } = useAuth();
  if (id) return <Chargee key={id} id={id} />;
  if (utilisateur?.role !== "finances") {
    return <p className="mx-auto max-w-6xl text-sm text-muted-foreground">La saisie des écritures est réservée à l'équipe Finances ; la Direction les valide.</p>;
  }
  return <Formulaire />;
}

function Chargee({ id }) {
  const ecriture = useDonnees(`comptabilite/ecritures/${id}/`);
  return <Etat ressource={ecriture}>{(e) => <Fiche ecriture={e} recharger={ecriture.recharger} />}</Etat>;
}

function Fiche({ ecriture: e, recharger }) {
  const { utilisateur } = useAuth();
  if (e.statut === "brouillard" && utilisateur?.role === "finances") {
    return <Formulaire key={e.id} initiale={e} onEnregistre={recharger} actions={<Actions ecriture={e} recharger={recharger} />} />;
  }
  return (
    <div className="mx-auto max-w-6xl">
      <Entete ecriture={e} />
      <div className="grid gap-5 2xl:grid-cols-[minmax(0,1fr)_340px]">
        <Card>
          <CardContent className="p-0">
            <TableLignes lignes={e.lignes} />
          </CardContent>
        </Card>
        <Actions ecriture={e} recharger={recharger} />
      </div>
    </div>
  );
}

function Entete({ ecriture: e }) {
  return (
    <div className="mb-5">
      <p className="text-sm text-muted-foreground"><Link to="/comptabilite/ecritures" className="hover:underline">Écritures</Link></p>
      <h1 className="flex flex-wrap items-center gap-2 text-[24px] font-semibold leading-tight tracking-[-0.015em]">
        {e ? e.numero || `Brouillard ${e.id}` : "Nouvelle écriture"}
        {e && <Badge variant={e.statut === "validee" ? "success" : "warning"}>{e.statut === "validee" ? "Validée" : "Brouillard"}</Badge>}
      </h1>
      {e && (
        <p className="mt-1 text-sm text-muted-foreground">
          {e.journal_code} · {new Date(e.date).toLocaleDateString("fr-FR")} · pièce {e.piece} · {e.libelle}
        </p>
      )}
    </div>
  );
}

function TableLignes({ lignes }) {
  const debit = lignes.reduce((s, l) => s + l.debit, 0);
  const credit = lignes.reduce((s, l) => s + l.credit, 0);
  return (
    <div className="overflow-x-auto">
      <table className="w-full text-sm">
        <thead>
          <tr className="border-b border-border text-left text-xs uppercase tracking-wide text-muted-foreground">
            <th className="px-4 py-3 font-semibold">Compte</th><th className="px-4 py-3 font-semibold">Libellé</th>
            <th className="px-4 py-3 text-right font-semibold">Débit</th><th className="px-4 py-3 text-right font-semibold">Crédit</th>
          </tr>
        </thead>
        <tbody>
          {lignes.map((l) => (
            <tr key={l.id} className="border-b border-border/70">
              <td className="px-4 py-3"><span className="font-semibold tabular-nums">{l.compte_numero}</span><span className="block text-xs text-muted-foreground">{l.compte_intitule}</span></td>
              <td className="px-4 py-3">
                {l.libelle}{l.tiers && <span className="block text-xs text-muted-foreground">Tiers : {l.tiers}</span>}
                {l.ventilations?.length > 0 && (
                  <span className="mt-1 flex flex-wrap gap-1">
                    {l.ventilations.map((v, i) => <Badge key={i} variant="primary">{v.projet}{v.ligne && ` · ${v.ligne}`} : {fcfa(v.montant)}</Badge>)}
                  </span>
                )}
              </td>
              <td className="px-4 py-3 text-right tabular-nums">{l.debit ? fcfa(l.debit) : ""}</td>
              <td className="px-4 py-3 text-right tabular-nums">{l.credit ? fcfa(l.credit) : ""}</td>
            </tr>
          ))}
          <tr className="font-semibold">
            <td className="px-4 py-3" colSpan={2}>Total</td>
            <td className="px-4 py-3 text-right tabular-nums">{fcfa(debit)}</td><td className="px-4 py-3 text-right tabular-nums">{fcfa(credit)}</td>
          </tr>
        </tbody>
      </table>
    </div>
  );
}

function Formulaire({ initiale, actions, onEnregistre }) {
  const navigate = useNavigate();
  const journaux = useDonnees("comptabilite/journaux/");
  const comptes = useDonnees("comptabilite/comptes/", { imputable: 1 });
  const parNumero = Object.fromEntries((comptes.data || []).map((c) => [c.numero, c]));
  const [form, setForm] = useState(() => initiale ? {
    journal: initiale.journal, date: initiale.date, piece: initiale.piece, libelle: initiale.libelle,
    lignes: initiale.lignes.map((l) => ({ compte: l.compte_numero, libelle: l.libelle, tiers: l.tiers, debit: l.debit || "", credit: l.credit || "" })),
  } : { journal: "", date: aujourdhui(), piece: "", libelle: "", lignes: [LIGNE_VIDE(), LIGNE_VIDE()] });
  const [erreur, setErreur] = useState("");
  const [envoi, setEnvoi] = useState(false);
  const [enregistre, setEnregistre] = useState(false);

  const changer = (cle, valeur) => setForm((f) => ({ ...f, [cle]: valeur }));
  const changerLigne = (i, cle, valeur) => setForm((f) => ({ ...f, lignes: f.lignes.map((l, j) => (j === i ? { ...l, [cle]: valeur } : l)) }));
  const debit = form.lignes.reduce((s, l) => s + entier(l.debit), 0);
  const credit = form.lignes.reduce((s, l) => s + entier(l.credit), 0);
  const numero = (texte) => texte.trim().split(/\s/)[0];

  const enregistrer = (e) => {
    e.preventDefault();
    const inconnus = form.lignes.filter((l) => !parNumero[numero(l.compte)]);
    if (inconnus.length) {
      setErreur(`Compte inconnu ou non imputable : ${inconnus.map((l) => l.compte || "(vide)").join(", ")}. Choisissez un compte dans la liste.`);
      return;
    }
    setErreur("");
    setEnregistre(false);
    setEnvoi(true);
    const corps = { ...form, lignes: form.lignes.map((l) => ({ compte: parNumero[numero(l.compte)].id, libelle: l.libelle, tiers: l.tiers, debit: entier(l.debit), credit: entier(l.credit) })) };
    (initiale ? api.put(`comptabilite/ecritures/${initiale.id}/`, corps) : api.post("comptabilite/ecritures/", corps))
      .then((res) => {
        if (initiale) { setEnregistre(true); onEnregistre(); } else navigate(`/comptabilite/ecritures/${res.data.id}`, { replace: true });
      })
      .catch((err) => setErreur(messageErreur(err)))
      .finally(() => setEnvoi(false));
  };

  return (
    <form onSubmit={enregistrer} className="mx-auto max-w-6xl">
      <Entete ecriture={initiale} />
      <datalist id="comptes-imputables">
        {(comptes.data || []).map((c) => <option key={c.id} value={`${c.numero} ${c.intitule}`} />)}
      </datalist>
      <div className="grid gap-5 2xl:grid-cols-[minmax(0,1fr)_340px]">
        <div className="flex min-w-0 flex-col gap-5">
          <Card>
            <CardContent className="grid gap-3 pt-5 sm:grid-cols-2 lg:grid-cols-4">
              <div>
                <Label htmlFor="journal">Journal</Label>
                <Select id="journal" required value={form.journal} onChange={(e) => changer("journal", e.target.value)}>
                  <option value="">Choisir…</option>
                  {(journaux.data || []).map((j) => <option key={j.id} value={j.id}>{j.code} · {j.libelle}</option>)}
                </Select>
              </div>
              <div><Label htmlFor="date">Date comptable</Label><Input id="date" type="date" required value={form.date} onChange={(e) => changer("date", e.target.value)} /></div>
              <div><Label htmlFor="piece">N° de pièce</Label><Input id="piece" required maxLength={50} value={form.piece} onChange={(e) => changer("piece", e.target.value)} placeholder="FAC-2026-014" /></div>
              <div className="sm:col-span-2 lg:col-span-1"><Label htmlFor="libelle">Libellé</Label><Input id="libelle" required maxLength={255} value={form.libelle} onChange={(e) => changer("libelle", e.target.value)} /></div>
            </CardContent>
          </Card>

          <Card>
            <CardHeader><CardTitle>Lignes</CardTitle><CardDescription>Une ligne par compte, montant au débit ou au crédit. Tapez un numéro ou un intitulé pour retrouver le compte.</CardDescription></CardHeader>
            <CardContent>
              <div className="overflow-x-auto">
                <table className="w-full min-w-[760px] text-sm">
                  <thead>
                    <tr className="text-left text-xs uppercase tracking-wide text-muted-foreground">
                      <th className="pb-2 pr-2 font-semibold">Compte</th><th className="pb-2 pr-2 font-semibold">Libellé</th>
                      <th className="pb-2 pr-2 font-semibold">Tiers</th><th className="w-32 pb-2 pr-2 font-semibold">Débit</th>
                      <th className="w-32 pb-2 pr-2 font-semibold">Crédit</th><th className="w-10 pb-2" aria-label="Retirer" />
                    </tr>
                  </thead>
                  <tbody>
                    {form.lignes.map((l, i) => {
                      const trouve = parNumero[numero(l.compte)];
                      return (
                        <tr key={i} className="align-top">
                          <td className="py-1 pr-2">
                            <Input list="comptes-imputables" required aria-label={`Compte de la ligne ${i + 1}`} value={l.compte}
                              onChange={(e) => changerLigne(i, "compte", e.target.value)} placeholder="6222"
                              onBlur={() => trouve && changerLigne(i, "compte", trouve.numero)} />
                            <span className={cn("mt-0.5 block truncate text-xs", trouve || !l.compte ? "text-muted-foreground" : "text-destructive")}>
                              {trouve ? trouve.intitule : l.compte ? "Compte inconnu ou non imputable" : ""}
                            </span>
                          </td>
                          <td className="py-1 pr-2"><Input aria-label={`Libellé de la ligne ${i + 1}`} value={l.libelle} onChange={(e) => changerLigne(i, "libelle", e.target.value)} /></td>
                          <td className="py-1 pr-2"><Input aria-label={`Tiers de la ligne ${i + 1}`} value={l.tiers} onChange={(e) => changerLigne(i, "tiers", e.target.value)} /></td>
                          <td className="py-1 pr-2"><Input type="number" min="0" step="1" aria-label={`Débit de la ligne ${i + 1}`} value={l.debit} onChange={(e) => changerLigne(i, "debit", e.target.value)} /></td>
                          <td className="py-1 pr-2"><Input type="number" min="0" step="1" aria-label={`Crédit de la ligne ${i + 1}`} value={l.credit} onChange={(e) => changerLigne(i, "credit", e.target.value)} /></td>
                          <td className="py-1">
                            <Button variant="ghost" size="icon" aria-label={`Retirer la ligne ${i + 1}`} disabled={form.lignes.length <= 2}
                              onClick={() => setForm((f) => ({ ...f, lignes: f.lignes.filter((_, j) => j !== i) }))}>
                              <Trash2 aria-hidden="true" />
                            </Button>
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
              <Button variant="outline" size="sm" className="mt-3" onClick={() => setForm((f) => ({ ...f, lignes: [...f.lignes, LIGNE_VIDE()] }))}>
                <Plus aria-hidden="true" /> Ajouter une ligne
              </Button>
            </CardContent>
          </Card>
        </div>

        <div className="flex flex-col gap-5 2xl:sticky 2xl:top-20 2xl:self-start">
          <Card>
            <CardHeader><CardTitle>Équilibre</CardTitle></CardHeader>
            <CardContent className="grid gap-2 text-sm">
              <p className="flex justify-between"><span>Total débit</span><span className="font-semibold tabular-nums">{fcfa(debit)}</span></p>
              <p className="flex justify-between"><span>Total crédit</span><span className="font-semibold tabular-nums">{fcfa(credit)}</span></p>
              <p className="flex items-center justify-between border-t border-border pt-2">
                <span>Écart</span>
                {debit === credit && debit > 0 ? <Badge variant="success">Équilibrée</Badge> : <Badge variant="destructive">{fcfa(Math.abs(debit - credit))} FCFA</Badge>}
              </p>
              {erreur && <p role="alert" className="rounded-md border border-destructive/30 bg-destructive-soft px-3 py-2 text-destructive">{erreur}</p>}
              {enregistre && <p role="status" className="rounded-md border border-success/30 bg-success-soft px-3 py-2 text-success">Brouillard enregistré.</p>}
              <Button type="submit" disabled={envoi}><Save aria-hidden="true" /> {envoi ? "Enregistrement…" : "Enregistrer le brouillard"}</Button>
              <p className="text-xs text-muted-foreground">Le brouillard reste modifiable. Il devient définitif quand une autre personne habilitée le valide.</p>
            </CardContent>
          </Card>
          {actions}
        </div>
      </div>
    </form>
  );
}

function Actions({ ecriture: e, recharger }) {
  const navigate = useNavigate();
  const { utilisateur } = useAuth();
  const [motif, setMotif] = useState("");
  const [erreur, setErreur] = useState("");
  const habilite = ["direction", "finances"].includes(utilisateur?.role);
  const auteur = e.auteur === utilisateur?.id;

  const agir = (requete, suite) => {
    setErreur("");
    requete.then(suite).catch((err) => setErreur(messageErreur(err)));
  };

  return (
    <Card>
      <CardHeader><CardTitle>Suivi</CardTitle></CardHeader>
      <CardContent className="grid gap-3 text-sm">
        <dl className="grid grid-cols-[auto_minmax(0,1fr)] gap-x-3 gap-y-1">
          <dt className="text-muted-foreground">Saisie par</dt><dd>{e.auteur_nom}</dd>
          {e.valideur_nom && <><dt className="text-muted-foreground">Validée par</dt><dd>{e.valideur_nom}, le {new Date(e.valide_le).toLocaleDateString("fr-FR")}</dd></>}
          {e.source && <><dt className="text-muted-foreground">Origine</dt><dd>{e.source.requisition
            ? <Link className="text-primary hover:underline" to={`/finances/requisitions/${e.source.requisition}`}>{e.source.reference}</Link>
            : e.source.reference}</dd></>}
          {e.origine && <><dt className="text-muted-foreground">Contrepasse</dt><dd><Link className="text-primary hover:underline" to={`/comptabilite/ecritures/${e.origine}`}>{e.origine_numero}</Link></dd></>}
          {e.contrepassee_par && <><dt className="text-muted-foreground">Contrepassée par</dt><dd><Link className="text-primary hover:underline" to={`/comptabilite/ecritures/${e.contrepassee_par.id}`}>{e.contrepassee_par.numero || `Brouillard ${e.contrepassee_par.id}`}</Link></dd></>}
        </dl>
        {erreur && <p role="alert" className="rounded-md border border-destructive/30 bg-destructive-soft px-3 py-2 text-destructive">{erreur}</p>}

        {e.statut === "brouillard" && habilite && (auteur
          ? <p className="rounded-md bg-muted px-3 py-2 text-muted-foreground">Vous avez saisi cette écriture : une autre personne habilitée doit la valider.</p>
          : <Button variant="success" onClick={() => agir(api.post(`comptabilite/ecritures/${e.id}/valider/`), recharger)}><CheckCircle2 aria-hidden="true" /> Valider l'écriture</Button>)}
        {e.statut === "brouillard" && utilisateur?.role === "finances" && (
          <Button variant="destructive-outline" onClick={() => window.confirm("Supprimer ce brouillard ?") && agir(api.delete(`comptabilite/ecritures/${e.id}/`), () => navigate("/comptabilite/ecritures"))}>
            <Trash2 aria-hidden="true" /> Supprimer le brouillard
          </Button>
        )}

        {e.statut === "validee" && !e.contrepassee_par && habilite && (
          <div className="grid gap-2 border-t border-border pt-3">
            <Label htmlFor="motif">Motif de la contrepassation</Label>
            <Textarea id="motif" rows={2} value={motif} onChange={(ev) => setMotif(ev.target.value)} placeholder="Erreur de compte, montant erroné…" />
            <Button variant="outline" disabled={!motif.trim()}
              onClick={() => agir(api.post(`comptabilite/ecritures/${e.id}/contrepasser/`, { motif }), (res) => navigate(`/comptabilite/ecritures/${res.data.id}`))}>
              <RotateCcw aria-hidden="true" /> Contrepasser
            </Button>
            <p className="text-xs text-muted-foreground">Crée l'écriture inverse en brouillard, liée à celle-ci. L'écriture d'origine n'est jamais modifiée.</p>
          </div>
        )}
      </CardContent>
    </Card>
  );
}
