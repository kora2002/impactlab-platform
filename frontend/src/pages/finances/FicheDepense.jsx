import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import { ArrowLeft, Check, ClipboardCheck, Lock, Plus, Send, ShieldCheck, Trash2, Undo2 } from "lucide-react";
import api from "../../services/api";
import { useAuth } from "../../contexts/useAuth";
import { Badge } from "../../components/ui/Badge";
import { Button } from "../../components/ui/Button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "../../components/ui/Card";
import { Input, Label, Select, Textarea } from "../../components/ui/Input";
import { Etat } from "../conductor/ui";
import { dateFr, useDonnees } from "../conductor/outils";
import { fcfa } from "../planification/outils";
import { messageErreur } from "./outils";
import { cn } from "../../lib/utils";

const VARIANTS = {
  a_renseigner: "default", soumise: "warning", en_verification: "primary", a_regulariser: "warning", cloturee: "success",
};
const MODES = { caisse: "Caisse", virement: "Virement bancaire", mobile: "Mobile money", autre: "Autre moyen" };
const AUJOURD_HUI = new Date().toISOString().slice(0, 10);

// Fiche de suivi et de justification des dépenses (CDC trésorerie §8.5)
export default function FicheDepense() {
  const { id } = useParams();
  const { utilisateur } = useAuth();
  const ressource = useDonnees(`decaissements/fiches/${id}/`);
  const [message, setMessage] = useState({ texte: "", erreur: false });
  const gerant = ["direction", "finances"].includes(utilisateur?.role);

  const apres = (texte, recharger = true) => {
    setMessage({ texte, erreur: false });
    if (recharger) ressource.recharger();
  };
  const refus = (err) => setMessage({ texte: messageErreur(err), erreur: true });

  return (
    <Etat ressource={ressource}>
      {(fiche) => (
        <div className="mx-auto max-w-5xl">
          <Link to="/finances/justifications" className="mb-3 inline-flex items-center gap-1.5 text-sm font-semibold text-primary hover:underline">
            <ArrowLeft className="size-4" aria-hidden="true" /> Justifications
          </Link>

          <div className="mb-5">
            <h1 className="flex flex-wrap items-center gap-2 text-[24px] font-semibold leading-tight tracking-[-0.015em]">
              Fiche {fiche.reference}
              <Badge variant={VARIANTS[fiche.statut]}>{fiche.statut_libelle}</Badge>
            </h1>
            <p className="mt-1 text-sm text-muted-foreground">
              <Link to={`/finances/requisitions/${fiche.requisition.id}`} className="text-primary hover:underline">{fiche.requisition.reference}</Link>
              {" · "}{fiche.requisition.objet}{" · "}{fiche.projet_libelle}
              {fiche.activite_libelle ? ` · ${fiche.activite_libelle}` : ""}
            </p>
          </div>

          {message.texte && (
            <p role={message.erreur ? "alert" : "status"}
              className={cn("mb-4 rounded-md border px-4 py-3 text-sm",
                message.erreur ? "border-destructive/30 bg-destructive-soft text-destructive" : "border-success/30 bg-success-soft text-success")}>
              {message.texte}
            </p>
          )}

          <Recapitulatif resume={fiche.resume} />

          <div className="grid gap-5 lg:grid-cols-[minmax(0,1fr)_320px]">
            <div className="flex min-w-0 flex-col gap-5">
              <Identification fiche={fiche} />
              <Depenses fiche={fiche} apres={apres} refus={refus} />
              <Complements fiche={fiche} apres={apres} refus={refus} />
              <Retours fiche={fiche} gerant={gerant} apres={apres} refus={refus} />
            </div>
            <div className="flex flex-col gap-5">
              <Actions fiche={fiche} gerant={gerant} apres={apres} refus={refus} />
            </div>
          </div>
        </div>
      )}
    </Etat>
  );
}

// ─── Récapitulatif automatique (CDC §8.5.d) ───────────────────────────────────

