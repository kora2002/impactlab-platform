"""Tableaux de bord et reporting (M23). Chaque tableau reprend ce que les modules calculent déjà : rien n'est recalculé
ici, on additionne, on compte et on met en forme.

Un tableau : {code, titre, destinataires, lien, chiffres [{libelle, valeur, format}], alertes [texte], colonnes, lignes,
liens (lien de chaque ligne), filtres (ceux appliqués), note}. Formats : nombre, fcfa, pct (0 à 100), ratio, texte."""
import csv
import io
from calendar import monthrange
from collections import Counter
from datetime import date
from decimal import Decimal
from types import SimpleNamespace

from django.core.exceptions import ObjectDoesNotExist
from django.db.models import Sum
from django.utils.dateparse import parse_date
from openpyxl import Workbook
from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE

from apps.beneficiaires.models import Beneficiaire
from apps.comptabilite import operations
from apps.comptabilite.models import CompteTresorerie, Recette
from apps.comptabilite.regles import exercice_de
from apps.decaissements import regles as decaissements
from apps.decaissements.models import LigneBudgetaire, Paiement
from apps.dons.calculs import synthese as synthese_dons
from apps.entites.regles import entites_visibles, perimetre, projets_visibles, sous_entites
from apps.financements.models import Bailleur
from apps.gouvernance import regles as gouvernance_
from apps.gouvernance.models import Reunion
from apps.inclusion import calculs as inclusion_
from apps.inclusion.views import inscriptions_completes
from apps.inscriptions.models import Inscription
from apps.membres.calculs import appel, membres_complets
from apps.mesure_impact import calculs as impact_
from apps.mesure_impact.models import Enquete, Suivi, ValeurReference
from apps.mesure_impact.views import _avec_donnees
from apps.opportunites.calculs import pipeline, plan_en_vigueur
from apps.partenariats.calculs import alertes_convention
from apps.partenariats.models import Convention
from apps.personnel import calculs as personnel
from apps.personnel.models import Absence, Agent, FeuilleTemps
from apps.planification import calculs as planification
from apps.planification.models import PTBA
from apps.planification.views import plan_complet, ptba_complet
from apps.programmes.models import Cohorte
from apps.projets import calculs as projets_
from apps.projets.models import Travail
from apps.projets.views import projets_complets
from apps.propositions.models import Proposition
from apps.risques import calculs as risques_
from apps.risques.models import ActionTraitement, Incident, Recommandation
from apps.risques.views import risques_complets, seuils_en_vigueur
from apps.suivi_evaluation.calculs import etat_echeance
from apps.suivi_evaluation.models import Echeance

MOIS = ("janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre")
NIVEAUX_RISQUE = {"critique": "critique", "eleve": "élevé", "modere": "modéré", "faible": "faible"}
PARTS_INCLUSION = {"femmes": "part de femmes", "handicap": "part de personnes en situation de handicap",
                   "vulnerables": "part de personnes vulnérables", "jeunes": "part de jeunes"}


# ─── Mise en forme ────────────────────────────────────────────────────────────

def chiffre(libelle, valeur, format="nombre", note=""):
    return {"libelle": libelle, "valeur": valeur, "format": format, "note": note}


def tableau(chiffres=(), alertes=(), colonnes=(), lignes=(), liens=None, filtres=(), note="", **autres):
    return {"chiffres": list(chiffres), "alertes": list(alertes), "colonnes": list(colonnes), "lignes": list(lignes),
            "liens": liens or [], "filtres": list(filtres), "note": note, **autres}


def _jour(d):
    return f"{d:%d/%m/%Y}" if d else "—"


def _fcfa(n):
    return f"{round(n or 0):,} FCFA".replace(",", " ")


def _pc(fraction):
    """Fraction (0 à 1) → pourcentage arrondi au dixième."""
    return None if fraction is None else round(100 * fraction, 1)


# ─── Filtres (M23-01) ─────────────────────────────────────────────────────────

def _date(valeur, defaut):
    if not valeur:
        return defaut
    try:
        jour = parse_date(valeur)
    except ValueError:
        jour = None
    if jour is None:
        raise ValueError("Date attendue au format AAAA-MM-JJ.")
    if not 2000 <= jour.year <= 2100:  # au-delà, les calculs de dates (veille, année suivante) débordent
        raise ValueError("Date attendue entre l'an 2000 et l'an 2100.")
    return jour


def _choisi(requete, valeur, message):
    try:
        return requete.get(pk=int(valeur))
    except (ValueError, TypeError, ObjectDoesNotExist):
        raise ValueError(message)


def lire_filtres(compte, params, jour=None):
    """Période (du 1er janvier à aujourd'hui par défaut), entité du périmètre du compte, projet, bailleur. ValueError sinon.
    `par_entite` : le périmètre d'entité s'applique, parce qu'une entité est choisie ou que le compte est cloisonné (M22-04)."""
    jour = jour or date.today()
    du, au = _date(params.get("du"), date(jour.year, 1, 1)), _date(params.get("au"), jour)
    if du > au:
        raise ValueError("La date de début doit précéder la date de fin.")
    visibles = projets = projets_visibles(compte)
    cloisonne = perimetre(compte) is not None
    entite = projet = bailleur = None
    if params.get("entite"):
        entite = _choisi(entites_visibles(compte), params["entite"], "Entité inconnue ou hors de votre périmètre.")
        projets = projets.filter(entite__in=sous_entites(entite))
    dans_perimetre = projets
    if params.get("projet"):
        projet = _choisi(visibles, params["projet"], "Projet inconnu ou hors de votre périmètre.")
        if entite and not dans_perimetre.filter(pk=projet.pk).exists():
            raise ValueError(f"Le projet {projet.code} ne relève pas de l'entité {entite.nom} : choisissez l'un de ses projets "
                             f"ou retirez le filtre d'entité.")
        projets = projets.filter(pk=projet.pk)
    if params.get("bailleur"):
        bailleur = _choisi(Bailleur.objects.all(), params["bailleur"], "Bailleur inconnu.")
        projets = projets.filter(financements__bailleur=bailleur).distinct()
    return SimpleNamespace(compte=compte, jour=jour, du=du, au=au, entite=entite, projet=projet, bailleur=bailleur,
                           perimetre=dans_perimetre, projets=projets, par_entite=cloisonne or entite is not None,
                           tout=not cloisonne and not (entite or projet or bailleur))


