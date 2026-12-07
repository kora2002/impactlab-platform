import { useState } from "react";
import { Link, useNavigate, useParams, useSearchParams } from "react-router-dom";
import { ArrowLeft, Check, CircleCheck, ClipboardCheck, Plus, Printer, Save, Send, Trash2, TriangleAlert, Undo2, X } from "lucide-react";
import api from "../../services/api";
import { Badge } from "../../components/ui/Badge";
import { Button } from "../../components/ui/Button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "../../components/ui/Card";
import { Input, Label, Select, Textarea } from "../../components/ui/Input";
import { Etat } from "../conductor/ui";
import { dateFr, useDonnees } from "../conductor/outils";
import { fcfa } from "../planification/outils";
import { ACTIONS_ACHAT, ETAPES, MODELES, STATUTS, etapeCourante, echeancier, messageErreur, moisCourant, moisFr, montantBesoin } from "./outils";
import { cn } from "../../lib/utils";
import { PanneauAchat, SuiviAchat } from "./Achat";
import { Initiales } from "./Frise";
import { Onglets } from "../../components/ui/Onglets";
import MenuDeroulant from "../../components/ui/MenuDeroulant";

const BESOIN_VIDE = () => ({ designation: "", quantite: 1, prix_unitaire: "", premier_mois: moisCourant(), nb_mois: 1 });

// /finances/requisitions/nouvelle et /finances/requisitions/:id
export default function Requisition() {
  const { id } = useParams();
  return id ? <Fiche id={id} /> : <Formulaire />;
}

function Fiche({ id }) {
  const ressource = useDonnees(`decaissements/requisitions/${id}/`);
  return (
    <Etat ressource={ressource}>
      {(req) => (req.actions.includes("modifier")
        ? <Formulaire key={req.id} initiale={req} recharger={ressource.recharger} />
        : <Vue req={req} recharger={ressource.recharger} />)}
    </Etat>
  );
}

// ─── Étapes 1 et 2 : la demande et son chiffrage ──────────────────────────────

