import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { Search } from "lucide-react";
import api from "../../services/api";
import Fenetre from "../ui/Fenetre";

// Recherche globale : Ctrl K (ou Cmd K) depuis n'importe quelle page ; le serveur ne renvoie que ce que le profil peut ouvrir
export default function Recherche() {
  const [ouvert, setOuvert] = useState(false);

  useEffect(() => {
    const raccourci = (e) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        setOuvert(true);
      }
    };
    document.addEventListener("keydown", raccourci);
    return () => document.removeEventListener("keydown", raccourci);
  }, []);

  return (
    <>
      <button type="button" onClick={() => setOuvert(true)} aria-keyshortcuts="Control+K"
        className="inline-flex h-8 items-center gap-2 rounded-lg border border-border bg-card px-2.5 text-[13px] text-muted-foreground shadow-[0_1px_2px_rgba(0,0,0,0.05)] hover:bg-muted hover:text-foreground sm:w-60">
        <Search className="size-4" aria-hidden="true" />
        <span className="hidden flex-1 text-left sm:inline">Rechercher…</span>
        <kbd className="hidden rounded border border-border bg-muted px-1.5 text-[11px] font-semibold sm:inline">Ctrl K</kbd>
        <span className="sr-only sm:hidden">Rechercher</span>
      </button>
      {ouvert && <Palette onFermer={() => setOuvert(false)} />}
    </>
  );
}

function Palette({ onFermer }) {
  const navigate = useNavigate();
  const [terme, setTerme] = useState("");
  const [etat, setEtat] = useState({ pour: "", resultats: [], erreur: false });
  const q = terme.trim();

  useEffect(() => {
    if (q.length < 2) return undefined;
    // Attendre que la frappe se calme avant d'interroger le serveur
    const minuterie = setTimeout(() => {
      api.get("dashboard/recherche/", { params: { q } })
        .then((res) => setEtat({ pour: q, resultats: res.data, erreur: false }))
        .catch(() => setEtat({ pour: q, resultats: [], erreur: true }));
    }, 250);
    return () => clearTimeout(minuterie);
  }, [q]);

  const aJour = q.length >= 2 && etat.pour === q;
  const groupes = etat.resultats.reduce((acc, r) => ({ ...acc, [r.type]: [...(acc[r.type] || []), r] }), {});
  const ouvrir = (lien) => { onFermer(); navigate(lien); };

  return (
    <Fenetre titre="Rechercher" onFermer={onFermer} largeur="560px">
      <label className="relative block">
        <span className="sr-only">Rechercher une réquisition, un bénéficiaire, un projet ou un fournisseur</span>
        <Search className="pointer-events-none absolute left-3 top-1/2 size-4 -translate-y-1/2 text-muted-foreground" aria-hidden="true" />
        <input type="search" data-autofocus value={terme} onChange={(e) => setTerme(e.target.value)}
          onKeyDown={(e) => { if (e.key === "Enter" && aJour && etat.resultats[0]) ouvrir(etat.resultats[0].lien); }}
          placeholder="Réquisition, bénéficiaire, projet, fournisseur"
          className="h-11 w-full rounded-md border border-input bg-card pl-9 pr-3 text-base" />
      </label>

      <div className="mt-3 max-h-[55vh] overflow-y-auto" aria-live="polite">
        {q.length < 2 ? (
          <p className="px-1 py-6 text-center text-sm text-muted-foreground">Tapez au moins deux lettres. Entrée ouvre le premier résultat.</p>
        ) : !aJour ? (
          <p className="px-1 py-6 text-center text-sm text-muted-foreground">Recherche…</p>
        ) : etat.erreur ? (
          <p className="px-1 py-6 text-center text-sm text-destructive">La recherche n'a pas abouti. Vérifiez votre connexion, puis réessayez.</p>
        ) : etat.resultats.length === 0 ? (
          <p className="px-1 py-6 text-center text-sm text-muted-foreground">Aucun résultat pour « {q} ».</p>
        ) : Object.entries(groupes).map(([type, liste]) => (
          <section key={type} className="mb-2">
            <h3 className="px-2 py-1 text-xs font-semibold uppercase tracking-wide text-muted-foreground">{type}</h3>
            <ul className="list-none p-0">
              {liste.map((r) => (
                <li key={r.lien + r.titre}>
                  <Link to={r.lien} onClick={onFermer} className="block rounded-md px-2 py-2 hover:bg-secondary focus-visible:bg-secondary">
                    <span className="block text-sm font-semibold text-foreground">{r.titre}</span>
                    {r.detail && <span className="block truncate text-xs text-muted-foreground">{r.detail}</span>}
                  </Link>
                </li>
              ))}
            </ul>
          </section>
        ))}
      </div>
    </Fenetre>
  );
}