# ─── Les dix tableaux du CDC ──────────────────────────────────────────────────

def gouvernance(F):
    t = gouvernance_.tableau_de_bord(min(F.au, F.jour))
    organes = t["organes"]
    alertes = [f"{o['nom']} : {o['reunions_tenues'] + o['reunions_a_venir']} réunion(s) tenue(s) ou prévue(s) "
               f"pour {o['reunions_attendues']} attendue(s) en {t['annee']}"
               for o in organes if o["reunions_tenues"] + o["reunions_a_venir"] < (o["reunions_attendues"] or 0)]
    alertes += [f"Mandat de {m['personne']} ({m['organe']}) : échéance le {_jour(m['date_fin'])} ({m['alerte'].lower()})"
                for m in t["mandats_a_echeance"]]
    alertes += [f"Mandat provisoire à ratifier : {m['personne']} ({m['organe']})" for m in t["mandats_a_ratifier"]]
    alertes += [f"Décision {a['resolution']} en retard : {a['libelle']} (échéance le {_jour(a['echeance'])})"
                for a in t["actions_en_retard"]]
    reunions = Reunion.objects.filter(date__range=(F.du, F.au)).select_related("organe").order_by("date")

    def quorum(r):
        if r.statut != Reunion.Statut.TENUE:
            return "—"
        return "Atteint" if gouvernance_.etat_presences(r)["quorum_atteint"] else "Non atteint"

    return tableau(
        [chiffre(f"Réunions tenues en {t['annee']}", sum(o["reunions_tenues"] for o in organes)),
         chiffre("Réunions attendues dans l'année", sum(o["reunions_attendues"] or 0 for o in organes)),
         chiffre("Réunions à venir", sum(o["reunions_a_venir"] for o in organes)),
         chiffre("Mandats à échéance", len(t["mandats_a_echeance"])),
         chiffre("Décisions en cours", t["actions_ouvertes"]),
         chiffre("Décisions en retard", len(t["actions_en_retard"]))],
        alertes, ["Date", "Organe", "Type", "Statut", "Quorum"],
        [[_jour(r.date), r.organe.code, r.get_type_display(), r.get_statut_display(), quorum(r)] for r in reunions],
        [f"/gouvernance/reunions/{r.id}" for r in reunions], ["période (calendrier)"],
        f"Conformité statutaire de l'année {t['annee']} ; calendrier des réunions de la période.")


def _niveaux(actions):
    return Counter(i["niveau_periode"] for a in actions for i in a["indicateurs"])


def strategie(F):
    plan = plan_en_vigueur()
    if plan is None:
        return tableau(alertes=["Aucun plan stratégique n'est saisi."])
    m = planification.mab(plan_complet(plan.pk))
    lignes = []
    for o in m["objectifs"]:
        for nom, noeud, actions in [(f"OS {o['numero']} — {o['libelle']}", o, [a for axe in o["axes"] for a in axe["actions"]])] + [
                (f"   Axe {axe['numero']} — {axe['libelle']}", axe, axe["actions"]) for axe in o["axes"]]:
            n, acquis = _niveaux(actions), noeud["cumul"]["financement_exterieur"] + noeud["cumul"]["fonds_propres"]
            lignes.append([nom, noeud["cumul"]["budget"], acquis, noeud["besoin"], _pc(noeud["taux_couverture"]),
                           n["vert"], n["orange"], n["rouge"]])
    actions = [a for o in m["objectifs"] for axe in o["axes"] for a in axe["actions"]]
    n, totaux = _niveaux(actions), m["totaux"]
    alertes = [f"{a['type']} : {a['action']}" + (f" ({a['detail']})" if a["detail"] else "") for a in m["anomalies"]]
    alertes += [f"Indicateur en retard : {i['libelle']} ({_pc(i['taux_periode'])} %)"
                for a in actions for i in a["indicateurs"] if i["niveau_periode"] == "rouge"]
    return tableau(
        [chiffre("Budget du plan", totaux["cumul"]["budget"], "fcfa"),
         chiffre("Financement acquis", totaux["cumul"]["financement_exterieur"] + totaux["cumul"]["fonds_propres"], "fcfa"),
         chiffre("Financement à mobiliser", totaux["besoin"], "fcfa"),
         chiffre("Taux de couverture", _pc(totaux["taux_couverture"]), "pct"),
         chiffre("Indicateurs atteints (80 % et plus)", n["vert"]), chiffre("Indicateurs à surveiller", n["orange"]),
         chiffre("Indicateurs en retard", n["rouge"]), chiffre("Indicateurs sans mesure", n[""])],
        alertes, ["Objectif stratégique et axe", "Budget (FCFA)", "Acquis (FCFA)", "À mobiliser (FCFA)", "Couverture (%)",
                  "Indicateurs atteints", "À surveiller", "En retard"], lignes,
        note=f"{plan.intitule}, sur toute la durée du plan. Exécution budgétaire par axe : à compléter, les dépenses ne sont pas "
             f"encore rattachées aux actions du plan.", lien=f"/planification/{plan.pk}")