function Formulaire({ initiale, recharger }) {
  const navigate = useNavigate();
  const projets = useDonnees("decaissements/projets/");
  const [form, setForm] = useState(() => ({
    projet: initiale?.projet ?? "", activite: initiale?.activite ?? "",
    objet: initiale?.objet ?? "", justification: initiale?.justification ?? "",
    besoins: initiale?.besoins.length
      ? initiale.besoins.map((b) => ({ ...b, premier_mois: b.premier_mois.slice(0, 7) }))
      : [BESOIN_VIDE()],
  }));
  const [erreur, setErreur] = useState("");
  const [envoi, setEnvoi] = useState(false);

  const projet = (projets.data || []).find((p) => String(p.id) === String(form.projet));
  const total = form.besoins.reduce((somme, b) => somme + montantBesoin(b), 0);
  const renvoi = initiale?.decisions.filter((d) => d.sens === "renvoyee").at(-1);

  const changer = (champ, valeur) => setForm((f) => ({ ...f, [champ]: valeur, ...(champ === "projet" && { activite: "" }) }));
  const changerBesoin = (i, champ, valeur) =>
    setForm((f) => ({ ...f, besoins: f.besoins.map((b, j) => (j === i ? { ...b, [champ]: valeur } : b)) }));

  const enregistrer = async (soumettre) => {
    setErreur("");
    setEnvoi(true);
    const donnees = {
      ...form,
      activite: form.activite || null,
      besoins: form.besoins.map(({ designation, quantite, prix_unitaire, premier_mois, nb_mois }) => ({
        designation, quantite: Number(quantite), prix_unitaire: Number(prix_unitaire), premier_mois: `${premier_mois}-01`, nb_mois: Number(nb_mois),
      })),
    };
    try {
      const { data } = initiale
        ? await api.patch(`decaissements/requisitions/${initiale.id}/`, donnees)
        : await api.post("decaissements/requisitions/", donnees);
      if (soumettre) await api.post(`decaissements/requisitions/${data.id}/soumettre/`);
      if (initiale) recharger();
      else navigate(`/finances/requisitions/${data.id}`, { replace: true });
    } catch (err) {
      setErreur(messageErreur(err));
    } finally {
      setEnvoi(false);
    }
  };

  const supprimer = () => {
    if (!window.confirm(`Supprimer la demande ${initiale.reference} ? Cette action est irréversible.`)) return;
    api.delete(`decaissements/requisitions/${initiale.id}/`)
      .then(() => navigate("/finances/requisitions"))
      .catch((err) => setErreur(messageErreur(err)));
  };

  return (
    <form className="mx-auto max-w-6xl" onSubmit={(e) => { e.preventDefault(); enregistrer(true); }}>
      <Entete
        titre={initiale ? `${initiale.reference} · brouillon` : "Nouvelle réquisition"}
        sousTitre="Décrivez le besoin et chiffrez-le sur toute la période : l'équipe finance l'imputera ensuite sur le budget du projet."
      />
      {renvoi && (
        <Alerte variant="warning">
          <strong>Renvoyée pour correction par {renvoi.auteur}</strong> le {dateFr(renvoi.date)} : {renvoi.commentaire}
        </Alerte>
      )}

      {/* Le tableau des besoins a besoin de toute la largeur : le récapitulatif ne passe à droite que sur très grand écran */}
      <div className="grid gap-5 2xl:grid-cols-[minmax(0,1fr)_320px]">
        <div className="flex min-w-0 flex-col gap-5">
          <Card>
            <CardHeader>
              <CardTitle>1. La demande</CardTitle>
              <CardDescription>À quoi sert la dépense, et pour quel projet.</CardDescription>
            </CardHeader>
            <CardContent className="grid gap-4 sm:grid-cols-2">
              <div>
                <Label htmlFor="projet">Projet</Label>
                <Select id="projet" required value={form.projet} onChange={(e) => changer("projet", e.target.value)}>
                  <option value="">Choisir un projet</option>
                  {(projets.data || []).map((p) => <option key={p.id} value={p.id}>{p.libelle}</option>)}
                </Select>
              </div>
              <div>
                <Label htmlFor="activite">Activité <span className="font-normal text-muted-foreground">(facultatif)</span></Label>
                <Select id="activite" value={form.activite} onChange={(e) => changer("activite", e.target.value)} disabled={!projet?.activites.length}>
                  <option value="">{projet?.activites.length ? "Aucune en particulier" : "Pas d'activité pour ce projet"}</option>
                  {(projet?.activites || []).map((a) => <option key={a.id} value={a.id}>{a.libelle}</option>)}
                </Select>
              </div>
              <div className="sm:col-span-2">
                <Label htmlFor="objet">Objet</Label>
                <Input id="objet" required maxLength={200} value={form.objet} onChange={(e) => changer("objet", e.target.value)}
                  placeholder="Ateliers d'orientation des Jeunes Pairs, cohorte 3" />
              </div>
              <div className="sm:col-span-2">
                <Label htmlFor="justification">Justification</Label>
                <Textarea id="justification" value={form.justification} onChange={(e) => changer("justification", e.target.value)}
                  placeholder="Pourquoi cette dépense est nécessaire, à quelle activité du projet elle répond." />
              </div>
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle>2. Le chiffrage sur la période</CardTitle>
              <CardDescription>Une ligne par besoin. Pour une dépense répétée (location, indemnités…), indiquez le premier mois et le nombre de mois.</CardDescription>
            </CardHeader>
            <CardContent>
              <div className="overflow-x-auto">
                <table className="w-full min-w-[720px] text-sm">
                  <thead>
                    <tr className="text-left text-xs uppercase tracking-wide text-muted-foreground">
                      <th className="pb-2 pr-2 font-semibold">Désignation</th>
                      <th className="w-20 pb-2 pr-2 font-semibold">Qté</th>
                      <th className="w-32 pb-2 pr-2 font-semibold">Prix unitaire</th>
                      <th className="w-36 pb-2 pr-2 font-semibold">À partir de</th>
                      <th className="w-20 pb-2 pr-2 font-semibold">Mois</th>
                      <th className="w-28 pb-2 pr-2 text-right font-semibold">Montant</th>
                      <th className="w-10 pb-2" aria-label="Retirer" />
                    </tr>
                  </thead>
                  <tbody>
                    {form.besoins.map((b, i) => (
                      <tr key={i} className="align-top">
                        <td className="py-1 pr-2"><Input required aria-label={`Désignation du besoin ${i + 1}`} value={b.designation} onChange={(e) => changerBesoin(i, "designation", e.target.value)} placeholder="Location de salle" /></td>
                        <td className="py-1 pr-2"><Input required type="number" min="1" aria-label="Quantité" value={b.quantite} onChange={(e) => changerBesoin(i, "quantite", e.target.value)} /></td>
                        <td className="py-1 pr-2"><Input required type="number" min="0" step="1" aria-label="Prix unitaire en FCFA" value={b.prix_unitaire} onChange={(e) => changerBesoin(i, "prix_unitaire", e.target.value)} /></td>
                        <td className="py-1 pr-2"><Input required type="month" aria-label="Premier mois" value={b.premier_mois} onChange={(e) => changerBesoin(i, "premier_mois", e.target.value)} /></td>
                        <td className="py-1 pr-2"><Input required type="number" min="1" max="60" aria-label="Nombre de mois" value={b.nb_mois} onChange={(e) => changerBesoin(i, "nb_mois", e.target.value)} /></td>
                        <td className="py-1 pr-2 pt-3 text-right font-semibold tabular-nums">{fcfa(montantBesoin(b))}</td>
                        <td className="py-1">
                          <Button variant="ghost" size="icon" aria-label={`Retirer le besoin ${i + 1}`} disabled={form.besoins.length === 1}
                            onClick={() => setForm((f) => ({ ...f, besoins: f.besoins.filter((_, j) => j !== i) }))}>
                            <Trash2 aria-hidden="true" />
                          </Button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              <Button variant="outline" size="sm" className="mt-3" onClick={() => setForm((f) => ({ ...f, besoins: [...f.besoins, BESOIN_VIDE()] }))}>
                <Plus aria-hidden="true" /> Ajouter un besoin
              </Button>
            </CardContent>
          </Card>
        </div>

        <div className="2xl:sticky 2xl:top-6 2xl:self-start">
          <Recapitulatif total={total} echeances={echeancier(form.besoins)}>
            {erreur && <Alerte variant="destructive" className="mb-3">{erreur}</Alerte>}
            <div className="grid gap-2">
              <Button type="submit" disabled={envoi}><Send aria-hidden="true" /> {envoi ? "Envoi en cours…" : "Envoyer à l'équipe finance"}</Button>
              <Button variant="outline" disabled={envoi} onClick={(e) => { e.currentTarget.form.reportValidity() && enregistrer(false); }}>
                <Save aria-hidden="true" /> Enregistrer le brouillon
              </Button>
              {initiale && <Button variant="destructive-outline" onClick={supprimer}><Trash2 aria-hidden="true" /> Supprimer la demande</Button>}
            </div>
          </Recapitulatif>
        </div>
      </div>
    </form>
  );
}

// ─── Étapes 3 et 4 : vérification finance et approbation ──────────────────────

function Vue({ req, recharger }) {
  const [commentaire, setCommentaire] = useState("");
  const [erreur, setErreur] = useState("");
  const [envoi, setEnvoi] = useState(false);
  const etape = etapeCourante(req);
  const enConsultation = req.statut === "verifiee";  // mise en concurrence : les Finances peuvent encore renvoyer ou rejeter
  const retenue = req.offres.find((o) => o.retenue);
  const enAchat = req.actions.some((a) => ACTIONS_ACHAT.includes(a));
  // L'onglet vit dans l'adresse : un lien partagé ouvre la même section
  const [params, setParams] = useSearchParams();
  const onglet = params.get("onglet") || "details";
  const onglets = [
    { id: "details", libelle: "Détails" },
    { id: "achat", libelle: "Achat", compte: req.offres.length || undefined },
    { id: "paiement", libelle: "Paiement" },
    { id: "historique", libelle: "Historique", compte: req.decisions.length },
  ];

  const agir = (action, donnees = {}) => {
    setErreur("");
    setEnvoi(true);
    api.post(`decaissements/requisitions/${req.id}/${action}/`, { commentaire, ...donnees })
      .then(() => { setCommentaire(""); recharger(); })
      .catch((err) => setErreur(messageErreur(err)))
      .finally(() => setEnvoi(false));
  };

  return (
    <div className="mx-auto max-w-6xl">
      <Entete
        titre={<>{req.reference} <Badge variant={STATUTS[req.statut]?.variant} className="ml-2 align-middle">{req.statut_libelle}</Badge></>}
        sousTitre={`${req.objet} · ${req.projet_libelle}${req.activite_libelle ? ` · ${req.activite_libelle}` : ""} · demandée par ${req.demandeur_nom} le ${dateFr(req.created_at)}`}
        actions={<MenuImpression id={req.id} />}
      />

      {etape >= 0 ? <Etapes courante={etape} /> : (
        <Alerte variant="destructive"><strong>Demande rejetée.</strong> {req.decisions.at(-1)?.commentaire}</Alerte>
      )}

      <div className="grid gap-5 lg:grid-cols-[minmax(0,1fr)_340px]">
        <div className="flex min-w-0 flex-col gap-4">
          <Onglets label="Sections de la demande" onglets={onglets} actif={onglet} onChange={(id) => setParams({ onglet: id }, { replace: true })} />
          <div role="tabpanel" aria-label={onglets.find((o) => o.id === onglet)?.libelle} className="flex flex-col gap-5">
          {onglet === "details" && (<>
          <Card>
            <CardHeader><CardTitle>Besoins chiffrés</CardTitle></CardHeader>
            <CardContent className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead>
                  <tr className="border-b border-border text-left text-xs uppercase tracking-wide text-muted-foreground">
                    <th className="pb-2 pr-3 font-semibold">Désignation</th>
                    <th className="pb-2 pr-3 text-right font-semibold">Qté × prix</th>
                    <th className="pb-2 pr-3 font-semibold">Période</th>
                    <th className="pb-2 text-right font-semibold">Montant</th>
                  </tr>
                </thead>
                <tbody>
                  {req.besoins.map((b) => (
                    <tr key={b.id} className="border-b border-border/70 last:border-0">
                      <td className="py-2.5 pr-3">{b.designation}</td>
                      <td className="whitespace-nowrap py-2.5 pr-3 text-right tabular-nums">{b.quantite} × {fcfa(b.prix_unitaire)}</td>
                      <td className="whitespace-nowrap py-2.5 pr-3 text-muted-foreground">
                        {b.nb_mois > 1 ? `${b.nb_mois} mois dès ${moisFr(b.premier_mois.slice(0, 7))}` : moisFr(b.premier_mois.slice(0, 7))}
                      </td>
                      <td className="whitespace-nowrap py-2.5 text-right font-semibold tabular-nums">{fcfa(b.montant)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
              {req.justification && <p className="mt-4 text-sm text-muted-foreground"><strong className="text-foreground">Justification :</strong> {req.justification}</p>}
            </CardContent>
          </Card>

          {req.imputations.length > 0 && (
            <Card>
              <CardHeader>
                <CardTitle>Lignes budgétaires imputées</CardTitle>
                <CardDescription>Choisies par l'équipe finance. Disponible après prise en compte de cette demande.</CardDescription>
              </CardHeader>
              <CardContent className="grid gap-3">
                {req.imputations.map((imp) => <LigneImputee key={imp.ligne} imputation={imp} />)}
              </CardContent>
            </Card>
          )}

          </>)}
          {onglet === "achat" && <OngletAchat req={req} />}
          {onglet === "paiement" && <OngletPaiement req={req} />}
          {onglet === "historique" && <Historique decisions={req.decisions} />}
          </div>
        </div>

        <div className="grid gap-5 lg:sticky lg:top-6 lg:self-start">
          <Recapitulatif total={req.total} echeances={req.echeancier} />

          {enAchat && <PanneauAchat req={req} recharger={recharger} />}
          {req.actions.some((a) => ["verifier", "approuver", "renvoyer", "rejeter"].includes(a)) && (
            <Card className="border-primary/40">
              <CardHeader>
                <CardTitle>{req.actions.includes("verifier") ? "3. Vérification finance" : enConsultation ? "Renvoyer ou rejeter la demande" : "5. Approbation"}</CardTitle>
                <CardDescription>
                  {req.actions.includes("verifier")
                    ? "Imputez la demande sur une ou plusieurs lignes du budget du projet."
                    : enConsultation
                      ? "Si aucune offre ne convient ou si la demande doit être revue."
                      : `Offre retenue : ${retenue?.fournisseur_nom}, ${fcfa(retenue?.montant)} FCFA. Approbations : ${req.approbations.obtenues} sur ${req.approbations.requises}${req.approbations.requises > 1 ? " (au-delà de 50 000 FCFA, deux personnes de la Direction)" : ""}.`}
                </CardDescription>
              </CardHeader>
              <CardContent className="grid gap-3">
                {req.actions.includes("verifier") && (
                  <Imputations req={req} envoi={envoi} valider={(imputations) => agir("verifier", { imputations })} />
                )}
                <div>
                  <Label htmlFor="commentaire">Commentaire</Label>
                  <Textarea id="commentaire" value={commentaire} onChange={(e) => setCommentaire(e.target.value)}
                    placeholder={req.actions.includes("verifier") ? "Obligatoire pour une dérogation, un renvoi ou un rejet" : "Obligatoire pour un renvoi ou un rejet"} />
                </div>
                {erreur && <Alerte variant="destructive">{erreur}</Alerte>}
                {req.actions.includes("approuver") && (
                  <Button variant="success" disabled={envoi} onClick={() => agir("approuver")}><Check aria-hidden="true" /> Approuver</Button>
                )}
                {!req.actions.includes("approuver") && req.actions.includes("renvoyer") && !req.actions.includes("verifier") && !enConsultation && (
                  <p className="text-sm text-muted-foreground">Vous avez déjà donné votre avis : une autre personne de la Direction doit approuver.</p>
                )}
                <div className="grid grid-cols-2 gap-2">
                  <Button variant="outline" disabled={envoi} onClick={() => agir("renvoyer")}><Undo2 aria-hidden="true" /> Renvoyer</Button>
                  <Button variant="destructive-outline" disabled={envoi} onClick={() => window.confirm("Rejeter définitivement cette demande ?") && agir("rejeter")}>
                    <X aria-hidden="true" /> Rejeter
                  </Button>
                </div>
              </CardContent>
            </Card>
          )}
        </div>
      </div>
    </div>
  );
}

/** Éditeur d'imputations de l'équipe finance : une ou plusieurs lignes, la somme doit tomber sur le total. */
function Imputations({ req, envoi, valider }) {
  const lignes = useDonnees("decaissements/lignes/", { projet: req.projet });
  const [parts, setParts] = useState([{ ligne: "", montant: req.total }]);
  const impute = parts.reduce((somme, p) => somme + (Number(p.montant) || 0), 0);
  const ligneDe = (id) => (lignes.data || []).find((l) => String(l.id) === String(id));

  if (lignes.chargement) return <div className="squelette h-20" />;
  if (!lignes.data?.length) {
    return (
      <Alerte variant="warning">
        Ce projet n'a pas encore de lignes budgétaires. <Link to="/finances/budgets" className="font-semibold underline">Saisissez son budget</Link>, puis revenez à cette demande.
      </Alerte>
    );
  }

  const changer = (i, champ, valeur) => setParts((ps) => ps.map((p, j) => (j === i ? { ...p, [champ]: valeur } : p)));
  return (
    <div className="grid gap-2">
      {parts.map((p, i) => {
        const ligne = ligneDe(p.ligne);
        const depasse = ligne && Number(p.montant) > ligne.situation.disponible;
        return (
          <div key={i} className="grid gap-1.5 rounded-md border border-border p-2.5">
            <Select aria-label={`Ligne budgétaire ${i + 1}`} value={p.ligne} onChange={(e) => changer(i, "ligne", e.target.value)}>
              <option value="">Choisir une ligne</option>
              {lignes.data.map((l) => (
                <option key={l.id} value={l.id}>{l.code} {l.libelle} — disponible {fcfa(l.situation.disponible)}</option>
              ))}
            </Select>
            <div className="flex items-center gap-2">
              <Input type="number" min="1" aria-label={`Montant imputé ${i + 1}`} value={p.montant} onChange={(e) => changer(i, "montant", e.target.value)} />
              {parts.length > 1 && (
                <Button variant="ghost" size="icon" aria-label={`Retirer l'imputation ${i + 1}`} onClick={() => setParts((ps) => ps.filter((_, j) => j !== i))}>
                  <Trash2 aria-hidden="true" />
                </Button>
              )}
            </div>
            {depasse && <p className="flex items-center gap-1.5 text-xs font-semibold text-warning"><TriangleAlert className="size-3.5" aria-hidden="true" /> Dépasse le disponible : motivez la dérogation en commentaire.</p>}
          </div>
        );
      })}
      <Button variant="ghost" size="sm" className="justify-self-start" onClick={() => setParts((ps) => [...ps, { ligne: "", montant: Math.max(0, req.total - impute) }])}>
        <Plus aria-hidden="true" /> Répartir sur une autre ligne
      </Button>
      <p className={cn("text-sm", impute === req.total ? "text-success" : "text-warning")}>
        Imputé : <strong className="tabular-nums">{fcfa(impute)}</strong> sur {fcfa(req.total)} FCFA
      </p>
      <Button disabled={envoi || impute !== req.total || parts.some((p) => !p.ligne)}
        onClick={() => valider(parts.map((p) => ({ ligne: Number(p.ligne), montant: Number(p.montant) })))}>
        <Check aria-hidden="true" /> Valider la vérification
      </Button>
    </div>
  );
}

// ─── Morceaux d'écran ─────────────────────────────────────────────────────────

function Entete({ titre, sousTitre, actions }) {
  return (
    <div className="mb-5">
      <Link to="/finances/requisitions" className="mb-2 inline-flex items-center gap-1.5 text-sm font-semibold text-primary hover:underline">
        <ArrowLeft className="size-4" aria-hidden="true" /> Réquisitions
      </Link>
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0">
          <h1 className="text-[24px] font-semibold leading-tight tracking-[-0.015em]">{titre}</h1>
          <p className="mt-1 max-w-3xl text-sm text-muted-foreground">{sousTitre}</p>
        </div>
        {actions}
      </div>
    </div>
  );
}

/** Les documents de décaissement aux modèles de l'organisation, prêts à imprimer et à signer. */
function MenuImpression({ id }) {
  const naviguer = useNavigate();
  return (
    <MenuDeroulant libelle={<><Printer className="size-4" aria-hidden="true" /> Imprimer</>}
      className="h-9 rounded-md border border-border bg-card px-3 text-[13.5px] font-medium text-foreground shadow-[0_1px_2px_rgba(0,0,0,0.05)] hover:bg-muted">
      {Object.entries(MODELES).map(([code, libelle]) => (
        <button key={code} onClick={() => naviguer(`/finances/requisitions/${id}/imprimer/${code}`)}>{libelle}</button>
      ))}
    </MenuDeroulant>
  );
}

function Etapes({ courante }) {
  return (
    <ol className="mb-5 grid grid-cols-2 gap-2 sm:grid-cols-3 lg:grid-cols-5" aria-label="Avancement de la demande">
      {ETAPES.map((libelle, i) => (
        <li key={libelle} aria-current={i === courante ? "step" : undefined}
          className={cn("flex items-center gap-2 rounded-md border px-3 py-2 text-[13px] font-semibold",
            i < courante && "border-success/30 bg-success-soft text-success",
            i === courante && "border-primary bg-secondary text-secondary-foreground",
            i > courante && "border-border bg-card text-muted-foreground")}>
          <span className={cn("flex size-5 shrink-0 items-center justify-center rounded-full text-[11px]",
            i < courante ? "bg-success text-white" : i === courante ? "bg-primary text-white" : "bg-muted")}>
            {i < courante ? <Check className="size-3" aria-hidden="true" /> : i + 1}
          </span>
          {libelle}
        </li>
      ))}
    </ol>
  );
}

function Recapitulatif({ total, echeances, children }) {
  const mois = Object.entries(echeances);
  const max = Math.max(1, ...mois.map(([, v]) => v));
  return (
    <Card>
      <CardHeader className="pb-2">
        <CardDescription>Coût estimé</CardDescription>
        <p className="text-3xl font-bold tabular-nums leading-tight">{fcfa(total)} <span className="text-base font-semibold text-muted-foreground">FCFA</span></p>
      </CardHeader>
      <CardContent>
        {mois.length > 0 && (
          <div className="mb-4">
            <p className="mb-2 text-xs font-semibold uppercase tracking-wide text-muted-foreground">Échéancier</p>
            <ul className="grid gap-1.5">
              {mois.map(([cle, valeur]) => (
                <li key={cle} className="grid grid-cols-[72px_minmax(0,1fr)_auto] items-center gap-2 text-xs">
                  <span className="text-muted-foreground">{moisFr(cle)}</span>
                  <span className="h-2 rounded-full bg-muted"><span className="block h-full rounded-full bg-primary" style={{ width: `${(valeur / max) * 100}%` }} /></span>
                  <span className="font-semibold tabular-nums">{fcfa(valeur)}</span>
                </li>
              ))}
            </ul>
          </div>
        )}
        {children}
      </CardContent>
    </Card>
  );
}

function LigneImputee({ imputation }) {
  const { prevu, disponible } = imputation.situation;
  const consomme = prevu ? Math.min(100, ((prevu - disponible) / prevu) * 100) : 100;
  return (
    <div className="rounded-md border border-border p-3">
      <div className="flex flex-wrap items-baseline justify-between gap-2 text-sm">
        <span className="font-semibold">{imputation.code} {imputation.libelle}</span>
        <span className="font-semibold tabular-nums">{fcfa(imputation.montant)} FCFA</span>
      </div>
      <div className="mt-2 h-2 rounded-full bg-muted"><div className={cn("h-full rounded-full", disponible < 0 ? "bg-destructive" : "bg-primary")} style={{ width: `${consomme}%` }} /></div>
      <p className={cn("mt-1 text-xs", disponible < 0 ? "font-semibold text-destructive" : "text-muted-foreground")}>
        Prévu {fcfa(prevu)} · disponible {fcfa(disponible)} FCFA
      </p>
    </div>
  );
}

function Historique({ decisions }) {
  const icones = { validee: CircleCheck, renvoyee: Undo2, rejetee: X };
  const couleurs = { validee: "text-success", renvoyee: "text-warning", rejetee: "text-destructive" };
  return (
    <Card>
      <CardHeader><CardTitle>Historique</CardTitle><CardDescription>Qui a fait quoi, et quand. Cet historique ne se modifie pas.</CardDescription></CardHeader>
      <CardContent>
        {decisions.length === 0 ? <p className="text-sm text-muted-foreground">La demande n'a pas encore été envoyée.</p> : (
          <ol className="relative grid list-none gap-4 before:absolute before:bottom-4 before:left-4 before:top-4 before:w-px before:bg-border">
            {decisions.map((d, i) => {
              const Icone = icones[d.sens];
              return (
                <li key={i} className="relative flex gap-3 text-sm">
                  <span className="relative">
                    <Initiales nom={d.auteur} className="ring-4 ring-card" />
                    <Icone className={cn("absolute -bottom-1 -right-1 size-4 rounded-full bg-card", couleurs[d.sens])} aria-hidden="true" />
                  </span>
                  <div className="min-w-0 pt-1">
                    <p><strong>{d.etape}</strong> · {d.sens_libelle.toLowerCase()} par {d.auteur} <span className="text-muted-foreground">le {dateFr(d.date)}</span></p>
                    {d.commentaire && <p className="text-muted-foreground">« {d.commentaire} »{d.derogation && <Badge variant="warning" className="ml-2">Dérogation</Badge>}</p>}
                  </div>
                </li>
              );
            })}
          </ol>
        )}
      </CardContent>
    </Card>
  );
}

function OngletAchat({ req }) {
  if (!req.offres.length && !req.bon_commande) {
    return <Card><CardContent className="p-8 text-center text-sm text-muted-foreground">La mise en concurrence n'a pas encore commencé : elle suit la vérification finance.</CardContent></Card>;
  }
  const moinsChere = Math.min(...req.offres.map((o) => o.montant));
  return (
    <>
      <SuiviAchat req={req} />
      {req.offres.length > 0 && (
        <Card>
          <CardHeader>
            <CardTitle>Offres comparées</CardTitle>
            <CardDescription>{req.offres_requises === 1 ? "Une offre suffit jusqu'à 250 000 FCFA." : "Au moins trois offres au-delà de 250 000 FCFA."}</CardDescription>
          </CardHeader>
          <CardContent className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-border text-left text-xs uppercase tracking-wide text-muted-foreground">
                  <th className="pb-2 pr-3 font-semibold">Fournisseur</th>
                  <th className="pb-2 pr-3 font-semibold">Délai</th>
                  <th className="pb-2 text-right font-semibold">Montant (FCFA)</th>
                </tr>
              </thead>
              <tbody>
                {req.offres.map((o) => (
                  <tr key={o.id} className={cn("border-b border-border/70 last:border-0", o.retenue && "bg-success-soft/60")}>
                    <td className="py-2.5 pr-3">
                      <span className="font-semibold">{o.fournisseur_nom}</span>
                      {o.retenue && <Badge variant="success" className="ml-2">Retenue</Badge>}
                      {o.montant === moinsChere && req.offres.length > 1 && <Badge className="ml-2">La moins chère</Badge>}
                    </td>
                    <td className="py-2.5 pr-3 text-muted-foreground">{o.delai || "—"}</td>
                    <td className="py-2.5 text-right font-semibold tabular-nums">{fcfa(o.montant)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </CardContent>
        </Card>
      )}
    </>
  );
}

function OngletPaiement({ req }) {
  const p = req.paiement;
  if (!p) {
    return (
      <Card><CardContent className="p-8 text-center text-sm text-muted-foreground">
        {req.facture ? "La facture est enregistrée : l'équipe finance doit préparer l'ordre de paiement." : "Le paiement vient après la facture du fournisseur."}
      </CardContent></Card>
    );
  }
  const qualites = { direction: "Direction", finances: "Finances" };
  return (
    <>
    <Card>
      <CardHeader>
        <CardTitle>Ordre de paiement</CardTitle>
        <CardDescription>
          {p.mode_libelle}{p.reference ? ` n° ${p.reference}` : ""} · {fcfa(p.montant)} FCFA · préparé par {p.prepare_par}
          {p.date_execution ? ` · payé le ${dateFr(p.date_execution)}` : ""}
        </CardDescription>
      </CardHeader>
      <CardContent>
        <ul className="grid list-none gap-2">
          {p.requises.map((qualite) => {
            const signature = p.signatures.find((s) => s.qualite === qualite);
            return (
              <li key={qualite} className="flex items-center gap-3 rounded-md border border-border px-3 py-2 text-sm">
                {signature ? <Initiales nom={signature.nom} /> : <span className="flex size-8 items-center justify-center rounded-full border border-dashed border-border text-muted-foreground" aria-hidden="true">?</span>}
                <span className="flex-1">
                  <span className="block font-semibold">{p.mode === "especes" ? "Visa" : "Signature"} {qualites[qualite]}</span>
                  <span className="block text-xs text-muted-foreground">{signature ? `${signature.nom}, le ${dateFr(signature.date)}` : "En attente"}</span>
                </span>
                {signature ? <Badge variant="success">Signé</Badge> : <Badge variant="warning">À signer</Badge>}
              </li>
            );
          })}
        </ul>
      </CardContent>
    </Card>
    <FicheDepenses req={req} />
    </>
  );
}

// Fiche de suivi et de justification des dépenses (CDC trésorerie §8.5) : ouverte après le paiement
function FicheDepenses({ req }) {
  const navigate = useNavigate();
  const [erreur, setErreur] = useState("");
  const [envoi, setEnvoi] = useState(false);

  const ouvrir = () => {
    setErreur("");
    setEnvoi(true);
    api.post(`decaissements/requisitions/${req.id}/fiche/`)
      .then(({ data }) => navigate(`/finances/justifications/${data.id}`))
      .catch((err) => { setErreur(messageErreur(err)); setEnvoi(false); });
  };

  return (
    <Card>
      <CardHeader>
        <CardTitle>Fiche de suivi des dépenses</CardTitle>
        <CardDescription>Le bénéficiaire y justifie ses dépenses, demande un complément et déclare le retour du reliquat.</CardDescription>
      </CardHeader>
      <CardContent className="grid gap-3">
        {req.fiche ? (
          <div className="flex flex-wrap items-center gap-3">
            <Badge variant="primary">{req.fiche.reference}</Badge>
            <span className="text-sm text-muted-foreground">{req.fiche.statut_libelle}</span>
            <Button size="sm" onClick={() => navigate(`/finances/justifications/${req.fiche.id}`)}>
              <ClipboardCheck aria-hidden="true" /> Ouvrir la fiche
            </Button>
          </div>
        ) : (
          <div className="grid gap-2">
            <p className="text-sm text-muted-foreground">Le paiement est exécuté : ouvrez la fiche pour justifier les dépenses.</p>
            <Button size="sm" disabled={envoi} onClick={ouvrir} className="justify-self-start">
              <ClipboardCheck aria-hidden="true" /> Ouvrir la fiche de dépenses
            </Button>
          </div>
        )}
        {erreur && <p role="alert" className="text-sm font-semibold text-destructive">{erreur}</p>}
      </CardContent>
    </Card>
  );
}

function Alerte({ variant, className, children }) {
  const styles = {
    warning: "border-warning/30 bg-warning-soft text-warning",
    destructive: "border-destructive/30 bg-destructive-soft text-destructive",
  };
  return <div role={variant === "destructive" ? "alert" : "status"} className={cn("mb-4 rounded-md border px-4 py-3 text-sm", styles[variant], className)}>{children}</div>;
}
