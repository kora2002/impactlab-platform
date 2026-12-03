import { useState } from "react";
import { Link } from "react-router-dom";
import { Banknote, Check, PackageCheck, PenLine, Plus, ReceiptText, Signature, Trash2, TriangleAlert } from "lucide-react";
import api from "../../services/api";
import { Badge } from "../../components/ui/Badge";
import { Button } from "../../components/ui/Button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "../../components/ui/Card";
import { Input, Label, Select, Textarea } from "../../components/ui/Input";
import { dateFr, useDonnees } from "../conductor/outils";
import { fcfa } from "../planification/outils";
import { messageErreur } from "./outils";
import { cn } from "../../lib/utils";

const aujourdHui = () => new Date().toISOString().slice(0, 10);

/** Panneau d'action des étapes 5 à 8, pour la personne qui peut agir (lot D2). */
export function PanneauAchat({ req, recharger }) {
  const [erreur, setErreur] = useState("");
  const [envoi, setEnvoi] = useState(false);

  const appeler = (requete) => {
    setErreur("");
    setEnvoi(true);
    return requete
      .then(() => recharger())
      .catch((err) => setErreur(messageErreur(err)))
      .finally(() => setEnvoi(false));
  };
  const agir = (action, donnees = {}) => appeler(api.post(`decaissements/requisitions/${req.id}/${action}/`, donnees));
  const props = { req, envoi, agir, appeler };

  return (
    <Card className="border-primary/40">
      {req.actions.includes("retenir") && <Consultation {...props} />}
      {req.actions.includes("commander") && <Commande {...props} />}
      {req.actions.includes("receptionner") && <ReceptionForm {...props} />}
      {req.actions.includes("facturer") && <FactureForm {...props} />}
      {req.actions.includes("preparer_paiement") && <PaiementForm {...props} />}
      {req.actions.includes("signer") && <SignatureForm {...props} />}
      {erreur && <p role="alert" className="mx-5 mb-5 rounded-md border border-destructive/30 bg-destructive-soft px-4 py-3 text-sm text-destructive">{erreur}</p>}
    </Card>
  );
}

/** Étape dont l'objet préalable manque encore : on annonce ce qui est attendu plutôt que de casser la fiche. */
function EtapeEnAttente({ titre, children }) {
  return (
    <>
      <CardHeader>
        <CardTitle>{titre}</CardTitle>
      </CardHeader>
      <CardContent>
        <p className="rounded-md border border-dashed border-border px-4 py-3 text-sm text-muted-foreground">{children}</p>
      </CardContent>
    </>
  );
}

// ─── Étape 5 : mise en concurrence (équipe finance) ───────────────────────────