def ptba(F):
    annee = F.au.year
    p = PTBA.objects.filter(annee=annee).order_by("-id").first()
    if p is None:
        return tableau(alertes=[f"Aucun PTBA pour {annee}."], filtres=["période (année)"])
    t = planification.ptba(ptba_complet(p.pk))
    m = planification.mab(plan_complet(p.plan_id))
    indicateurs = {a["id"]: a["indicateurs"] for o in m["objectifs"] for axe in o["axes"] for a in axe["actions"]}
    # Exécution physique d'une action : avancement des projets du périmètre qui lui sont rattachés (M08-11)
    avancements = {}
    for projet in projets_complets().filter(pk__in=F.perimetre.values("pk"), actions__isnull=False).distinct():
        avancement = projets_.execution(projet, F.jour)["avancement"]
        for action in projet.actions.all():
            if avancement is not None:
                avancements.setdefault(action.id, []).append(avancement)

    def resultats(action_id):
        avec_cible = [i for i in indicateurs.get(action_id, []) if i["cibles"].get(annee) is not None]
        return sum(i["niveaux"].get(annee) == "vert" for i in avec_cible), len(avec_cible)

    lignes, atteints, cibles = [], 0, 0
    for o in t["objectifs"]:
        for axe in o["axes"]:
            for l in axe["lignes"]:
                faits = avancements.get(l["action_id"])
                vert, nombre = resultats(l["action_id"])
                atteints, cibles = atteints + vert, cibles + nombre
                lignes.append([l["action"], l["budget"], l["financement_exterieur"],
                               round(sum(faits) / len(faits)) if faits else None, f"{vert} / {nombre}",
                               ", ".join(MOIS[mois - 1][:4] for mois in sorted(l["mois"]))])
    return tableau(
        [chiffre("Budget du PTBA", t["totaux"]["budget"], "fcfa"),
         chiffre("Financement extérieur", t["totaux"]["financement_exterieur"], "fcfa"),
         chiffre("Personnel et fonctionnement", _pc(t["part_fonctionnement"]), "pct",
                 f"plafond {_pc(t['plafond_fonctionnement'])} %"),
         chiffre("Actions", len(lignes)), chiffre("Indicateurs atteints dans l'année", atteints, note=f"sur {cibles} avec une cible")],
        [" — ".join(filter(None, (a["type"], a["action"], a["detail"]))) for a in t["anomalies"]],
        ["Action", "Budget (FCFA)", "Financement extérieur (FCFA)", "Exécution physique (%)", "Indicateurs atteints", "Chronogramme"],
        lignes, filtres=["période (année)", "entité (exécution physique)"], lien=f"/planification/{p.plan_id}",
        note=f"PTBA {annee}, {p.get_statut_display().lower()}. Exécution financière par action : à compléter, les lignes "
             f"budgétaires des projets ne sont pas reliées aux actions du PTBA.")


def projet(F):
    projets = list(projets_complets().filter(pk__in=F.projets.values("pk")))
    lignes, liens, alertes, avancements = [], [], [], []
    for p in projets:
        e, f = projets_.execution(p, F.jour), projets_.finances(p, F.jour)
        if e["avancement"] is not None:
            avancements.append(e["avancement"])
        if F.bailleur:  # acquis et reçu : les seules conventions de ce bailleur
            ids = {c.id for c in p.financements.all() if c.bailleur_id == F.bailleur.pk}
            siennes = [c for c in f["conventions"] if c["id"] in ids]
            f["acquis"], f["recu"] = sum(c["montant"] for c in siennes), sum(c["recu"] for c in siennes)
        lignes.append([p.code, p.intitule, None if e["avancement"] is None else round(e["avancement"]), e["retards"],
                       p.budget, f["acquis"], f["recu"]])
        liens.append(f"/projets/{p.id}")
        if e["retards"]:
            alertes.append(f"{p.code} : {e['retards']} activité(s) en retard")
        alertes += [f"{p.code} : {a['type']} ({a['detail']})" for a in f["anomalies"]]
    echeances = list(Echeance.objects.filter(projet__in=projets, date_realisee__isnull=True, date_prevue__lte=F.au)
                     .select_related("projet"))
    alertes += [f"{e.projet.code} : {e.get_type_display()} prévue le {_jour(e.date_prevue)}, non réalisée"
                for e in echeances if etat_echeance(e, F.jour) == "en_retard"]
    decaisse = Paiement.objects.filter(requisition__projet__in=projets, date_execution__range=(F.du, F.au)).aggregate(
        t=Sum("montant"))["t"] or 0
    return tableau(
        [chiffre("Projets", len(projets)),
         chiffre("Avancement moyen", round(sum(avancements) / len(avancements), 1) if avancements else None, "pct"),
         chiffre("Activités en retard", sum(l[3] for l in lignes)),
         chiffre("Budget des projets", sum(l[4] for l in lignes), "fcfa"),
         chiffre("Financement acquis", sum(l[5] for l in lignes), "fcfa"),
         chiffre("Financement reçu", sum(l[6] for l in lignes), "fcfa"),
         chiffre("Décaissé sur la période", decaisse, "fcfa"),
         chiffre("Échéances de reporting à venir", sum(e.date_prevue >= F.jour for e in echeances),
                 note="d'ici la fin de la période")],
        alertes, ["Code", "Intitulé", "Avancement (%)", "Activités en retard", "Budget (FCFA)", "Acquis (FCFA)", "Reçu (FCFA)"],
        lignes, liens, ["période (décaissements, échéances)", "entité", "projet", "bailleur"])