function Recapitulatif({ resume }) {
  const cartes = [
    { libelle: "Total décaissé", valeur: resume.decaisse, note: "Demande initiale et compléments payés" },
    { libelle: "Dépenses justifiées", valeur: resume.depenses_justifiees, note: "Lignes de dépense validées" },
    { libelle: "Retours confirmés", valeur: resume.retours_confirmes, note: resume.retours_en_attente ? `${fcfa(resume.retours_en_attente)} FCFA en attente` : "Encaissés par la trésorerie" },
    { libelle: "Reliquat à retourner", valeur: resume.reliquat, note: resume.reliquat > 0 ? "Retour ou régularisation attendu" : "Fiche équilibrée", alerte: resume.reliquat > 0 },
  ];
  return (
    <div className="mb-5 grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
      {cartes.map((carte) => (
        <Card key={carte.libelle}>
          <CardHeader className="pb-1"><CardDescription>{carte.libelle}</CardDescription></CardHeader>
          <CardContent>
            <p className={cn("text-2xl font-bold tabular-nums", carte.alerte ? "text-warning" : "text-foreground")}>
              {fcfa(carte.valeur)} <span className="text-sm font-semibold text-muted-foreground">FCFA</span>
            </p>
            <p className="mt-1 text-xs text-muted-foreground">{carte.note}</p>
          </CardContent>
        </Card>
      ))}
    </div>
  );
}

function Identification({ fiche }) {
  const lignes = [
    ["Bénéficiaire", fiche.beneficiaire],
    ["Service ou équipe", fiche.service || "—"],
    ["Période", fiche.periode || "—"],
    ["Lieu d'exécution", fiche.lieu || "—"],
    ["Ordre de paiement", fiche.paiement ? `${fiche.paiement.mode_libelle}${fiche.paiement.reference ? ` n° ${fiche.paiement.reference}` : ""} · ${fcfa(fiche.paiement.montant)} FCFA` : "—"],
    ["Payé le", fiche.paiement?.date_execution ? dateFr(fiche.paiement.date_execution) : "—"],
  ];
  return (
    <Card>
      <CardHeader><CardTitle>Identification</CardTitle></CardHeader>
      <CardContent>
        <dl className="grid gap-x-6 gap-y-2 text-sm sm:grid-cols-2">
          {lignes.map(([libelle, valeur]) => (
            <div key={libelle}>
              <dt className="text-xs uppercase tracking-wide text-muted-foreground">{libelle}</dt>
              <dd className="font-semibold text-foreground">{valeur}</dd>
            </div>
          ))}
        </dl>
      </CardContent>
    </Card>
  );
}

// ─── Lignes de dépense (CDC §8.5.a) ───────────────────────────────────────────