function Consultation({ req, envoi, agir, appeler }) {
  const fournisseurs = useDonnees("decaissements/fournisseurs/");
  const [nouvelle, setNouvelle] = useState({ fournisseur: "", montant: "", delai: "" });
  const [choix, setChoix] = useState(req.offres.find((o) => o.retenue)?.id ?? "");
  const [commentaire, setCommentaire] = useState("");
  const moinsChere = Math.min(...req.offres.map((o) => o.montant));
  const choisie = req.offres.find((o) => String(o.id) === String(choix));
  const dejaProposes = new Set(req.offres.map((o) => o.fournisseur));

  const ajouter = (e) => {
    e.preventDefault();
    appeler(api.post(`decaissements/requisitions/${req.id}/offres/`, nouvelle)).then(() => setNouvelle({ fournisseur: "", montant: "", delai: "" }));
  };

  return (
    <>
      <CardHeader>
        <CardTitle>4. Mise en concurrence</CardTitle>
        <CardDescription>
          {req.offres_requises === 1 ? "Jusqu'à 250 000 FCFA, une offre suffit (gré à gré)." : "Au-delà de 250 000 FCFA, au moins trois offres."}
          {" "}{req.offres.length >= req.offres_requises
            ? `${req.offres.length} offre${req.offres.length > 1 ? "s" : ""} enregistrée${req.offres.length > 1 ? "s" : ""} : vous pouvez choisir.`
            : `Encore ${req.offres_requises - req.offres.length} offre${req.offres_requises - req.offres.length > 1 ? "s" : ""} à enregistrer.`}
        </CardDescription>
      </CardHeader>
      <CardContent className="grid gap-3">
        {req.appel_offres && (
          <p className="flex gap-2 rounded-md border border-warning/30 bg-warning-soft px-3 py-2 text-sm text-warning">
            <TriangleAlert className="mt-0.5 size-4 shrink-0" aria-hidden="true" /> Au-delà de 5 000 000 FCFA, le manuel impose une consultation restreinte ou un appel d'offres.
          </p>
        )}

        {req.offres.length > 0 && (
          <fieldset className="grid gap-2">
            <legend className="mb-1.5 text-[13.5px] font-semibold">Offre retenue</legend>
            {req.offres.map((o) => (
              <label key={o.id} className={cn("flex cursor-pointer items-center gap-3 rounded-md border px-3 py-2 text-sm",
                String(choix) === String(o.id) ? "border-primary bg-secondary" : "border-border")}>
                <input type="radio" name="offre" value={o.id} aria-label={`${o.fournisseur_nom}, ${fcfa(o.montant)} FCFA`} checked={String(choix) === String(o.id)} onChange={() => setChoix(o.id)} />
                <span className="flex-1">
                  <span className="font-semibold">{o.fournisseur_nom}</span>
                  {o.montant === moinsChere && <Badge variant="success" className="ml-2">La moins chère</Badge>}
                  {o.delai && <span className="block text-xs text-muted-foreground">Délai : {o.delai}</span>}
                </span>
                <span className="font-semibold tabular-nums">{fcfa(o.montant)}</span>
                <Button variant="ghost" size="icon" aria-label={`Retirer l'offre de ${o.fournisseur_nom}`} disabled={envoi}
                  onClick={(e) => { e.preventDefault(); appeler(api.delete(`decaissements/offres/${o.id}/`)); }}>
                  <Trash2 aria-hidden="true" />
                </Button>
              </label>
            ))}
          </fieldset>
        )}

        <form onSubmit={ajouter} className="grid gap-2 rounded-md border border-dashed border-border p-3">
          <p className="text-[13.5px] font-semibold">Ajouter une offre</p>
          <Select aria-label="Fournisseur" required value={nouvelle.fournisseur} onChange={(e) => setNouvelle({ ...nouvelle, fournisseur: e.target.value })}>
            <option value="">Choisir un fournisseur</option>
            {(fournisseurs.data || []).filter((f) => !dejaProposes.has(f.id)).map((f) => (
              <option key={f.id} value={f.id} disabled={f.liste_noire}>{f.nom}{f.liste_noire ? " (liste noire)" : ""}</option>
            ))}
          </Select>
          <div className="grid grid-cols-2 gap-2">
            <Input aria-label="Montant de l'offre en FCFA" required type="number" min="1" placeholder="Montant FCFA" value={nouvelle.montant} onChange={(e) => setNouvelle({ ...nouvelle, montant: e.target.value })} />
            <Input aria-label="Délai de livraison" placeholder="Délai (facultatif)" value={nouvelle.delai} onChange={(e) => setNouvelle({ ...nouvelle, delai: e.target.value })} />
          </div>
          <div className="flex flex-wrap items-center justify-between gap-2">
            <Link to="/finances/fournisseurs" className="text-xs font-semibold text-primary hover:underline">Gérer les fournisseurs</Link>
            <Button type="submit" variant="outline" size="sm" disabled={envoi}><Plus aria-hidden="true" /> Ajouter</Button>
          </div>
        </form>

        {choisie && choisie.montant > moinsChere && (
          <div>
            <Label htmlFor="justification">Justification du choix</Label>
            <Textarea id="justification" value={commentaire} onChange={(e) => setCommentaire(e.target.value)} placeholder="Ce n'est pas l'offre la moins chère : expliquez pourquoi (qualité, délai…)" />
          </div>
        )}
        <Button disabled={envoi || !choix || req.offres.length < req.offres_requises} onClick={() => agir("retenir", { offre: choix, commentaire })}>
          <Check aria-hidden="true" /> Retenir cette offre
        </Button>
      </CardContent>
    </>
  );
}