def finances(F):
    lignes_budget = LigneBudgetaire.objects.select_related("projet")
    recettes = Recette.objects.prefetch_related("encaissements")
    if not F.tout:
        lignes_budget, recettes = lignes_budget.filter(projet__in=F.projets), recettes.filter(projet__in=F.projets)
    if F.bailleur:
        lignes_budget = lignes_budget.filter(convention__bailleur=F.bailleur)
    situations = [(l, decaissements.situation(l)) for l in lignes_budget]
    cles = ("prevu", "engage", "paye", "disponible")
    par_projet = {}
    for l, s in situations:
        ligne = par_projet.setdefault(l.projet_id, [l.projet.code, 0, 0, 0, 0])
        for rang, cle in enumerate(cles, 1):
            ligne[rang] += s[cle]
    creances = [operations.situation_recette(r) for r in recettes]
    en_retard = [c for c in creances if c["etat"] == "en_retard"]
    caisse = decaissements.solde_caisse()
    cotisations, dons = appel(F.au.year, membres_complets(), F.jour), synthese_dons(F.au.year)
    alertes = decaissements.alertes_caisse(caisse)
    alertes += [f"Ligne {l.code} du projet {l.projet.code} dépassée de {_fcfa(-s['disponible'])}"
                for l, s in situations if s["disponible"] < 0]
    if en_retard:
        alertes.append(f"{len(en_retard)} recette(s) en retard : {_fcfa(sum(c['reste'] for c in en_retard))} à encaisser")
    if dons["a_verifier"]:
        alertes.append(f"{dons['a_verifier']} don(s) à vérifier par la Direction")
    return tableau(
        [chiffre("Trésorerie (solde comptable)", sum(operations.solde(c)["valide"] for c in CompteTresorerie.objects.filter(actif=True)), "fcfa"),
         chiffre("Caisse", caisse, "fcfa"),
         *[chiffre(libelle, sum(s[cle] for _, s in situations), "fcfa") for libelle, cle in
           (("Budget prévu", "prevu"), ("Engagements", "engage"), ("Payé", "paye"), ("Disponible", "disponible"))],
         chiffre("Créances à encaisser", sum(c["reste"] for c in creances), "fcfa"),
         chiffre(f"Cotisations encaissées en {F.au.year}", cotisations["paye"], "fcfa",
                 f"{_pc(cotisations['taux'])} % de l'appel" if cotisations["taux"] is not None else ""),
         chiffre(f"Dons financiers {F.au.year}", dons["financier"], "fcfa")],
        alertes, ["Projet", "Prévu (FCFA)", "Engagé (FCFA)", "Payé (FCFA)", "Disponible (FCFA)"], list(par_projet.values()),
        [f"/projets/{pk}" for pk in par_projet], ["entité", "projet", "bailleur", "période (année des cotisations et dons)"],
        "Trésorerie, caisse, cotisations et dons portent sur toute l'organisation.")


def rh(F):
    regl, mois = personnel.reglage(), F.au.replace(day=1)
    actifs = list(Agent.objects.filter(date_entree__lte=F.au).exclude(date_sortie__lte=F.au))
    couts = [(a, personnel.cout_mensuel(a, mois, regl)) for a in actifs]
    imputation = personnel.imputation(F.du.replace(day=1), mois, regl)
    lignes, a_part = imputation["lignes"], []
    if F.par_entite:
        # L'entité d'un agent n'est qu'un libellé libre : le hors projet ne se rattache à aucune entité. Il figure à part,
        # hors des totaux, et la part hors projet de l'entité n'est pas calculée plutôt que fausse.
        ids = set(F.perimetre.values_list("pk", flat=True))
        a_part = [["Hors projet (toute l'organisation)", l["heures"], l["cout"], l["agents"]] for l in lignes if l["projet"] is None]
        lignes = [l for l in lignes if l["projet"] in ids]
    projets = sum(l["cout"] for l in lignes if l["projet"])
    total = sum(l["cout"] for l in lignes)
    part_hors_projet = None if F.par_entite or not total else _pc((total - projets) / total)
    attente = Absence.objects.filter(statut=Absence.Statut.DEMANDEE).count()
    soumises = FeuilleTemps.objects.filter(statut=FeuilleTemps.Statut.SOUMISE).count()
    alertes = [f"Aucun contrat en cours pour {a} : masse salariale incomplète" for a, cout in couts if cout is None]
    if attente:
        alertes.append(f"{attente} demande(s) d'absence en attente de décision")
    if soumises:
        alertes.append(f"{soumises} feuille(s) de temps soumise(s) à valider")
    # shortcut: une absence qui déborde de la période compte pour tous ses jours ; proratiser si l'écart gêne
    absences = Absence.objects.filter(statut=Absence.Statut.VALIDEE, debut__lte=F.au, fin__gte=F.du).aggregate(t=Sum("jours"))["t"]
    return tableau(
        [chiffre("Effectif", len(actifs)), chiffre("Dont femmes", sum(a.sexe == Agent.Sexe.FEMME for a in actifs)),
         chiffre(f"Masse salariale de {MOIS[mois.month - 1]} {mois.year}", sum(c for _, c in couts if c is not None), "fcfa",
                 "charges patronales comprises"),
         chiffre("Jours d'absence validés", absences or 0, note="sur la période"),
         chiffre("Feuilles de temps du mois validées", FeuilleTemps.objects.filter(mois=mois, statut=FeuilleTemps.Statut.VALIDEE).count()),
         chiffre("Heures imputées", sum(l["heures"] for l in lignes)),
         chiffre("Coût imputé aux projets", projets, "fcfa"),
         chiffre("Part hors projet", part_hors_projet, "pct",
                 "non calculée par entité : le hors projet n'est rattaché à aucune entité" if F.par_entite else "")],
        alertes, ["Projet", "Heures", "Coût (FCFA)", "Agents"],
        [[l["code"] or "Hors projet", l["heures"], l["cout"], l["agents"]] for l in lignes] + a_part,
        filtres=["période", "entité (imputation)"],
        note="Effectifs, absences et masse salariale portent sur toute l'organisation."
             + (" Seule l'imputation suit l'entité ; le hors projet de toute l'organisation figure à part." if F.par_entite else ""))


