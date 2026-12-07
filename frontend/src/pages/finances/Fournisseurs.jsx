import { useState } from "react";
import { Ban, Plus, RotateCcw } from "lucide-react";
import api from "../../services/api";
import { Badge } from "../../components/ui/Badge";
import { Button } from "../../components/ui/Button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "../../components/ui/Card";
import { Input, Label } from "../../components/ui/Input";
import { Etat } from "../conductor/ui";
import { pluriel, useDonnees } from "../conductor/outils";
import { messageErreur } from "./outils";

const VIDE = { nom: "", rccm: "", ncc: "", telephone: "", email: "" };

// Fichier fournisseurs (M18-04) : identité légale et liste noire, consultés à chaque mise en concurrence
export default function Fournisseurs() {
  const fournisseurs = useDonnees("decaissements/fournisseurs/");
  const [nouveau, setNouveau] = useState(VIDE);
  const [erreur, setErreur] = useState("");

  const enregistrer = (requete) => {
    setErreur("");
    return requete.then(() => fournisseurs.recharger()).catch((err) => setErreur(messageErreur(err)));
  };

  const ajouter = (e) => {
    e.preventDefault();
    enregistrer(api.post("decaissements/fournisseurs/", nouveau)).then(() => setNouveau(VIDE));
  };

  const basculer = (f) => {
    const motif = f.liste_noire ? "" : window.prompt(`Motif de la mise sur liste noire de ${f.nom} :`);
    if (!f.liste_noire && !motif?.trim()) return;
    enregistrer(api.patch(`decaissements/fournisseurs/${f.id}/`, { liste_noire: !f.liste_noire, motif: motif || "" }));
  };

  const champ = (cle, libelle, autres = {}) => (
    <div>
      <Label htmlFor={`f-${cle}`}>{libelle}</Label>
      <Input id={`f-${cle}`} value={nouveau[cle]} onChange={(e) => setNouveau({ ...nouveau, [cle]: e.target.value })} {...autres} />
    </div>
  );

  return (
    <div className="mx-auto max-w-6xl">
      <div className="mb-5">
        <h1 className="text-[24px] font-semibold leading-tight tracking-[-0.015em]">Fournisseurs</h1>
        <p className="mt-1 text-sm text-muted-foreground">Les entreprises consultées lors des mises en concurrence. Un fournisseur sur liste noire ne peut plus être retenu.</p>
      </div>

      {erreur && <p role="alert" className="mb-4 rounded-md border border-destructive/30 bg-destructive-soft px-4 py-3 text-sm text-destructive">{erreur}</p>}

      <div className="grid gap-5 2xl:grid-cols-[minmax(0,1fr)_340px]">
        <Card>
          <CardContent className="p-0">
            <Etat ressource={fournisseurs}>
              {(liste) => (liste.length === 0 ? (
                <p className="px-6 py-12 text-center text-sm text-muted-foreground">Aucun fournisseur pour l'instant. Ajoutez le premier avec le formulaire.</p>
              ) : (
                <div className="overflow-x-auto">
                  <table className="w-full text-sm">
                    <thead>
                      <tr className="border-b border-border text-left text-xs uppercase tracking-wide text-muted-foreground">
                        {["Fournisseur", "RCCM", "N° contribuable", "Contact", ""].map((c, i) => <th key={i} className="whitespace-nowrap px-4 py-3 font-semibold">{c}</th>)}
                      </tr>
                    </thead>
                    <tbody>
                      {liste.map((f) => (
                        <tr key={f.id} className="border-b border-border/70 last:border-0">
                          <td className="px-4 py-3">
                            <span className="font-semibold">{f.nom}</span>
                            {f.liste_noire && <><Badge variant="destructive" className="ml-2">Liste noire</Badge><span className="block text-xs text-muted-foreground">{f.motif}</span></>}
                          </td>
                          <td className="whitespace-nowrap px-4 py-3 text-muted-foreground">{f.rccm || "—"}</td>
                          <td className="whitespace-nowrap px-4 py-3 text-muted-foreground">{f.ncc || "—"}</td>
                          <td className="px-4 py-3 text-muted-foreground">{[f.telephone, f.email].filter(Boolean).join(" · ") || "—"}</td>
                          <td className="px-4 py-3 text-right">
                            <Button variant={f.liste_noire ? "outline" : "destructive-outline"} size="sm" onClick={() => basculer(f)}>
                              {f.liste_noire ? <><RotateCcw aria-hidden="true" /> Réhabiliter</> : <><Ban aria-hidden="true" /> Liste noire</>}
                            </Button>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                  <p className="px-4 py-3 text-xs text-muted-foreground">{pluriel(liste.length, "fournisseur")}</p>
                </div>
              ))}
            </Etat>
          </CardContent>
        </Card>

        <Card className="max-w-xl self-start 2xl:max-w-none">
          <CardHeader><CardTitle>Nouveau fournisseur</CardTitle><CardDescription>Le RCCM et le numéro de compte contribuable servent aux contrôles de conformité.</CardDescription></CardHeader>
          <CardContent>
            <form onSubmit={ajouter} className="grid gap-3">
              {champ("nom", "Raison sociale", { required: true, maxLength: 200 })}
              {champ("rccm", "RCCM")}
              {champ("ncc", "N° de compte contribuable")}
              {champ("telephone", "Téléphone", { type: "tel" })}
              {champ("email", "E-mail", { type: "email" })}
              <Button type="submit"><Plus aria-hidden="true" /> Ajouter</Button>
            </form>
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
