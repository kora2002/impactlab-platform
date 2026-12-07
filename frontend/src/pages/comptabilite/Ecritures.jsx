import { useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { Plus, Wand2 } from "lucide-react";
import api from "../../services/api";
import { useAuth } from "../../contexts/useAuth";
import { Badge } from "../../components/ui/Badge";
import { Button } from "../../components/ui/Button";
import { Card, CardContent } from "../../components/ui/Card";
import { Select } from "../../components/ui/Input";
import { Onglets } from "../../components/ui/Onglets";
import Pagination from "../../components/ui/Pagination";
import useListePaginee, { TAILLE_PAGE } from "../../hooks/useListePaginee";
import { Etat } from "../conductor/ui";
import { pluriel, useDonnees } from "../conductor/outils";
import { fcfa } from "../planification/outils";
import { messageErreur } from "../finances/outils";

const ONGLETS = [["a_comptabiliser", "À comptabiliser"], ["brouillard", "Brouillards"], ["validee", "Validées"], ["toutes", "Toutes"]];
const SOURCES = { facture: "Facture", paiement: "Paiement", encaissement: "Encaissement", avance: "Avance de mission", regularisation: "Régularisation de mission" };

// Journal des écritures : les brouillards attendent la validation d'une autre personne habilitée
export default function Ecritures() {
  const navigate = useNavigate();
  const { utilisateur } = useAuth();
  const [params, setParams] = useSearchParams();
  const journal = params.get("journal") || "";
  const journaux = useDonnees("comptabilite/journaux/");
  const aFaire = useDonnees("comptabilite/a-comptabiliser/");

  // Les compteurs des onglets viennent du total renvoyé par l'API (une ligne suffit à l'obtenir)
  const filtreJournal = journal ? { journal } : {};
  const toutes = useListePaginee("comptabilite/ecritures/", { params: filtreJournal, taille: 1 });
  const brouillards = useListePaginee("comptabilite/ecritures/", { params: { ...filtreJournal, statut: "brouillard" }, taille: 1 });
  const validees = useListePaginee("comptabilite/ecritures/", { params: { ...filtreJournal, statut: "validee" }, taille: 1 });
  const comptes = { a_comptabiliser: (aFaire.data || []).length, brouillard: brouillards.total, validee: validees.total, toutes: toutes.total };
  const actif = params.get("onglet") || (comptes.a_comptabiliser ? "a_comptabiliser" : comptes.brouillard ? "brouillard" : "validee");

  // Une seule page d'écritures à la fois, filtrée par statut côté serveur
  const ressource = useListePaginee("comptabilite/ecritures/", {
    params: actif === "toutes" ? filtreJournal : { ...filtreJournal, statut: actif },
  });
  const changer = (cle, valeur) => {
    setParams((p) => { const n = new URLSearchParams(p); if (valeur) n.set(cle, valeur); else n.delete(cle); return n; });
    ressource.setPage(1);
  };

  return (
    <div className="mx-auto max-w-6xl">
      <div className="mb-5 flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-[24px] font-semibold leading-tight tracking-[-0.015em]">Écritures comptables</h1>
          <p className="mt-1 text-sm text-muted-foreground">Comptabilité générale SYCEBNL. Une écriture validée ne se modifie plus : elle se corrige par contrepassation.</p>
        </div>
        {utilisateur?.role === "finances" && (
          <Button onClick={() => navigate("/comptabilite/ecritures/nouvelle")}><Plus aria-hidden="true" /> Nouvelle écriture</Button>
        )}
      </div>

      <Card>
        <div className="flex flex-wrap items-end justify-between gap-3 px-4 pt-3">
          <div className="min-w-0 flex-1">
            <Onglets label="Statut des écritures" actif={actif} onChange={(id) => changer("onglet", id)}
              onglets={ONGLETS.map(([id, libelle]) => ({ id, libelle, compte: comptes[id] }))} />
          </div>
          <Select aria-label="Journal" value={journal} onChange={(e) => changer("journal", e.target.value)} className="mb-2 h-9 w-full sm:w-56">
            <option value="">Tous les journaux</option>
            {(journaux.data || []).map((j) => <option key={j.id} value={j.id}>{j.code} · {j.libelle}</option>)}
          </Select>
        </div>
        <CardContent className="p-0">
          {actif === "a_comptabiliser" ? <AComptabiliser ressource={aFaire} peutGenerer={utilisateur?.role === "finances"} /> : (
          <Etat ressource={{ chargement: ressource.chargement, erreur: ressource.erreur, data: ressource.lignes, recharger: ressource.recharger }}>
            {() => {
              const visibles = ressource.lignes;
              return visibles.length === 0 ? (
                <p className="px-6 py-14 text-center text-sm text-muted-foreground">
                  {actif === "brouillard" ? "Aucun brouillard en attente de validation." : "Aucune écriture pour l'instant."}
                </p>
              ) : (
                <div className="overflow-x-auto">
                  <table className="w-full text-sm">
                    <thead>
                      <tr className="border-b border-border text-left text-xs uppercase tracking-wide text-muted-foreground">
                        {["N°", "Date", "Journal", "Pièce", "Libellé", "Saisie par"].map((c) => <th key={c} className="whitespace-nowrap px-4 py-3 font-semibold">{c}</th>)}
                        <th className="whitespace-nowrap px-4 py-3 text-right font-semibold">Montant (FCFA)</th>
                      </tr>
                    </thead>
                    <tbody>
                      {visibles.map((e) => (
                        <tr key={e.id} className="border-b border-border/70 last:border-0">
                          <td className="whitespace-nowrap px-4 py-3">
                            <Link to={`/comptabilite/ecritures/${e.id}`} className="font-semibold text-primary underline-offset-2 hover:underline">
                              {e.numero || `Brouillard ${e.id}`}
                            </Link>
                            {e.origine_numero && <Badge variant="warning" className="ml-2">Contrepassation</Badge>}
                            {e.contrepassee_par && <Badge className="ml-2">Contrepassée</Badge>}
                          </td>
                          <td className="whitespace-nowrap px-4 py-3">{new Date(e.date).toLocaleDateString("fr-FR")}</td>
                          <td className="px-4 py-3">{e.journal_code}</td>
                          <td className="whitespace-nowrap px-4 py-3">{e.piece}</td>
                          <td className="max-w-80 truncate px-4 py-3" title={e.libelle}>{e.libelle}</td>
                          <td className="whitespace-nowrap px-4 py-3 text-muted-foreground">{e.auteur_nom}</td>
                          <td className="whitespace-nowrap px-4 py-3 text-right font-semibold tabular-nums">{fcfa(e.total)}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                  <p className="px-4 py-3 text-xs text-muted-foreground">{pluriel(ressource.total, "écriture")}</p>
                  <Pagination
                    page={ressource.page}
                    pages={ressource.pages}
                    total={ressource.total}
                    taille={TAILLE_PAGE}
                    libelle="écriture"
                    onChange={ressource.setPage}
                  />
                </div>
              );
            }}
          </Etat>
          )}
        </CardContent>
      </Card>
    </div>
  );
}

// File des opérations validées sans écriture : chaque génération produit un brouillard qu'une autre personne valide
function AComptabiliser({ ressource, peutGenerer }) {
  const navigate = useNavigate();
  const [erreur, setErreur] = useState("");
  const [encours, setEncours] = useState("");
  const generer = (o) => {
    setErreur("");
    setEncours(`${o.type}-${o.id}`);
    api.post("comptabilite/a-comptabiliser/", { type: o.type, id: o.id })
      .then((res) => navigate(`/comptabilite/ecritures/${res.data.id}`))
      .catch((err) => { setErreur(messageErreur(err)); setEncours(""); });
  };
  return (
    <Etat ressource={ressource}>
      {(liste) => (
        <>
          {erreur && <p role="alert" className="mx-4 mt-3 rounded-md border border-destructive/30 bg-destructive-soft px-4 py-3 text-sm text-destructive">{erreur}</p>}
          {liste.length === 0 ? (
            <p className="px-6 py-14 text-center text-sm text-muted-foreground">Toutes les factures, paiements, encaissements et missions sont comptabilisés.</p>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead>
                  <tr className="border-b border-border text-left text-xs uppercase tracking-wide text-muted-foreground">
                    {["Opération", "Référence", "Date", "Détail"].map((c) => <th key={c} className="whitespace-nowrap px-4 py-3 font-semibold">{c}</th>)}
                    <th className="whitespace-nowrap px-4 py-3 text-right font-semibold">Montant (FCFA)</th><th className="px-4 py-3" />
                  </tr>
                </thead>
                <tbody>
                  {liste.map((o) => (
                    <tr key={`${o.type}-${o.id}`} className="border-b border-border/70 last:border-0">
                      <td className="whitespace-nowrap px-4 py-3 font-semibold">{SOURCES[o.type]}</td>
                      <td className="whitespace-nowrap px-4 py-3">
                        {o.requisition ? <Link to={`/finances/requisitions/${o.requisition}`} className="text-primary hover:underline">{o.reference}</Link> : o.reference}
                      </td>
                      <td className="whitespace-nowrap px-4 py-3">{new Date(o.date).toLocaleDateString("fr-FR")}</td>
                      <td className="max-w-80 truncate px-4 py-3" title={o.libelle}>{o.libelle}</td>
                      <td className="whitespace-nowrap px-4 py-3 text-right font-semibold tabular-nums">{fcfa(o.montant)}</td>
                      <td className="whitespace-nowrap px-4 py-3 text-right">
                        {peutGenerer && (
                          <Button size="sm" variant="outline" disabled={encours === `${o.type}-${o.id}`} onClick={() => generer(o)}>
                            <Wand2 aria-hidden="true" /> Générer l'écriture
                          </Button>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
              <p className="px-4 py-3 text-xs text-muted-foreground">L'écriture est proposée selon les schémas comptables du RAF, en brouillard : contrôlez-la avant validation.</p>
            </div>
          )}
        </>
      )}
    </Etat>
  );
}