def _une_par_personne(enquetes):
    """La dernière enquête répondue de chaque bénéficiaire (date de réponse, à défaut date prévue, puis vague), tous projets
    confondus : une personne suivie sur deux projets ne compte qu'une fois."""
    dernieres = {}
    for e in sorted(enquetes, key=lambda e: (e.date_reponse or e.date_prevue, e.vague, e.id)):
        dernieres[e.suivi.beneficiaire_id] = e
    return list(dernieres.values())


def _suivies(**filtres):
    """Enquêtes de suivi répondues (12, 24 ou 36 mois) du groupe suivi."""
    return list(Enquete.objects.filter(statut=Enquete.Statut.REPONDUE, vague__in=impact_.SUIVIES, suivi__groupe=Suivi.Groupe.SUIVI,
                                       **filtres).select_related("suivi"))


def impact(F):
    projets = _avec_donnees().filter(pk__in=F.perimetre.values("pk"))
    comparaison = impact_.comparaison(projets, impact_.reglage())
    lignes = comparaison["projets"]
    ensemble = (impact_.regrouper([{**l, "ensemble": "Ensemble"} for l in lignes], "ensemble") or [{}])[0]
    annee = F.au.year
    suivies = _suivies(suivi__projet__in=projets)
    repondues = [e for e in suivies if e.date_prevue.year == annee]
    effets = {vague: impact_.point(_une_par_personne([e for e in repondues if e.vague == vague])) for vague in (12, 24, 36)}
    personnes = Suivi.objects.filter(projet__in=projets, groupe=Suivi.Groupe.SUIVI).values("beneficiaire").distinct().count()
    a_relancer = sum(impact_.etat(e, F.jour) == "a_relancer"
                     for e in Enquete.objects.filter(statut=Enquete.Statut.A_FAIRE, suivi__projet__in=projets))
    alertes = [f"{a_relancer} enquête(s) d'impact à relancer"] if a_relancer else []
    en_attente = ValeurReference.objects.filter(validee=False).count()
    if en_attente:
        alertes.append(f"{en_attente} valeur(s) de référence en attente de validation : elles n'entrent pas dans le SROI")
    return tableau(
        [chiffre("Bénéficiaires suivis", personnes),
         chiffre("Emplois créés", sum(e.emplois_crees or 0 for e in _une_par_personne(suivies)), note="dernière enquête de chaque personne"),
         chiffre("Coût complet", ensemble.get("cout", 0), "fcfa"), chiffre("Valeur sociale créée", ensemble.get("va", 0), "fcfa"),
         chiffre("SROI", ensemble.get("sroi"), "ratio"),
         *[chiffre(f"Taux d'emploi à {vague // 12} an{'s' if vague > 12 else ''}", effets[vague]["taux_emploi"], "pct",
                   f"{effets[vague]['effectif']} réponse(s) en {annee}") for vague in (12, 24, 36)]],
        alertes, ["Projet", "Coût complet (FCFA)", "Bénéficiaires", "Emplois créés", "Coût par bénéficiaire (FCFA)",
                  "Valeur créée (FCFA)", "SROI"],
        [[l["code"], l["cout"], l["beneficiaires"], l["emplois"], l["par_beneficiaire"], l["va"], l["sroi"]] for l in lignes],
        [f"/mesure-impact/projets/{l['projet']}" for l in lignes], ["entité", "période (année des enquêtes)"],
        "Scénario central. Bénéficiaires, emplois et taux d'emploi : une personne suivie sur plusieurs projets compte une fois "
        "dans les chiffres clés (sa dernière enquête répondue), mais dans chaque ligne de projet. Cartes géographiques : à compléter.")


def inclusion(F):
    t = inclusion_.tableau_de_bord(inscriptions_completes().filter(date_inscription__date__range=(F.du, F.au)), F.au)
    total, ages = t["total"], t["ages"]
    alertes = []
    for c in Cohorte.objects.filter(date_debut__lte=F.au, cible_inclusion__isnull=False).exclude(date_fin__lt=F.du):
        for a in inclusion_.etat_cohorte(c, list(inscriptions_completes().filter(cohorte=c)))["alertes"]:
            part = "—" if a["part_validees"] is None else f"{_pc(a['part_validees'])} %"
            alertes.append(f"{c.nom} : {PARTS_INCLUSION[a['indicateur']]} de {part} pour une cible de {a['cible']} %")
    oui_non = lambda cle: [("Oui", t[cle]["oui"]), ("Non", t[cle]["non"]), ("Non renseigné", t[cle]["non_renseigne"])]  # noqa: E731
    lignes = ([["Sexe", "Femmes", t["sexe"]["femme"]], ["Sexe", "Hommes", t["sexe"]["homme"]]]
              + [["Âge", libelle, ages[cle]] for cle, libelle in (("moins_18", "Moins de 18 ans"), ("18_24", "18 à 24 ans"),
                                                                 ("25_35", "25 à 35 ans"), ("plus_35", "Plus de 35 ans"),
                                                                 ("inconnu", "Non renseigné"))]
              + [["Handicap", m, n] for m, n in oui_non("handicap")] + [["Vulnérabilité", m, n] for m, n in oui_non("vulnerabilite")]
              + [["Critère de vulnérabilité", c["libelle"], c["nombre"]] for c in t["criteres"]])
    part = lambda n: _pc(n / total) if total else None  # noqa: E731
    return tableau(
        [chiffre("Personnes inscrites", total), chiffre("Part de femmes", part(t["sexe"]["femme"]), "pct"),
         chiffre("Part de jeunes (35 ans au plus)", part(ages["moins_18"] + ages["18_24"] + ages["25_35"]), "pct"),
         chiffre("Situation de handicap", t["handicap"]["oui"]), chiffre("Personnes vulnérables", t["vulnerabilite"]["oui"]),
         chiffre("Part du budget sensible au genre", None, "pct", "à compléter")],
        alertes, ["Désagrégation", "Modalité", "Personnes"], lignes, filtres=["période (date d'inscription)"],
        note="Part du budget sensible au genre : à compléter, aucun marqueur genre n'est porté par les lignes budgétaires.")