function Depenses({ fiche, apres, refus }) {
  const peutEcrire = fiche.actions.includes("renseigner");
  const [form, setForm] = useState({ designation: "", quantite: 1, cout_unitaire: "", fournisseur: "", date: AUJOURD_HUI, justificatif: "" });
  const changer = (champ, valeur) => setForm((f) => ({ ...f, [champ]: valeur }));

  const ajouter = (e) => {
    e.preventDefault();
    api.post(`decaissements/fiches/${fiche.id}/lignes/`, {
      ...form, quantite: Number(form.quantite), cout_unitaire: Number(form.cout_unitaire),
    }).then(({ data }) => {
      setForm({ designation: "", quantite: 1, cout_unitaire: "", fournisseur: "", date: AUJOURD_HUI, justificatif: "" });
      apres(`Dépense ajoutée : ${data.resume.depenses_justifiees.toLocaleString("fr-FR")} FCFA justifiés.`);
    }).catch(refus);
  };

  const retirer = (ligne) => api.delete(`decaissements/lignes-depense/${ligne.id}/`)
    .then(({ data }) => apres(`Dépense retirée : ${data.resume.depenses_justifiees.toLocaleString("fr-FR")} FCFA justifiés.`))
    .catch(refus);

  return (
    <Card>
      <CardHeader>
        <CardTitle>Dépenses effectuées</CardTitle>
        <CardDescription>Une ligne par dépense, avec la référence de sa pièce justificative.</CardDescription>
      </CardHeader>
      <CardContent className="grid gap-4">
        {fiche.lignes.length === 0 ? (
          <p className="text-sm text-muted-foreground">Aucune dépense saisie.</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-border text-left text-xs uppercase tracking-wide text-muted-foreground">
                  <th className="pb-2 pr-3 font-semibold">Date</th>
                  <th className="pb-2 pr-3 font-semibold">Désignation</th>
                  <th className="pb-2 pr-3 font-semibold">Fournisseur</th>
                  <th className="pb-2 pr-3 font-semibold">Justificatif</th>
                  <th className="pb-2 pr-3 text-right font-semibold">Montant</th>
                  {peutEcrire && <th className="pb-2 font-semibold"><span className="sr-only">Retirer</span></th>}
                </tr>
              </thead>
              <tbody>
                {fiche.lignes.map((ligne) => (
                  <tr key={ligne.id} className="border-b border-border/70 last:border-0">
                    <td className="whitespace-nowrap py-2.5 pr-3 text-muted-foreground">{dateFr(ligne.date)}</td>
                    <td className="py-2.5 pr-3">
                      <span className="font-semibold">{ligne.designation}</span>
                      <span className="block text-xs text-muted-foreground">{ligne.quantite} × {fcfa(ligne.cout_unitaire)}</span>
                    </td>
                    <td className="py-2.5 pr-3 text-muted-foreground">{ligne.fournisseur || "—"}</td>
                    <td className="py-2.5 pr-3 text-muted-foreground">{ligne.justificatif || "—"}</td>
                    <td className="whitespace-nowrap py-2.5 pr-3 text-right font-semibold tabular-nums">{fcfa(ligne.montant)}</td>
                    {peutEcrire && (
                      <td className="py-2.5 text-right">
                        <Button size="sm" variant="outline" onClick={() => retirer(ligne)} aria-label={`Retirer ${ligne.designation}`}>
                          <Trash2 aria-hidden="true" />
                        </Button>
                      </td>
                    )}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}

        {peutEcrire && (
          <form onSubmit={ajouter} className="grid gap-3 rounded-md border border-border p-4 sm:grid-cols-2 lg:grid-cols-3">
            <div className="sm:col-span-2 lg:col-span-3"><Label htmlFor="d-designation">Désignation</Label>
              <Input id="d-designation" required value={form.designation} onChange={(e) => changer("designation", e.target.value)} placeholder="Ramettes de papier, transport, restauration…" /></div>
            <div><Label htmlFor="d-quantite">Quantité</Label>
              <Input id="d-quantite" type="number" min="1" required value={form.quantite} onChange={(e) => changer("quantite", e.target.value)} /></div>
            <div><Label htmlFor="d-cout">Coût unitaire (FCFA)</Label>
              <Input id="d-cout" type="number" min="1" required value={form.cout_unitaire} onChange={(e) => changer("cout_unitaire", e.target.value)} /></div>
            <div><Label htmlFor="d-date">Date</Label>
              <Input id="d-date" type="date" required value={form.date} onChange={(e) => changer("date", e.target.value)} /></div>
            <div><Label htmlFor="d-fournisseur">Fournisseur ou bénéficiaire</Label>
              <Input id="d-fournisseur" value={form.fournisseur} onChange={(e) => changer("fournisseur", e.target.value)} /></div>
            <div><Label htmlFor="d-justificatif">Référence du justificatif</Label>
              <Input id="d-justificatif" value={form.justificatif} onChange={(e) => changer("justificatif", e.target.value)} placeholder="Reçu n°…, facture n°…" /></div>
            <div className="flex items-end"><Button type="submit"><Plus aria-hidden="true" /> Ajouter la dépense</Button></div>
          </form>
        )}
      </CardContent>
    </Card>
  );
}

// ─── Décaissements complémentaires (CDC §8.5.b) ───────────────────────────────

function Complements({ fiche, apres, refus }) {
  const peutDemander = fiche.actions.includes("complement");
  const [form, setForm] = useState({ objet: "", montant: "", justification: "" });
  const changer = (champ, valeur) => setForm((f) => ({ ...f, [champ]: valeur }));

  const demander = (e) => {
    e.preventDefault();
    api.post(`decaissements/fiches/${fiche.id}/complements/`, { ...form, montant: Number(form.montant) })
      .then(({ data }) => {
        setForm({ objet: "", montant: "", justification: "" });
        const complement = data.complements.at(-1);
        apres(`Demande complémentaire ${complement.reference} créée : elle suit le circuit habituel de validation.`);
      }).catch(refus);
  };

  return (
    <Card>
      <CardHeader>
        <CardTitle>Décaissements complémentaires</CardTitle>
        <CardDescription>Chaque complément est une nouvelle demande, approuvée et payée selon le circuit habituel.</CardDescription>
      </CardHeader>
      <CardContent className="grid gap-4">
        {fiche.complements.length === 0 ? (
          <p className="text-sm text-muted-foreground">Aucun complément demandé.</p>
        ) : (
          <ul className="grid list-none gap-2">
            {fiche.complements.map((complement) => (
              <li key={complement.id} className="flex flex-wrap items-center gap-3 rounded-md border border-border px-3 py-2 text-sm">
                <Link to={`/finances/requisitions/${complement.requisition}`} className="font-semibold text-primary hover:underline">{complement.reference}</Link>
                <span className="flex-1 min-w-[12rem]">
                  <span className="block">{complement.objet}</span>
                  <span className="block text-xs text-muted-foreground">{complement.justification}</span>
                </span>
                <span className="tabular-nums font-semibold">{fcfa(complement.montant)}</span>
                <Badge variant={complement.statut === "payee" ? "success" : "default"}>{complement.statut_libelle}</Badge>
              </li>
            ))}
          </ul>
        )}

        {peutDemander && (
          <form onSubmit={demander} className="grid gap-3 rounded-md border border-border p-4">
            <p className="text-sm font-semibold text-foreground">Demander un décaissement complémentaire</p>
            <div><Label htmlFor="c-objet">Objet (facultatif)</Label>
              <Input id="c-objet" value={form.objet} onChange={(e) => changer("objet", e.target.value)} placeholder="Reprend l'objet de la fiche par défaut" /></div>
            <div className="grid gap-3 sm:grid-cols-2">
              <div><Label htmlFor="c-montant">Montant supplémentaire (FCFA)</Label>
                <Input id="c-montant" type="number" min="1" required value={form.montant} onChange={(e) => changer("montant", e.target.value)} /></div>
              <div><Label htmlFor="c-justification">Pourquoi le premier décaissement ne suffit-il pas ?</Label>
                <Textarea id="c-justification" required value={form.justification} onChange={(e) => changer("justification", e.target.value)} /></div>
            </div>
            <Button type="submit" variant="outline"><Plus aria-hidden="true" /> Créer la demande complémentaire</Button>
          </form>
        )}
      </CardContent>
    </Card>
  );
}

// ─── Retour de monnaie (CDC §8.5.c) ───────────────────────────────────────────

function Retours({ fiche, gerant, apres, refus }) {
  const peutDeclarer = fiche.actions.includes("retour");
  const comptes = useDonnees("decaissements/tresorerie/");
  const [form, setForm] = useState({ montant: "", mode: "virement", compte_tresorerie: "", reference: "", date: AUJOURD_HUI });
  const [preuve, setPreuve] = useState(null);
  const changer = (champ, valeur) => setForm((f) => ({ ...f, [champ]: valeur }));

  const declarer = (e) => {
    e.preventDefault();
    const donnees = new FormData();
    Object.entries(form).forEach(([cle, valeur]) => { if (valeur !== "") donnees.append(cle, valeur); });
    if (preuve) donnees.append("preuve", preuve);
    api.post(`decaissements/fiches/${fiche.id}/retours/`, donnees, { headers: { "Content-Type": "multipart/form-data" } })
      .then(() => {
        setForm({ montant: "", mode: "virement", compte_tresorerie: "", reference: "", date: AUJOURD_HUI });
        setPreuve(null);
        apres("Retour de monnaie déclaré : il sera encaissé après confirmation de la trésorerie.");
      }).catch(refus);
  };

  const confirmer = (retour) => api.post(`decaissements/retours/${retour.id}/confirmer/`)
    .then(({ data }) => apres(`Retour de ${retour.montant.toLocaleString("fr-FR")} FCFA confirmé : écriture proposée au journal, reliquat ${data.resume.reliquat.toLocaleString("fr-FR")} FCFA.`))
    .catch(refus);

  return (
    <Card>
      <CardHeader>
        <CardTitle>Retour de monnaie</CardTitle>
        <CardDescription>Le reliquat non utilisé est déclaré par le bénéficiaire, puis confirmé par la trésorerie.</CardDescription>
      </CardHeader>
      <CardContent className="grid gap-4">
        {fiche.retours.length === 0 ? (
          <p className="text-sm text-muted-foreground">Aucun retour déclaré.</p>
        ) : (
          <ul className="grid list-none gap-2">
            {fiche.retours.map((retour) => (
              <li key={retour.id} className="flex flex-wrap items-center gap-3 rounded-md border border-border px-3 py-2 text-sm">
                <Undo2 className="size-4 text-muted-foreground" aria-hidden="true" />
                <span className="flex-1 min-w-[12rem]">
                  <span className="block font-semibold">{fcfa(retour.montant)} FCFA · {MODES[retour.mode]}</span>
                  <span className="block text-xs text-muted-foreground">
                    {dateFr(retour.date)} · {retour.compte_libelle} · réf. {retour.reference} · déclaré par {retour.declare_par}
                    {retour.confirme_par ? ` · confirmé par ${retour.confirme_par} le ${dateFr(retour.confirme_le)}` : ""}
                  </span>
                </span>
                <Badge variant={retour.statut === "confirme" ? "success" : "warning"}>{retour.statut_libelle}</Badge>
                {gerant && retour.statut === "declare" && (
                  <Button size="sm" onClick={() => confirmer(retour)}><Check aria-hidden="true" /> Confirmer</Button>
                )}
              </li>
            ))}
          </ul>
        )}

        {peutDeclarer && fiche.resume.reste_a_declarer > 0 && (
          <form onSubmit={declarer} className="grid gap-3 rounded-md border border-border p-4">
            <p className="text-sm font-semibold text-foreground">
              Déclarer un retour de monnaie <span className="font-normal text-muted-foreground">(reste à retourner : {fcfa(fiche.resume.reste_a_declarer)} FCFA)</span>
            </p>
            <div className="grid gap-3 sm:grid-cols-2">
              <div><Label htmlFor="r-montant">Montant (FCFA)</Label>
                <Input id="r-montant" type="number" min="1" max={fiche.resume.reste_a_declarer} required value={form.montant} onChange={(e) => changer("montant", e.target.value)} /></div>
              <div><Label htmlFor="r-date">Date du retour</Label>
                <Input id="r-date" type="date" required value={form.date} onChange={(e) => changer("date", e.target.value)} /></div>
              <div><Label htmlFor="r-mode">Mode</Label>
                <Select id="r-mode" value={form.mode} onChange={(e) => changer("mode", e.target.value)}>
                  {Object.entries(MODES).map(([code, libelle]) => <option key={code} value={code}>{libelle}</option>)}
                </Select></div>
              <div><Label htmlFor="r-compte">Compte qui reçoit les fonds</Label>
                <Select id="r-compte" required value={form.compte_tresorerie} onChange={(e) => changer("compte_tresorerie", e.target.value)}>
                  <option value="">Choisir…</option>
                  {(comptes.data || []).map((compte) => <option key={compte.id} value={compte.id}>{compte.libelle}</option>)}
                </Select></div>
              <div><Label htmlFor="r-reference">Référence de la transaction ou du reçu</Label>
                <Input id="r-reference" required value={form.reference} onChange={(e) => changer("reference", e.target.value)} /></div>
              <div><Label htmlFor="r-preuve">Preuve (facultatif)</Label>
                <Input id="r-preuve" type="file" onChange={(e) => setPreuve(e.target.files[0] || null)} /></div>
            </div>
            <Button type="submit" variant="outline"><Send aria-hidden="true" /> Déclarer le retour</Button>
          </form>
        )}
      </CardContent>
    </Card>
  );
}

// ─── Actions de suivi ─────────────────────────────────────────────────────────

function Actions({ fiche, gerant, apres, refus }) {
  const [motif, setMotif] = useState("");
  const [derogation, setDerogation] = useState(false);

  const agir = (action, donnees = {}, texte = "Fiche mise à jour.") => api.post(`decaissements/fiches/${fiche.id}/${action}/`, donnees)
    .then(({ data }) => apres(data.statut === "cloturee" ? "Fiche clôturée : toutes les dépenses sont justifiées et le reliquat régularisé." : texte))
    .catch(refus);

  return (
    <Card className="border-primary/40">
      <CardHeader>
        <CardTitle>Suivi de la fiche</CardTitle>
        <CardDescription>
          {fiche.statut === "cloturee"
            ? `Clôturée par ${fiche.cloturee_par} le ${dateFr(fiche.cloturee_le)}${fiche.derogation ? ` · dérogation : ${fiche.motif_derogation}` : ""}.`
            : "La clôture est refusée tant qu'un reliquat n'est pas retourné ou régularisé."}
        </CardDescription>
      </CardHeader>
      <CardContent className="grid gap-3">
        {fiche.actions.includes("soumettre") && (
          <Button onClick={() => agir("soumettre", {}, "Fiche soumise : la trésorerie vérifie les justifications.")}>
            <Send aria-hidden="true" /> Soumettre pour justification
          </Button>
        )}
        {fiche.actions.includes("verifier") && (
          <Button onClick={() => agir("verifier", {}, "Justifications vérifiées.")}>
            <ShieldCheck aria-hidden="true" /> Vérifier les justifications
          </Button>
        )}
        {fiche.actions.includes("cloturer") && (
          <>
            {fiche.resume.reliquat > 0 && (
              <div className="grid gap-2 rounded-md border border-warning/40 bg-warning-soft/40 p-3 text-sm">
                <p className="font-semibold text-warning">Reliquat de {fcfa(fiche.resume.reliquat)} FCFA non retourné.</p>
                <p className="text-muted-foreground">Déclarez le retour de monnaie, ou clôturez par dérogation de la Direction.</p>
                <label className="flex items-center gap-2 font-semibold">
                  <input type="checkbox" checked={derogation} onChange={(e) => setDerogation(e.target.checked)} />
                  Clôturer par dérogation
                </label>
                {derogation && (
                  <Textarea aria-label="Motif de la dérogation" required placeholder="Motif de la dérogation (obligatoire)"
                    value={motif} onChange={(e) => setMotif(e.target.value)} />
                )}
              </div>
            )}
            <Button variant={fiche.resume.reliquat > 0 ? "outline" : "primary"}
              onClick={() => agir("cloturer", { derogation, motif })}>
              <Lock aria-hidden="true" /> Clôturer la fiche
            </Button>
          </>
        )}
        {fiche.actions.length === 0 && (
          <p className="flex items-center gap-2 text-sm text-muted-foreground">
            <ClipboardCheck className="size-4" aria-hidden="true" /> Aucune action attendue de votre part.
          </p>
        )}
        {!gerant && fiche.statut !== "cloturee" && (
          <p className="text-xs text-muted-foreground">La vérification et la confirmation des retours sont réservées à l'équipe finance.</p>
        )}
      </CardContent>
    </Card>
  );
}