// ─── Étape 6 : bon de commande (Direction) ────────────────────────────────────

function Commande({ req, envoi, agir }) {
  const retenue = req.offres.find((o) => o.retenue);
  if (!retenue) {
    return <EtapeEnAttente titre="6. Bon de commande">Le bon de commande attend qu'une offre soit retenue à la mise en concurrence.</EtapeEnAttente>;
  }
  return (
    <>
      <CardHeader>
        <CardTitle>6. Bon de commande</CardTitle>
        <CardDescription>Votre signature engage la dépense auprès du fournisseur.</CardDescription>
      </CardHeader>
      <CardContent className="grid gap-3">
        <div className="rounded-md border border-border p-3 text-sm">
          <p className="font-semibold">{retenue.fournisseur_nom}</p>
          <p className="text-2xl font-bold tabular-nums">{fcfa(retenue.montant)} <span className="text-sm font-semibold text-muted-foreground">FCFA</span></p>
          {retenue.montant < req.total && <p className="text-xs text-muted-foreground">{fcfa(req.total - retenue.montant)} FCFA de moins que l'estimation : la différence est rendue au budget.</p>}
        </div>
        <Button disabled={envoi} onClick={() => agir("commander")}><Signature aria-hidden="true" /> Signer le bon de commande</Button>
      </CardContent>
    </>
  );
}

// ─── Étape 7 : réception, service fait ────────────────────────────────────────

function ReceptionForm({ req, envoi, agir }) {
  const [form, setForm] = useState({ date: aujourdHui(), observations: "", commission: "" });
  if (!req.bon_commande) {
    return <EtapeEnAttente titre="7. Réception">La réception attend le bon de commande signé par la Direction.</EtapeEnAttente>;
  }
  return (
    <>
      <CardHeader>
        <CardTitle>7. Réception</CardTitle>
        <CardDescription>Confirmez que le service est fait ou la livraison conforme au bon {req.bon_commande.numero}.</CardDescription>
      </CardHeader>
      <CardContent className="grid gap-3">
        <div><Label htmlFor="date-reception">Date de réception</Label><Input id="date-reception" type="date" value={form.date} onChange={(e) => setForm({ ...form, date: e.target.value })} /></div>
        {req.commission_requise && (
          <div>
            <Label htmlFor="commission">Membres de la commission de réception</Label>
            <Input id="commission" required value={form.commission} onChange={(e) => setForm({ ...form, commission: e.target.value })} placeholder="Au-delà de 250 000 FCFA : noms des membres" />
          </div>
        )}
        <div><Label htmlFor="observations">Observations</Label><Textarea id="observations" value={form.observations} onChange={(e) => setForm({ ...form, observations: e.target.value })} placeholder="Bordereau de livraison, réserves éventuelles…" /></div>
        <Button disabled={envoi} onClick={() => agir("receptionner", form)}><PackageCheck aria-hidden="true" /> Confirmer la réception</Button>
      </CardContent>
    </>
  );
}

// ─── Étape 8 : facture (équipe finance) ───────────────────────────────────────

function FactureForm({ req, envoi, agir }) {
  const [form, setForm] = useState({ numero: "", date: aujourdHui(), montant: req.bon_commande?.montant ?? "" });
  if (!req.bon_commande) {
    return <EtapeEnAttente titre="8. Facture">La facture attend le bon de commande signé et la réception du fournisseur.</EtapeEnAttente>;
  }
  return (
    <>
      <CardHeader>
        <CardTitle>8. Facture</CardTitle>
        <CardDescription>Le montant ne peut pas dépasser le bon de commande ({fcfa(req.bon_commande.montant)} FCFA).</CardDescription>
      </CardHeader>
      <CardContent className="grid gap-3">
        <div><Label htmlFor="numero-facture">Numéro de la facture du fournisseur</Label><Input id="numero-facture" required value={form.numero} onChange={(e) => setForm({ ...form, numero: e.target.value })} /></div>
        <div className="grid grid-cols-2 gap-2">
          <div><Label htmlFor="date-facture">Date</Label><Input id="date-facture" type="date" value={form.date} onChange={(e) => setForm({ ...form, date: e.target.value })} /></div>
          <div><Label htmlFor="montant-facture">Montant (FCFA)</Label><Input id="montant-facture" type="number" min="1" value={form.montant} onChange={(e) => setForm({ ...form, montant: e.target.value })} /></div>
        </div>
        <Button disabled={envoi || !form.numero.trim()} onClick={() => agir("facturer", form)}><ReceiptText aria-hidden="true" /> Enregistrer la facture</Button>
      </CardContent>
    </>
  );
}

// ─── Ce qui a été fait, lisible par tous ──────────────────────────────────────

export function SuiviAchat({ req }) {
  const retenue = req.offres.find((o) => o.retenue);
  const { bon_commande: bon, reception, facture } = req;
  if (!retenue && !bon) return null;
  const lignes = [
    retenue && ["Offre retenue", `${retenue.fournisseur_nom} · ${fcfa(retenue.montant)} FCFA (${req.offres.length} offre${req.offres.length > 1 ? "s" : ""} comparée${req.offres.length > 1 ? "s" : ""})`],
    bon && ["Bon de commande", `${bon.numero} · ${fcfa(bon.montant)} FCFA · signé par ${bon.signataire} le ${dateFr(bon.date)}`],
    reception && ["Réception", `le ${dateFr(reception.date)} par ${reception.auteur}${reception.commission ? ` · commission : ${reception.commission}` : ""}${reception.observations ? ` · ${reception.observations}` : ""}`],
    facture && ["Facture", `n° ${facture.numero} du ${dateFr(facture.date)} · ${fcfa(facture.montant)} FCFA`],
    req.paiement && ["Paiement", `${req.paiement.mode_libelle}${req.paiement.reference ? ` n° ${req.paiement.reference}` : ""} · ${req.paiement.date_execution ? `payé le ${dateFr(req.paiement.date_execution)}` : `${req.paiement.signatures.length} signature(s) sur ${req.paiement.requises.length}`}${req.paiement.signatures.length ? ` · ${req.paiement.signatures.map((s) => s.nom).join(", ")}` : ""}`],
  ].filter(Boolean);
  return (
    <Card>
      <CardHeader><CardTitle>Achat</CardTitle><CardDescription>Mise en concurrence, commande, réception et facture.</CardDescription></CardHeader>
      <CardContent>
        <dl className="grid gap-2.5 text-sm">
          {lignes.map(([terme, valeur]) => (
            <div key={terme} className="grid gap-0.5 sm:grid-cols-[150px_minmax(0,1fr)]">
              <dt className="font-semibold">{terme}</dt>
              <dd className="text-muted-foreground">{valeur}</dd>
            </div>
          ))}
        </dl>
      </CardContent>
    </Card>
  );
}

// ─── Étape 9 : paiement (préparation par les Finances, visa ou double signature) ─

const QUALITES = { direction: "Direction", finances: "Finances" };

function PaiementForm({ req, envoi, agir }) {
  const especesPossibles = (req.facture?.montant ?? 0) <= 250000;
  const [form, setForm] = useState({ mode: req.paiement?.mode || (especesPossibles ? "especes" : "virement"), reference: req.paiement?.reference || "" });
  if (!req.facture || !req.bon_commande) {
    return <EtapeEnAttente titre="9. Paiement">L'ordre de paiement attend la facture du fournisseur enregistrée par l'équipe finance.</EtapeEnAttente>;
  }
  return (
    <>
      <CardHeader>
        <CardTitle>9. Paiement</CardTitle>
        <CardDescription>
          {fcfa(req.facture.montant)} FCFA à payer à {req.bon_commande.fournisseur}.{" "}
          {especesPossibles ? "En espèces, la Direction vise avant le paiement." : "Au-delà de 250 000 FCFA : chèque ou virement, double signature Direction et Finances."}
        </CardDescription>
      </CardHeader>
      <CardContent className="grid gap-3">
        <fieldset className="grid grid-cols-3 gap-2">
          <legend className="mb-1.5 text-[13.5px] font-semibold">Mode de paiement</legend>
          {[["especes", "Espèces"], ["cheque", "Chèque"], ["virement", "Virement"]].map(([code, libelle]) => (
            <label key={code} className={cn("flex cursor-pointer items-center justify-center gap-2 rounded-md border px-2 py-2 text-sm font-semibold",
              form.mode === code ? "border-primary bg-secondary text-secondary-foreground" : "border-border",
              code === "especes" && !especesPossibles && "cursor-not-allowed opacity-50")}>
              <input type="radio" name="mode" className="sr-only" value={code} checked={form.mode === code} disabled={code === "especes" && !especesPossibles}
                onChange={() => setForm({ ...form, mode: code })} />
              {libelle}
            </label>
          ))}
        </fieldset>
        {form.mode !== "especes" && (
          <div><Label htmlFor="reference">Numéro du {form.mode === "cheque" ? "chèque" : "virement"}</Label><Input id="reference" required value={form.reference} onChange={(e) => setForm({ ...form, reference: e.target.value })} /></div>
        )}
        <Button disabled={envoi || (form.mode !== "especes" && !form.reference.trim())} onClick={() => agir("preparer_paiement", form)}>
          <Banknote aria-hidden="true" /> {req.paiement ? "Modifier l'ordre de paiement" : "Préparer l'ordre de paiement"}
        </Button>
        {req.paiement && <SignaturesEnCours paiement={req.paiement} />}
      </CardContent>
    </>
  );
}

function SignatureForm({ req, envoi, agir }) {
  const p = req.paiement;
  if (!p) {
    return <EtapeEnAttente titre="9. Signature du paiement">Aucun ordre de paiement n'est préparé : il n'y a rien à viser ni à signer pour le moment.</EtapeEnAttente>;
  }
  const derniere = p.manquantes.length === 1;
  return (
    <>
      <CardHeader>
        <CardTitle>{p.mode === "especes" ? "9. Visa préalable" : "9. Signature du paiement"}</CardTitle>
        <CardDescription>
          {p.mode_libelle}{p.reference ? ` n° ${p.reference}` : ""} · {fcfa(p.montant)} FCFA à {req.bon_commande?.fournisseur ?? "—"}, préparé par {p.prepare_par}.
        </CardDescription>
      </CardHeader>
      <CardContent className="grid gap-3">
        <SignaturesEnCours paiement={p} />
        <Button variant="success" disabled={envoi} onClick={() => agir("signer")}>
          {p.mode === "especes" ? <PenLine aria-hidden="true" /> : <Signature aria-hidden="true" />}
          {derniere ? (p.mode === "especes" ? "Viser et payer" : "Signer et payer") : "Signer"}
        </Button>
        {derniere && <p className="text-xs text-muted-foreground">Votre signature est la dernière requise : le paiement sera exécuté{p.mode === "especes" ? " et la sortie inscrite au brouillard de caisse" : ""}.</p>}
      </CardContent>
    </>
  );
}

function SignaturesEnCours({ paiement }) {
  return (
    <ul className="grid gap-1.5 text-sm">
      {paiement.requises.map((qualite) => {
        const signature = paiement.signatures.find((s) => s.qualite === qualite);
        return (
          <li key={qualite} className="flex items-center justify-between gap-2 rounded-md border border-border px-3 py-2">
            <span>{QUALITES[qualite]}</span>
            {signature
              ? <span className="font-semibold text-success">Signé par {signature.nom}</span>
              : <span className="text-muted-foreground">En attente</span>}
          </li>
        );
      })}
    </ul>
  );
}