def risques(F):
    annee, trimestre = F.au.year, (F.au.month - 1) // 3 + 1
    liste, incidents, actions = risques_complets(), Incident.objects.all(), ActionTraitement.objects.select_related("risque")
    recommandations = Recommandation.objects.all()
    if F.par_entite:
        liste, incidents = liste.filter(projet__in=F.perimetre), incidents.filter(projet__in=F.perimetre)
        actions, recommandations = actions.filter(risque__in=liste), recommandations.filter(risque__in=liste)
    liste = list(liste)
    r = risques_.rapport(annee, trimestre, liste, incidents, actions, recommandations, seuils_en_vigueur(), F.jour)
    cases = {(c["probabilite"], c["impact"]): len(c["risques"]) for c in risques_.carte(liste, r["repere"])["cellules"]}
    alertes = [f"{e['reference']} {e['intitule']} : risque {NIVEAUX_RISQUE[e['residuel']['niveau']]} "
               f"(score {e['residuel']['score']}), escalade : {e['escalade']}" for e in r["principaux"]]
    alertes += [f"Action en retard ({a['risque']}) : {a['libelle']}, échéance le {_jour(a['echeance'])}" for a in r["actions"]["en_retard"]]
    alertes += [f"Recommandation d'audit en retard : {x['libelle']}" for x in r["recommandations"]["en_retard"]]
    return tableau(
        [*[chiffre(f"Risques {NIVEAUX_RISQUE[n]}s", r["synthese"][n]) for n in ("critique", "eleve", "modere", "faible")],
         chiffre("Hors appétence", len(r["hors_appetence"])), chiffre("Revues en retard", len(r["revues_en_retard"])),
         chiffre("Incidents du trimestre", len(r["incidents"])), chiffre("Pertes du trimestre", r["pertes"], "fcfa"),
         chiffre("Recommandations mises en œuvre", _pc(r["recommandations"]["taux"]), "pct")],
        alertes, ["Carte de chaleur", *[f"Impact {i}" for i in range(1, 6)]],
        [[f"Probabilité {p}", *[cases[(p, i)] for i in range(1, 6)]] for p in range(5, 0, -1)],
        filtres=["période (trimestre)", "entité"], note=f"{trimestre}e trimestre {annee}, état au {_jour(r['repere'])}."
        + (" Risques, incidents, actions et recommandations des projets de l'entité seulement." if F.par_entite else ""))


def mobilisation(F):
    p = pipeline(F.au.year)
    finis = (Proposition.Statut.RETENUE, Proposition.Statut.REJETEE, Proposition.Statut.ABANDONNEE)
    conventions = Convention.objects.filter(statut=Convention.Statut.SIGNEE).select_related("partenaire").prefetch_related(
        "obligations", "tranches__condition")
    alertes = [f"{c.reference} ({c.partenaire.nom}) : {a['texte']}" for c in conventions for a in alertes_convention(c, F.jour)]
    besoin = p["besoin"] and (p["besoin"]["ptba"] if p["besoin"]["ptba"] is not None else p["besoin"]["mab"])
    return tableau(
        [chiffre("Pipeline pondéré", p["pondere"], "fcfa"), chiffre("En attente de réponse", p["en_attente"], "fcfa"),
         chiffre("Obtenu", p["obtenu"], "fcfa"), chiffre("Taux de succès", p["taux_succes"], "pct"),
         chiffre("Opportunités de l'année", p["nombre"]),
         chiffre("Propositions en cours", Proposition.objects.exclude(statut__in=finis).count()),
         chiffre("Besoin à mobiliser", besoin, "fcfa"), chiffre("Alertes sur les conventions", len(alertes))],
        alertes, ["Bailleur", "Retenues", "Rejetées", "Obtenu (FCFA)", "Taux de succès (%)"],
        [[b["cle"], b["retenues"], b["rejetees"], b["obtenu"], b["taux"]] for b in p["par_bailleur"]],
        filtres=["période (année)"], note="Conventions signées : échéances, obligations de rapport et tranches bloquées.")


