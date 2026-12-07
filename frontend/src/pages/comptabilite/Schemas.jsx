import { useState } from "react";
import { Save } from "lucide-react";
import api from "../../services/api";
import { useAuth } from "../../contexts/useAuth";
import { Badge } from "../../components/ui/Badge";
import { Button } from "../../components/ui/Button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "../../components/ui/Card";
import { Input, Select } from "../../components/ui/Input";
import { Etat } from "../conductor/ui";
import { useDonnees } from "../conductor/outils";
import { messageErreur } from "../finances/outils";

const numero = (texte) => (texte || "").trim().split(/\s/)[0];

// Matrice de correspondance (CDC §10.3, §40) : le RAF choisit chaque compte ; le logiciel n'en propose aucun
export default function Schemas() {
  const { utilisateur } = useAuth();
  const raf = utilisateur?.role === "finances";
  const schemas = useDonnees("comptabilite/schemas/");
  const lignes = useDonnees("comptabilite/comptes-lignes/");
  const journaux = useDonnees("comptabilite/journaux/");
  const comptes = useDonnees("comptabilite/comptes/", { imputable: 1 });
  const parNumero = Object.fromEntries((comptes.data || []).map((c) => [c.numero, c]));
  const [message, setMessage] = useState({ texte: "", erreur: false });

  const envoyer = (requete, succes, ressource) => {
    setMessage({ texte: "", erreur: false });
    requete.then(() => { setMessage({ texte: succes, erreur: false }); ressource.recharger(); })
      .catch((err) => setMessage({ texte: messageErreur(err), erreur: true }));
  };

  return (
    <div className="mx-auto max-w-6xl">
      <div className="mb-5">
        <h1 className="text-[24px] font-semibold leading-tight tracking-[-0.015em]">Schémas comptables</h1>
        <p className="mt-1 text-sm text-muted-foreground">
          La correspondance entre chaque opération et les comptes SYCEBNL. Elle est fixée et validée par le RAF : tant qu'un schéma manque, l'écriture correspondante n'est pas générée.
        </p>
      </div>
      {message.texte && (
        <p role={message.erreur ? "alert" : "status"} className={`mb-4 rounded-md border px-4 py-3 text-sm ${message.erreur ? "border-destructive/30 bg-destructive-soft text-destructive" : "border-success/30 bg-success-soft text-success"}`}>
          {message.texte}
        </p>
      )}
      <datalist id="comptes-schemas">
        {(comptes.data || []).map((c) => <option key={c.id} value={`${c.numero} ${c.intitule}`} />)}
      </datalist>

      <Card className="mb-5">
        <CardHeader><CardTitle>Opérations</CardTitle><CardDescription>Un compte grisé vient de l'opération elle-même (ligne budgétaire ou compte de trésorerie).</CardDescription></CardHeader>
        <CardContent className="p-0">
          <Etat ressource={schemas}>
            {(liste) => (
              <div className="overflow-x-auto">
                <table className="w-full min-w-[820px] text-sm">
                  <thead>
                    <tr className="border-y border-border text-left text-xs uppercase tracking-wide text-muted-foreground">
                      {["Opération", "Journal", "Compte débité", "Compte crédité", ""].map((c, i) => <th key={i} className="px-4 py-2.5 font-semibold">{c}</th>)}
                    </tr>
                  </thead>
                  <tbody>
                    {liste.map((s) => (
                      <LigneSchema key={s.evenement + (s.modifie_le || "")} schema={s} raf={raf} journaux={journaux.data || []} parNumero={parNumero}
                        onEnregistrer={(corps) => envoyer(api.put("comptabilite/schemas/", corps), `Schéma « ${s.evenement_libelle} » enregistré.`, schemas)} />
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </Etat>
        </CardContent>
      </Card>

      <Card>
        <CardHeader><CardTitle>Compte de charge de chaque ligne budgétaire</CardTitle><CardDescription>Les factures et les frais de mission imputés sur la ligne sont débités sur ce compte de la classe 6, puis ventilés par projet.</CardDescription></CardHeader>
        <CardContent className="p-0">
          <Etat ressource={lignes}>
            {(liste) => liste.length === 0 ? <p className="px-6 py-10 text-center text-sm text-muted-foreground">Aucune ligne budgétaire pour l'instant.</p> : (
              <div className="overflow-x-auto">
                <table className="w-full min-w-[640px] text-sm">
                  <thead>
                    <tr className="border-y border-border text-left text-xs uppercase tracking-wide text-muted-foreground">
                      {["Projet", "Ligne budgétaire", "Compte de charge", ""].map((c, i) => <th key={i} className="px-4 py-2.5 font-semibold">{c}</th>)}
                    </tr>
                  </thead>
                  <tbody>
                    {liste.map((l) => (
                      <LigneCompte key={`${l.ligne}-${l.compte}`} ligne={l} raf={raf} parNumero={parNumero}
                        onEnregistrer={(compte) => envoyer(api.put("comptabilite/comptes-lignes/", { ligne: l.ligne, compte }), `Compte de la ligne ${l.code} enregistré.`, lignes)} />
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </Etat>
        </CardContent>
      </Card>
    </div>
  );
}

function ChampCompte({ valeur, onChange, parNumero, libelle, desactive }) {
  const trouve = parNumero[numero(valeur)];
  return (
    <div>
      <Input list="comptes-schemas" aria-label={libelle} disabled={desactive} value={valeur} onChange={(e) => onChange(e.target.value)}
        onBlur={() => trouve && onChange(trouve.numero)} placeholder={desactive ? "Selon l'opération" : "Numéro ou intitulé"} className="h-9" />
      <span className={`mt-0.5 block truncate text-xs ${!valeur || trouve ? "text-muted-foreground" : "text-destructive"}`}>
        {trouve ? trouve.intitule : valeur ? "Compte inconnu ou non imputable" : ""}
      </span>
    </div>
  );
}

function LigneSchema({ schema: s, raf, journaux, parNumero, onEnregistrer }) {
  const [journal, setJournal] = useState(s.journal || "");
  const [debit, setDebit] = useState(s.compte_debit_numero || "");
  const [credit, setCredit] = useState(s.compte_credit_numero || "");
  const id = (texte) => parNumero[numero(texte)]?.id || null;
  return (
    <tr className="border-b border-border/70 align-top">
      <td className="px-4 py-3">
        <span className="font-semibold">{s.evenement_libelle}</span>
        {s.id ? <Badge variant="success" className="ml-2">Paramétré</Badge> : <Badge variant="warning" className="ml-2">À paramétrer</Badge>}
        <span className="block text-xs text-muted-foreground">{s.aide}</span>
        {s.modifie_par_nom && <span className="block text-xs text-muted-foreground">Modifié par {s.modifie_par_nom} le {new Date(s.modifie_le).toLocaleDateString("fr-FR")}</span>}
      </td>
      <td className="px-4 py-3">
        <Select aria-label={`Journal : ${s.evenement_libelle}`} disabled={!raf} value={journal} onChange={(e) => setJournal(e.target.value)} className="h-9">
          <option value="">Choisir…</option>
          {journaux.map((j) => <option key={j.id} value={j.id}>{j.code}</option>)}
        </Select>
      </td>
      <td className="px-4 py-3"><ChampCompte valeur={debit} onChange={setDebit} parNumero={parNumero} libelle={`Compte débité : ${s.evenement_libelle}`} desactive={!raf || !s.debit} /></td>
      <td className="px-4 py-3"><ChampCompte valeur={credit} onChange={setCredit} parNumero={parNumero} libelle={`Compte crédité : ${s.evenement_libelle}`} desactive={!raf || !s.credit} /></td>
      <td className="px-4 py-3 text-right">
        {raf && (
          <Button size="sm" variant="outline" onClick={() => onEnregistrer({ evenement: s.evenement, journal, compte_debit: s.debit ? id(debit) : null, compte_credit: s.credit ? id(credit) : null })}>
            <Save aria-hidden="true" /> Enregistrer
          </Button>
        )}
      </td>
    </tr>
  );
}

function LigneCompte({ ligne: l, raf, parNumero, onEnregistrer }) {
  const [compte, setCompte] = useState(l.compte || "");
  return (
    <tr className="border-b border-border/70 align-top">
      <td className="whitespace-nowrap px-4 py-3 text-muted-foreground">{l.projet}</td>
      <td className="px-4 py-3"><span className="font-semibold">{l.code}</span> {l.libelle}</td>
      <td className="px-4 py-3"><ChampCompte valeur={compte} onChange={setCompte} parNumero={parNumero} libelle={`Compte de charge de la ligne ${l.code}`} desactive={!raf} /></td>
      <td className="px-4 py-3 text-right">
        {raf && <Button size="sm" variant="outline" onClick={() => onEnregistrer(numero(compte))}><Save aria-hidden="true" /> Enregistrer</Button>}
      </td>
    </tr>
  );
}
