"""Règles statutaires : quorum, procurations, majorité, numérotation des résolutions, échéances (M01 à M03)."""
from collections import Counter
from datetime import date

from .models import ActionSuivi, Mandat, Organe, Participation, Resolution, Reunion, Vote

PRESENT, REPRESENTE = Participation.Presence.PRESENT, Participation.Presence.REPRESENTE


# ─── Quorum et procurations ───────────────────────────────────────────────────

def voix_requises(organe, membres):
    """Nombre minimal de voix présentes ou représentées pour que le quorum soit atteint."""
    produit = membres * organe.quorum_numerateur
    if organe.quorum_strict:
        return produit // organe.quorum_denominateur + 1   # strictement plus que la fraction
    return -(-produit // organe.quorum_denominateur)       # au moins la fraction, arrondie au-dessus


def a_une_voix(participation):
    """Présent, ou représenté par un participant lui-même présent."""
    if participation.presence == PRESENT:
        return True
    mandataire = participation.represente_par
    return participation.presence == REPRESENTE and mandataire is not None and mandataire.presence == PRESENT


def etat_presences(reunion, participations=None):
    if participations is None:
        participations = reunion.participations.select_related('represente_par')
    participations = list(participations)
    presences = Counter(p.presence for p in participations)
    voix = sum(a_une_voix(p) for p in participations)
    requises = voix_requises(reunion.organe, len(participations))
    return {
        "membres": len(participations), "presents": presences[PRESENT],
        "representes": voix - presences[PRESENT], "excuses": presences[Participation.Presence.EXCUSE],
        "voix": voix, "voix_requises": requises,
        "quorum_atteint": bool(participations) and voix >= requises,
    }


def controler_procuration(participation, mandataire):
    """Message d'erreur si `mandataire` ne peut pas porter le pouvoir de `participation`, sinon None."""
    organe = participation.reunion.organe
    if mandataire.pk == participation.pk:
        return "Un participant ne peut pas se représenter lui-même."
    if mandataire.presence != PRESENT:
        return "Le mandataire doit d'abord être pointé présent."
    deja_portes = mandataire.pouvoirs.filter(presence=REPRESENTE).exclude(pk=participation.pk).count()
    if deja_portes + 2 > organe.pouvoirs_max:  # sa propre voix + les pouvoirs déjà portés + celui-ci
        return (f"Plafond atteint : {organe.pouvoirs_max} voix par personne au plus, la sienne comprise "
                f"({organe.code}).")
    return None


# ─── Votes ────────────────────────────────────────────────────────────────────

def resultat_vote(organe, pour, contre, abstention, voix, vote_president=None):
    """(statut, départagé) : statut « non_votee », « adoptee » ou « rejetee »."""
    if pour + contre + abstention == 0:
        return "non_votee", False
    if pour == contre and organe.voix_preponderante and vote_president in (Vote.Choix.POUR, Vote.Choix.CONTRE):
        return ("adoptee" if vote_president == Vote.Choix.POUR else "rejetee"), True
    if organe.majorite == Organe.Majorite.PRESENTS:
        adoptee = pour * 2 > voix
    else:
        adoptee = pour > contre
    return ("adoptee" if adoptee else "rejetee"), False


def prochain_numero(reunion):
    """ORGANE-ANNÉE-RNN, dans l'ordre de création pour l'organe et l'année (M03-04)."""
    prefixe = f"{reunion.organe.code}-{reunion.date.year}-R"
    rangs = [numero[len(prefixe):] for numero in
             Resolution.objects.filter(numero__startswith=prefixe).values_list('numero', flat=True)]
    return f"{prefixe}{max((int(r) for r in rangs if r.isdigit()), default=0) + 1:02d}"


# ─── Vues calculées ───────────────────────────────────────────────────────────

def creer_participations(reunion):
    """Les votants d'une réunion sont les mandataires actifs ou provisoires de l'organe à sa création."""
    Participation.objects.bulk_create(
        Participation(reunion=reunion, mandat=mandat)
        for mandat in reunion.organe.mandats.filter(statut__in=Mandat.VOTANTS))


def action_en_retard(action, aujourd_hui):
    return bool(action.echeance) and action.echeance < aujourd_hui and action.statut not in ActionSuivi.CLOS


def _action(action, aujourd_hui):
    return {
        "id": action.id, "libelle": action.libelle, "responsable": action.responsable,
        "echeance": action.echeance, "statut": action.statut, "commentaire": action.commentaire,
        "en_retard": action_en_retard(action, aujourd_hui),
    }


def detail_reunion(reunion, aujourd_hui=None):
    """La séance complète : présences, quorum, résolutions avec leur résultat, actions de suivi."""
    aujourd_hui = aujourd_hui or date.today()
    participations = list(reunion.participations
                          .select_related('mandat', 'represente_par__mandat').order_by('mandat__personne'))
    etat = etat_presences(reunion, participations)
    president = next((p for p in participations if p.mandat.est_president), None)

    resolutions = []
    for resolution in reunion.resolutions.prefetch_related('votes', 'actions'):
        votes = {vote.participation_id: vote.choix for vote in resolution.votes.all()}
        # ne comptent que les voix des participants toujours présents ou valablement représentés
        valides = {p.id: votes[p.id] for p in participations if p.id in votes and a_une_voix(p)}
        compte = Counter(valides.values())
        statut, departage = resultat_vote(
            reunion.organe, compte["pour"], compte["contre"], compte["abstention"], etat["voix"],
            valides.get(president.id) if president else None)
        resolutions.append({
            "id": resolution.id, "numero": resolution.numero, "type": resolution.type,
            "type_libelle": resolution.get_type_display(), "libelle": resolution.libelle,
            "texte": resolution.texte, "pour": compte["pour"], "contre": compte["contre"],
            "abstention": compte["abstention"], "statut": statut, "departage": departage, "votes": valides,
            "actions": [_action(action, aujourd_hui) for action in resolution.actions.all()],
        })

    return {
        "id": reunion.id, "organe": reunion.organe_id, "organe_code": reunion.organe.code,
        "organe_nom": reunion.organe.nom, "type": reunion.type, "type_libelle": reunion.get_type_display(),
        "date": reunion.date, "lieu": reunion.lieu, "statut": reunion.statut,
        "ordre_du_jour": reunion.ordre_du_jour, "president_seance": reunion.president_seance,
        "secretaire_seance": reunion.secretaire_seance, "proces_verbal": reunion.proces_verbal,
        "pouvoirs_max": reunion.organe.pouvoirs_max, "voix_preponderante": reunion.organe.voix_preponderante,
        "presences": etat,
        "participations": [{
            "id": p.id, "personne": p.mandat.personne, "fonction": p.mandat.fonction,
            "est_president": p.mandat.est_president, "presence": p.presence,
            "represente_par": p.represente_par_id,
            "represente_par_nom": p.represente_par.mandat.personne if p.represente_par else "",
            "a_une_voix": a_une_voix(p),
            "pouvoirs_portes": sum(1 for autre in participations
                                   if autre.represente_par_id == p.id and autre.presence == REPRESENTE),
        } for p in participations],
        "resolutions": resolutions,
    }


def alerte_echeance(date_fin, aujourd_hui):
    """Alerte à 6, 3 et 1 mois de l'échéance d'un mandat (M01-03)."""
    if not date_fin:
        return ""
    jours = (date_fin - aujourd_hui).days
    if jours < 0:
        return "Échu"
    return next((libelle for limite, libelle in
                 ((30, "Moins d'un mois"), (91, "Moins de 3 mois"), (183, "Moins de 6 mois")) if jours <= limite), "")


def tableau_de_bord(aujourd_hui=None):
    """Conformité statutaire : réunions tenues face à la périodicité, mandats à échéance, décisions en retard."""
    aujourd_hui = aujourd_hui or date.today()
    reunions = Counter(Reunion.objects.filter(date__year=aujourd_hui.year).values_list('organe_id', 'statut'))
    organes = [{
        "id": organe.id, "code": organe.code, "nom": organe.nom,
        "reunions_attendues": organe.reunions_par_an,
        "reunions_tenues": reunions[(organe.id, Reunion.Statut.TENUE)],
        "reunions_a_venir": reunions[(organe.id, Reunion.Statut.PLANIFIEE)]
                            + reunions[(organe.id, Reunion.Statut.CONVOQUEE)],
        "mandats": organe.mandats.filter(statut__in=Mandat.VOTANTS).count(),
    } for organe in Organe.objects.all()]

    def mandat(m):
        return {"id": m.id, "personne": m.personne, "fonction": m.fonction, "organe": m.organe.code,
                "date_fin": m.date_fin, "alerte": alerte_echeance(m.date_fin, aujourd_hui)}

    votants = Mandat.objects.filter(statut__in=Mandat.VOTANTS).select_related('organe')
    actions = ActionSuivi.objects.exclude(statut__in=ActionSuivi.CLOS).select_related('resolution')
    return {
        "annee": aujourd_hui.year, "organes": organes,
        "mandats_a_echeance": [m for m in map(mandat, votants.order_by('date_fin')) if m["alerte"]],
        "mandats_a_ratifier": [mandat(m) for m in votants.filter(statut=Mandat.Statut.PROVISOIRE)],
        "actions_ouvertes": actions.count(),
        "actions_en_retard": [{**_action(a, aujourd_hui), "resolution": a.resolution.numero}
                              for a in actions if action_en_retard(a, aujourd_hui)],
    }