# Correspondance profils du CDC → rôles du compte : PCA, CA et DE → direction ; responsables, chefs de projet et
# responsable programmes → responsable ; RAF, trésorier, RH et contrôle interne → finances ; point focal genre et
# suivi de l'impact → merl. La Direction voit tout.
TABLEAUX = [
    ("gouvernance", "Gouvernance", "PCA, CA, DE", ("direction",), "/gouvernance", gouvernance),
    ("strategie", "Stratégie 360°", "CA, DE", ("direction",), "/planification", strategie),
    ("ptba", "PTBA", "DE, responsables", ("direction", "responsable"), "/planification", ptba),
    ("projet", "Projet", "Chefs de projets, bailleurs", ("direction", "responsable"), "/projets", projet),
    ("finances", "Finances", "RAF, Trésorier, DE", ("direction", "finances"), "/finances/cockpit", finances),
    ("rh", "RH", "RH, DE", ("direction", "finances"), "/personnel", rh),
    ("impact", "Impact et ROI", "CA, DE, partenaires, public", ("direction", "merl"), "/mesure-impact", impact),
    ("inclusion", "Genre et inclusion", "DE, point focal genre", ("direction", "merl"), "/inclusion", inclusion),
    ("risques", "Risques", "CA, DE, contrôle interne", ("direction", "finances"), "/risques", risques),
    ("mobilisation", "Mobilisation des ressources", "DE, Responsable Programmes", ("direction", "responsable"),
     "/opportunites?onglet=pipeline", mobilisation),
]
PAR_CODE = {t[0]: t for t in TABLEAUX}
ROLES = {role for t in TABLEAUX for role in t[3]}
# Une inscription ne se rattache à aucun projet (cohorte → programme, qui peut couvrir plusieurs entités) : ce tableau ne
# peut pas suivre le périmètre d'un compte cloisonné, il lui est fermé.
SANS_PERIMETRE = {"inclusion"}


def visibles(compte):
    cloisonne = perimetre(compte) is not None
    return [t for t in TABLEAUX if compte.role in t[3] and not (cloisonne and t[0] in SANS_PERIMETRE)]


def calculer(code, F):
    code, titre, destinataires, _, lien, fonction = PAR_CODE[code]
    return {"code": code, "titre": titre, "destinataires": destinataires, "lien": lien, **fonction(F)}


# ─── Export Excel et CSV (M23-01) ─────────────────────────────────────────────

def _sur(valeur):
    """Un texte qui commence par = + - @ serait lu comme une formule par le tableur : on le neutralise. Les caractères de
    contrôle, que le format Excel refuse, sont retirés."""
    if not isinstance(valeur, str):
        return valeur
    valeur = ILLEGAL_CHARACTERS_RE.sub("", valeur)
    return f"'{valeur}" if valeur[:1] in ("=", "+", "-", "@") else valeur


def rangees(t, F):
    rangs = [[t["titre"]], [f"Du {_jour(F.du)} au {_jour(F.au)}"], [t["note"]], [], ["Chiffre clé", "Valeur", "Précision"]]
    rangs += [[c["libelle"], c["valeur"], c["note"]] for c in t["chiffres"]]
    if t["alertes"]:
        rangs += [[], ["Alertes"], *[[a] for a in t["alertes"]]]
    if t["colonnes"]:
        rangs += [[], t["colonnes"], *t["lignes"]]
    return [[_sur(v) for v in rang] for rang in rangs]


def excel(t, F):
    classeur = Workbook()
    feuille = classeur.active
    feuille.title = t["titre"][:31].replace("/", " ")
    for rang in rangees(t, F):
        feuille.append(rang)
    return classeur


def csv_(t, F):
    tampon = io.StringIO()
    tampon.write("﻿")  # sans cette marque, Excel affiche mal les accents
    # virgule décimale : avec le point-virgule pour séparateur, c'est ce qu'Excel en français lit comme un nombre
    csv.writer(tampon, delimiter=";").writerows(
        [[str(v).replace(".", ",") if isinstance(v, (float, Decimal)) else v for v in rang] for rang in rangees(t, F)])
    return tampon.getvalue()


# ─── Rapports standards (M23-02) ──────────────────────────────────────────────

def _activites(F):
    p = projets_complets().get(pk=F.projet.pk)
    statuts = dict(Travail.Statut.choices)
    activites = projets_.execution(p, F.jour)["activites"]
    return tableau(colonnes=["Activité", "Statut", "Avancement (%)", "Fin prévue", "En retard"],
                   lignes=[[a["libelle"], statuts[a["statut"]], round(a["avancement"]), _jour(a["date_fin"]),
                            "Oui" if a["en_retard"] else "Non"] for a in activites],
                   titre="Activités du projet", note="" if activites else "à compléter : aucune activité saisie.")


def _etats_financiers(F):
    exercice = exercice_de(F.au)
    if exercice is None:
        return {"titre": "États financiers", "a_completer": True, "note": "Aucun exercice comptable ne couvre cette période."}
    resultat, bilan = operations.compte_de_resultat(exercice, exercice.debut, min(exercice.fin, F.au)), operations.bilan(exercice, F.au)
    return tableau(
        [chiffre("Total des produits", resultat["total_produits"], "fcfa"), chiffre("Total des charges", resultat["total_charges"], "fcfa"),
         chiffre("Résultat", resultat["resultat"], "fcfa"), chiffre("Total du bilan (actif)", bilan["total_actif"], "fcfa")],
        [] if bilan["equilibre"] else ["Le bilan n'est pas équilibré : vérifiez les écritures."],
        ["Compte de résultat", "Rubrique", "Intitulé", "Montant (FCFA)"],
        [[cote.capitalize(), l["rubrique"], l["intitule"], l["montant"]] for cote in ("charges", "produits") for l in resultat[cote]],
        titre="États financiers", note=f"Exercice {exercice.code}, écritures validées.")


