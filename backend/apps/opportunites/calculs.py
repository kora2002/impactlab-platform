"""Calculs de la veille (M30) : grille Go / No-Go, axe proposé, rétroplanning, alertes, pipeline, suivi de la proposition M29."""
import re
import unicodedata
from datetime import timedelta
from decimal import ROUND_HALF_UP, Decimal

from django.db import transaction
from django.db.models import F, Sum

from apps.planification.models import PTBA, AxeStrategique, BudgetAnnuel, LignePTBA, PlanStrategique
from apps.propositions import calculs as calculs_propositions
from apps.propositions.models import Proposition

from .models import CritereGrille, Note, Opportunite, Reglage, Tache

S = Opportunite.Statut
CRITERES_STANDARD = ("Alignement stratégique", "Éligibilité", "Chances de succès", "Capacités", "Cofinancement", "Risques", "Rentabilité")
# (libellé, jours avant la date limite, champ de date de l'opportunité qui prime s'il est renseigné)
RETROPLANNING = (
    ("Analyse du dossier et répartition des rôles", 21, None),
    ("Questions de clarification au bailleur", 18, "date_questions"),
    ("Collecte des pièces administratives", 14, None),
    ("Premier jet de la partie technique", 12, None),
    ("Budget et note financière", 10, None),
    ("Relecture interne et contrôle de conformité", 5, None),
    ("Validation et signature de la DE", 3, None),
    ("Dépôt de l'offre", 1, None),
)
PALIERS = (2, 7, 15)  # alertes J-2, J-7, J-15 (M30-04)
ACTIVES = (S.VEILLE, S.DE, S.GO)  # opportunités dont le dépôt reste à faire
REPONDUES = (S.GO, S.SOUMISE, S.RETENUE, S.REJETEE)
SUITE_PROPOSITION = {Proposition.Statut.SOUMISE: S.SOUMISE, Proposition.Statut.RETENUE: S.RETENUE,
                     Proposition.Statut.REJETEE: S.REJETEE, Proposition.Statut.ABANDONNEE: S.ABANDONNEE}


def reglage():
    return Reglage.objects.get_or_create(pk=1)[0]


def criteres_grille():
    """Critères de la grille ; les 7 du CDC sont créés à la première lecture."""
    if not CritereGrille.objects.exists():
        CritereGrille.objects.bulk_create([CritereGrille(libelle=l, ordre=n) for n, l in enumerate(CRITERES_STANDARD, 1)])
    return CritereGrille.objects.all()


def initialiser(opportunite):
    """Copie des critères actifs de la grille, poids figés, à la création de l'opportunité."""
    Note.objects.bulk_create([Note(opportunite=opportunite, libelle=c.libelle, poids=c.poids)
                              for c in criteres_grille().filter(actif=True)])


def score(notes):
    """Σ(note × poids) / Σ(5 × poids), en % arrondi ; aucun score tant qu'une note manque."""
    if not notes or any(n.note is None for n in notes):
        return None
    points, total = sum(n.note * n.poids for n in notes), sum(5 * n.poids for n in notes)
    return int((Decimal(100 * points) / total).quantize(Decimal('1'), rounding=ROUND_HALF_UP))


# ─── Axe du plan proposé d'office (M30-01) ────────────────────────────────────

def plan_en_vigueur():
    plans = PlanStrategique.objects.order_by('-annee_debut', '-id')
    return plans.filter(statut__in=[PlanStrategique.Statut.EN_EXECUTION, PlanStrategique.Statut.REVISE]).first() or plans.first()


def _mots(texte):
    sans_accents = unicodedata.normalize('NFKD', texte.lower()).encode('ascii', 'ignore').decode()
    return {mot for mot in re.findall(r'[a-z]+', sans_accents) if len(mot) >= 5}


def axe_suggere(*textes):
    """Axe du plan en vigueur dont le libellé partage le plus de mots avec les textes donnés ; aucun mot commun, aucun axe."""
    plan = plan_en_vigueur()
    if not plan:
        return None
    mots, meilleur, commun_max = _mots(' '.join(textes)), None, 0
    for axe in AxeStrategique.objects.filter(objectif__plan=plan):
        commun = len(mots & _mots(axe.libelle))
        if commun > commun_max:
            meilleur, commun_max = axe, commun
    return meilleur


# ─── Go : proposition M29 et rétroplanning (M30-03, M30-04) ───────────────────

def retroplanning(opportunite, jour):
    taches = []
    for libelle, jours, champ in RETROPLANNING:
        echeance = (champ and getattr(opportunite, champ)) or opportunite.date_limite - timedelta(days=jours)
        # shortcut: une échéance déjà passée est ramenée à aujourd'hui sans recomprimer le calendrier ; à revoir si les Go tardifs sont fréquents
        taches.append(Tache(opportunite=opportunite, libelle=libelle, echeance=max(echeance, jour), assignee=opportunite.responsable))
    Tache.objects.bulk_create(taches)


@transaction.atomic
def go(opportunite, auteur, jour):
    """Crée la proposition M29 (initialisée comme dans M29) et le rétroplanning de la réponse."""
    o = opportunite
    p = Proposition.objects.create(
        intitule=o.intitule, bailleur=o.bailleur, programme=o.programme, appel=o.reference_appel or o.reference,
        type=Proposition.Type.NOTE if o.type == Opportunite.Type.MANIFESTATION else Proposition.Type.COMPLETE,
        date_limite=o.date_limite, plafond=o.montant, redacteur=o.responsable or auteur)
    calculs_propositions.initialiser(p)
    o.proposition = p
    retroplanning(o, jour)


