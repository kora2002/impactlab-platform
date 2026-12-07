import { useState } from "react";
import { KeyRound, UserCheck, UserPlus, UserX } from "lucide-react";
import api from "../../services/api";
import { useAuth } from "../../contexts/useAuth";
import { ROLES } from "../../components/layout/menu";
import { Badge } from "../../components/ui/Badge";
import { Button } from "../../components/ui/Button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "../../components/ui/Card";
import Fenetre from "../../components/ui/Fenetre";
import { Input, Label, Select } from "../../components/ui/Input";
import { Etat } from "../conductor/ui";
import { pluriel, useDonnees } from "../conductor/outils";
import { Initiales } from "../finances/Frise";
import { messageErreur } from "../finances/outils";

const VIDE = { first_name: "", last_name: "", username: "", email: "", telephone: "", role: "terrain", password: "" };
const AIDE_MDP = "Au moins 8 caractères, pas uniquement des chiffres. Transmettez-le en main propre, jamais par un groupe de discussion.";
const nomDe = (m) => [m.first_name, m.last_name].filter(Boolean).join(" ") || m.username;

// Équipe (Direction) : qui a un compte, avec quel rôle. Pas de suppression : un départ se désactive et reste dans l'historique.
export default function Equipe() {
  const { utilisateur } = useAuth();
  const membres = useDonnees("users/");
  const [nouveau, setNouveau] = useState(VIDE);
  const [erreur, setErreur] = useState("");
  const [succes, setSucces] = useState("");
  const [motDePassePour, setMotDePassePour] = useState(null);

  const enregistrer = (requete, message) => {
    setErreur("");
    setSucces("");
    return requete.then(() => { setSucces(message); membres.recharger(); return true; })
      .catch((err) => { setErreur(messageErreur(err)); return false; });
  };

  const ajouter = (e) => {
    e.preventDefault();
    enregistrer(api.post("users/creer/", nouveau), `Compte de ${nomDe(nouveau)} créé.`).then((ok) => ok && setNouveau(VIDE));
  };

  const changerRole = (m, role) => enregistrer(api.patch(`users/${m.id}/`, { role }), `${nomDe(m)} est maintenant ${ROLES[role]}.`);

  const basculer = (m) => {
    if (m.is_active && !window.confirm(`Désactiver le compte de ${nomDe(m)} ? Cette personne ne pourra plus se connecter ; son nom reste dans l'historique.`)) return;
    enregistrer(api.patch(`users/${m.id}/`, { is_active: !m.is_active }), `Compte de ${nomDe(m)} ${m.is_active ? "désactivé" : "réactivé"}.`);
  };

  const champ = (cle, libelle, autres = {}) => (
    <div>
      <Label htmlFor={`m-${cle}`}>{libelle}</Label>
      <Input id={`m-${cle}`} value={nouveau[cle]} onChange={(e) => setNouveau({ ...nouveau, [cle]: e.target.value })} {...autres} />
    </div>
  );

  return (
    <div className="mx-auto max-w-6xl">
      <div className="mb-5">
        <h1 className="text-[24px] font-semibold leading-tight tracking-[-0.015em]">Équipe</h1>
        <p className="mt-1 text-sm text-muted-foreground">Un compte personnel par membre : chaque étape d'une demande porte le nom de celui qui l'a faite. Le rôle décide de ce que chacun voit et valide.</p>
      </div>

      {erreur && <p role="alert" className="mb-4 rounded-md border border-destructive/30 bg-destructive-soft px-4 py-3 text-sm text-destructive">{erreur}</p>}
      {succes && <p role="status" className="mb-4 rounded-md border border-success/30 bg-success-soft px-4 py-3 text-sm text-success">{succes}</p>}

      <div className="grid gap-5 2xl:grid-cols-[minmax(0,1fr)_360px]">
        <Card>
          <CardContent className="p-0">
            <Etat ressource={membres}>
              {(liste) => (
                <div className="overflow-x-auto">
                  <table className="w-full text-sm">
                    <thead>
                      <tr className="border-b border-border text-left text-xs uppercase tracking-wide text-muted-foreground">
                        {["Membre", "Rôle", "Contact", ""].map((c, i) => <th key={i} className="whitespace-nowrap px-4 py-3 font-semibold">{c}</th>)}
                      </tr>
                    </thead>
                    <tbody>
                      {liste.map((m) => {
                        const moi = m.id === utilisateur?.id;
                        return (
                          <tr key={m.id} className={`border-b border-border/70 last:border-0 ${m.is_active ? "" : "bg-muted/50 text-muted-foreground"}`}>
                            <td className="px-4 py-3">
                              <span className="flex items-center gap-2.5">
                                <Initiales nom={nomDe(m)} className="size-8" />
                                <span className="min-w-0">
                                  <span className="block font-semibold text-foreground">
                                    {nomDe(m)}
                                    {moi && <Badge variant="primary" className="ml-2">Vous</Badge>}
                                    {!m.is_active && <Badge className="ml-2">Désactivé</Badge>}
                                  </span>
                                  <span className="block text-xs text-muted-foreground">Identifiant : {m.username}</span>
                                </span>
                              </span>
                            </td>
                            <td className="px-4 py-3">
                              <Select aria-label={`Rôle de ${nomDe(m)}`} value={m.role} disabled={moi || !m.is_active}
                                onChange={(e) => changerRole(m, e.target.value)} className="h-9 min-w-44">
                                {Object.entries(ROLES).map(([valeur, libelle]) => <option key={valeur} value={valeur}>{libelle}</option>)}
                              </Select>
                            </td>
                            <td className="px-4 py-3 text-muted-foreground">{[m.email, m.telephone].filter(Boolean).join(" · ") || "—"}</td>
                            <td className="whitespace-nowrap px-4 py-3 text-right">
                              <span className="inline-flex gap-2">
                                {m.is_active && (
                                  <Button variant="outline" size="sm" onClick={() => setMotDePassePour(m)}>
                                    <KeyRound aria-hidden="true" /> Mot de passe
                                  </Button>
                                )}
                                {!moi && (
                                  <Button variant={m.is_active ? "destructive-outline" : "outline"} size="sm" onClick={() => basculer(m)}>
                                    {m.is_active ? <><UserX aria-hidden="true" /> Désactiver</> : <><UserCheck aria-hidden="true" /> Réactiver</>}
                                  </Button>
                                )}
                              </span>
                            </td>
                          </tr>
                        );
                      })}
                    </tbody>
                  </table>
                  <p className="px-4 py-3 text-xs text-muted-foreground">
                    {pluriel(liste.filter((m) => m.is_active).length, "compte")} actif{liste.filter((m) => m.is_active).length > 1 ? "s" : ""}
                    {liste.some((m) => !m.is_active) && ` · ${pluriel(liste.filter((m) => !m.is_active).length, "désactivé")}`}
                  </p>
                </div>
              )}
            </Etat>
          </CardContent>
        </Card>

        <Card className="max-w-xl self-start 2xl:max-w-none">
          <CardHeader><CardTitle>Nouveau membre</CardTitle><CardDescription>Le membre se connecte avec son identifiant et le mot de passe provisoire.</CardDescription></CardHeader>
          <CardContent>
            <form onSubmit={ajouter} className="grid gap-3">
              <div className="grid gap-3 sm:grid-cols-2">
                {champ("first_name", "Prénom", { required: true, autoComplete: "off" })}
                {champ("last_name", "Nom", { required: true, autoComplete: "off" })}
              </div>
              {champ("username", "Identifiant de connexion", { required: true, maxLength: 150, autoComplete: "off", placeholder: "a.kone" })}
              <div>
                <Label htmlFor="m-role">Rôle</Label>
                <Select id="m-role" value={nouveau.role} onChange={(e) => setNouveau({ ...nouveau, role: e.target.value })}>
                  {Object.entries(ROLES).map(([valeur, libelle]) => <option key={valeur} value={valeur}>{libelle}</option>)}
                </Select>
              </div>
              {champ("email", "E-mail", { type: "email" })}
              {champ("telephone", "Téléphone", { type: "tel" })}
              <div>
                {/* shortcut: mot de passe fixé par la Direction ; un lien d'invitation par courriel demanderait un serveur d'envoi */}
                {champ("password", "Mot de passe provisoire", { required: true, minLength: 8, autoComplete: "new-password", "aria-describedby": "aide-mdp" })}
                <p id="aide-mdp" className="mt-1 text-xs text-muted-foreground">{AIDE_MDP}</p>
              </div>
              <Button type="submit"><UserPlus aria-hidden="true" /> Créer le compte</Button>
            </form>
          </CardContent>
        </Card>
      </div>

      {motDePassePour && (
        <NouveauMotDePasse membre={motDePassePour} onFermer={() => setMotDePassePour(null)}
          onValider={(password) => enregistrer(api.patch(`users/${motDePassePour.id}/`, { password }),
            `Nouveau mot de passe provisoire enregistré pour ${nomDe(motDePassePour)}.`).then((ok) => ok && setMotDePassePour(null))} />
      )}
    </div>
  );
}

function NouveauMotDePasse({ membre, onFermer, onValider }) {
  const [password, setPassword] = useState("");
  return (
    <Fenetre titre={`Mot de passe de ${nomDe(membre)}`} onFermer={onFermer} largeur="440px">
      <form onSubmit={(e) => { e.preventDefault(); onValider(password); }} className="grid gap-3">
        <p className="text-sm text-muted-foreground">À utiliser quand un membre a oublié son mot de passe. L'ancien ne fonctionnera plus.</p>
        <div>
          <Label htmlFor="mdp-provisoire">Nouveau mot de passe provisoire</Label>
          <Input id="mdp-provisoire" data-autofocus required minLength={8} autoComplete="new-password" value={password}
            onChange={(e) => setPassword(e.target.value)} aria-describedby="aide-mdp-2" />
          <p id="aide-mdp-2" className="mt-1 text-xs text-muted-foreground">{AIDE_MDP}</p>
        </div>
        <div className="flex justify-end gap-2">
          <Button type="button" variant="outline" onClick={onFermer}>Annuler</Button>
          <Button type="submit"><KeyRound aria-hidden="true" /> Enregistrer</Button>
        </div>
      </form>
    </Fenetre>
  );
}