# code : (titre, périodicité, sections : codes de tableaux ou fonctions, parties à rédiger)
RAPPORTS = {
    "mensuel-projet": ("Rapport mensuel du projet", "mois", ("projet", _activites),
                       ("Faits marquants du mois", "Difficultés rencontrées et mesures prises", "Activités prévues le mois suivant")),
    "budgetaire-mensuel": ("Rapport budgétaire mensuel", "mois", ("finances",), ("Analyse des écarts budgétaires",)),
    "budgetaire-trimestriel": ("Rapport budgétaire trimestriel", "trimestre", ("finances",),
                               ("Analyse des écarts budgétaires", "Prévisions de trésorerie du trimestre suivant")),
    "trimestriel-ca": ("Rapport trimestriel au conseil d'administration", "trimestre",
                       ("gouvernance", "strategie", "finances", "risques", "mobilisation"), ("Points soumis à la décision du conseil",)),
    "activites-annuel": ("Rapport d'activités annuel", "annee", ("strategie", "ptba", "projet", "impact", "inclusion", "mobilisation"),
                         ("Mot de la direction", "Témoignages et histoires de réussite", "Perspectives")),
    "ag": ("Rapport moral et financier à l'assemblée générale", "annee",
           ("gouvernance", "strategie", "projet", "impact", "finances", _etats_financiers),
           ("Rapport moral du président", "Rapport du commissaire aux comptes", "Résolutions proposées à l'assemblée")),
}
ROLES_ETATS = {"direction", "finances"}  # comme les états financiers de la comptabilité


def roles_rapport(code):
    """Un rapport s'ouvre aux rôles qui voient toutes ses parties."""
    roles = set(ROLES)
    for section in RAPPORTS[code][2]:
        roles &= set(PAR_CODE[section][3]) if isinstance(section, str) else (
            ROLES_ETATS if section is _etats_financiers else set(PAR_CODE["projet"][3]))
    return roles


def rapports_visibles(compte):
    return [{"code": code, "titre": r[0], "periodicite": r[1]} for code, r in RAPPORTS.items() if compte.role in roles_rapport(code)]


def _entier(valeur, mini, maxi, message):
    try:
        nombre = int(valeur)
    except (TypeError, ValueError):
        raise ValueError(message)
    if not mini <= nombre <= maxi:
        raise ValueError(message)
    return nombre


def rapport(code, compte, params, jour=None):
    """Le rapport demandé, prêt à imprimer. ValueError si la demande est incomplète."""
    titre, periodicite, sections, a_rediger = RAPPORTS[code]
    jour = jour or date.today()
    annee = _entier(params.get("annee"), 2000, 2100, "Année attendue.")
    echeance = None
    if periodicite == "mois":
        mois = _entier(params.get("mois"), 1, 12, "Mois attendu, de 1 à 12.")
        du, au, libelle = date(annee, mois, 1), date(annee, mois, monthrange(annee, mois)[1]), f"{MOIS[mois - 1]} {annee}"
        echeance = date(annee + mois // 12, mois % 12 + 1, 10)  # J+10 : le 10 du mois suivant
    elif periodicite == "trimestre":
        trimestre = _entier(params.get("trimestre"), 1, 4, "Trimestre attendu, de 1 à 4.")
        (du, au), libelle = risques_.bornes_trimestre(annee, trimestre), f"{'1er' if trimestre == 1 else f'{trimestre}e'} trimestre {annee}"
    else:
        du, au, libelle = date(annee, 1, 1), date(annee, 12, 31), f"année {annee}"
    if code == "mensuel-projet" and not params.get("projet"):
        raise ValueError("Choisissez le projet.")
    F = lire_filtres(compte, {"du": du.isoformat(), "au": au.isoformat(), "projet": params.get("projet")}, jour)
    parties = [calculer(s, F) if isinstance(s, str) else s(F) for s in sections]
    parties += [{"titre": t, "a_completer": True} for t in a_rediger]
    # shortcut: les états (trésorerie, engagements, retards…) ne sont pas recalculés à la fin de la période ; le rapport le dit
    avertissement = (
        f"Chiffres du jour : la trésorerie, la caisse, les engagements, le payé et le disponible des lignes budgétaires, les "
        f"créances à encaisser, les financements acquis et reçus, l'avancement et les retards des activités, le niveau des "
        f"indicateurs, la mesure d'impact, le pipeline, les actions et recommandations sur les risques et les alertes des projets, "
        f"des finances et des conventions sont ceux du {_jour(jour)}, jour où le rapport est produit, et non ceux de la fin de la "
        f"période. Suivent la période : les décaissements, les réunions, les inscriptions, les absences, les heures imputées, "
        f"les incidents et le niveau des risques, les cotisations et les dons de l'année.")
    return {"code": code, "titre": titre + (f" — {F.projet.code}" if F.projet else ""), "periode": libelle,
            "echeance": echeance, "avertissement": avertissement, "sections": parties}


# ─── Page publique « Notre impact » (M23-04) ──────────────────────────────────

def impact_public():
    """Chiffres validés seulement : inscriptions validées, enquêtes de suivi répondues. Des totaux, jamais une personne."""
    validees = Inscription.objects.filter(statut=Inscription.Statut.VALIDEE)
    personnes = Beneficiaire.objects.filter(inscriptions__in=validees).distinct()
    total = personnes.count()
    reponses = _une_par_personne(_suivies())
    source = "dernière enquête de suivi répondue de chaque personne (12, 24 ou 36 mois)"
    return {"mis_a_jour": date.today(), "chiffres": [
        chiffre("Personnes accompagnées", total, note="inscriptions validées"),
        chiffre("Part de femmes", _pc(personnes.filter(genre="femme").count() / total) if total else None, "pct"),
        chiffre("Localités touchées", personnes.exclude(localite="").order_by().values("localite").distinct().count()),
        chiffre("Programmes", validees.order_by().values("cohorte__programme").distinct().count()),
        chiffre("Personnes en emploi après l'accompagnement", sum(e.emploi in impact_.EN_EMPLOI for e in reponses), note=source),
        chiffre("Entreprises actives", sum(e.entreprise_active is True for e in reponses), note=source),
        chiffre("Emplois créés", sum(e.emplois_crees or 0 for e in reponses), note=source),
    ]}