def suivre_proposition(proposition):
    """Appelé par le circuit M29 : l'opportunité liée suit la soumission, la décision du bailleur ou l'abandon."""
    o = Opportunite.objects.filter(proposition=proposition).first()
    if not o or proposition.statut not in SUITE_PROPOSITION:
        return
    o.statut = SUITE_PROPOSITION[proposition.statut]
    if o.statut == S.SOUMISE:
        o.date_soumission = proposition.date_soumission
    elif o.statut == S.RETENUE:
        o.montant_obtenu = calculs_propositions.budget(proposition)['demande']
    elif o.statut == S.REJETEE:
        o.debriefing, o.lecons = o.debriefing or proposition.motifs_rejet, o.lecons or proposition.lecons
    o.save()


# ─── Alertes (M30-04, M30-05) ─────────────────────────────────────────────────

def alertes(opportunite, jour, taches=None):
    resultat = []
    if opportunite.statut in ACTIVES:
        jours = (opportunite.date_limite - jour).days
        if jours < 0:
            resultat.append({'niveau': 'rouge', 'texte': f"Date de dépôt dépassée ({opportunite.date_limite:%d/%m/%Y})"})
        else:
            palier = next((p for p in PALIERS if jours <= p), None)
            if palier:
                quand = "aujourd'hui" if jours == 0 else f"dans {jours} jour{'s' if jours > 1 else ''}"
                resultat.append({'niveau': 'rouge' if palier == PALIERS[0] else 'orange', 'texte': f"J-{palier} : dépôt {quand}"})
    for tache in (opportunite.taches.all() if taches is None else taches):
        if not tache.faite and tache.echeance < jour and opportunite.statut == S.GO:
            resultat.append({'niveau': 'orange', 'texte': f"Tâche en retard : {tache.libelle}"})
    return resultat


def alerte_piece(piece, jour):
    if not piece.date_validite:
        return None
    if piece.date_validite < jour:
        return {'niveau': 'rouge', 'texte': f"Expirée depuis le {piece.date_validite:%d/%m/%Y}"}
    if (piece.date_validite - jour).days <= 30:
        return {'niveau': 'orange', 'texte': f"Expire le {piece.date_validite:%d/%m/%Y}"}
    return None


# ─── Pipeline de mobilisation des ressources (M30-08) ─────────────────────────

def sollicite(opportunite):
    """Montant demandé de la proposition liée (dès qu'elle a un budget), à défaut montant sollicité, à défaut plafond de l'appel."""
    demande = calculs_propositions.budget(opportunite.proposition)['demande'] if opportunite.proposition_id else 0
    return demande or opportunite.montant_sollicite or opportunite.montant or 0


def _taux(retenues, rejetees):
    return round(100 * retenues / (retenues + rejetees)) if retenues + rejetees else None


def _par(opportunites, cle):
    groupes = {}
    for o in opportunites:
        if o.statut in (S.RETENUE, S.REJETEE):
            g = groupes.setdefault(cle(o) or "Non renseigné", {'retenues': 0, 'rejetees': 0, 'obtenu': 0})
            g['retenues' if o.statut == S.RETENUE else 'rejetees'] += 1
            g['obtenu'] += o.montant_obtenu or 0
    return [{'cle': k, **g, 'taux': _taux(g['retenues'], g['rejetees'])} for k, g in sorted(groupes.items())]


def besoin(annee):
    """Besoin à mobiliser de l'année : MAB du plan en vigueur, et PTBA de l'année s'il existe."""
    plan = plan_en_vigueur()
    if not plan:
        return None
    mab = BudgetAnnuel.objects.filter(action__axe__objectif__plan=plan, annee=annee).aggregate(
        b=Sum('budget'), e=Sum('financement_exterieur'), p=Sum('fonds_propres'))
    ptba = PTBA.objects.filter(plan=plan, annee=annee).first()
    besoin_ptba = None
    if ptba:
        t = LignePTBA.objects.filter(ptba=ptba).aggregate(
            total=Sum(F('personnel') + F('fonctionnement') + F('activites') + F('investissements') + F('imprevus')),
            e=Sum('financement_exterieur'))
        besoin_ptba = (t['total'] or 0) - (t['e'] or 0)
    return {'plan': plan.intitule, 'mab': (mab['b'] or 0) - (mab['e'] or 0) - (mab['p'] or 0), 'ptba': besoin_ptba}


def pipeline(annee):
    ops = list(Opportunite.objects.filter(date_limite__year=annee)
               .select_related('bailleur', 'proposition').prefetch_related('proposition__lignes'))
    en_attente = [o for o in ops if o.statut in (S.GO, S.SOUMISE)]
    retenues = sum(o.statut == S.RETENUE for o in ops)
    rejetees = sum(o.statut == S.REJETEE for o in ops)
    return {
        'annee': annee,
        'nombre': len(ops),
        'par_statut': {statut: sum(o.statut == statut for o in ops) for statut in S.values},
        'sollicite': sum(sollicite(o) for o in ops if o.statut in REPONDUES),
        'en_attente': sum(sollicite(o) for o in en_attente),
        'pondere': round(sum(sollicite(o) * o.probabilite for o in en_attente) / 100),
        'obtenu': sum(o.montant_obtenu or 0 for o in ops if o.statut == S.RETENUE),
        'taux_succes': _taux(retenues, rejetees),
        'par_bailleur': _par(ops, lambda o: o.bailleur.nom),
        'par_theme': _par(ops, lambda o: o.theme),
        'par_type': _par(ops, lambda o: o.get_type_display()),
        'besoin': besoin(annee),
    }
