"""Calculs des partenariats (M31) : cycle de vie, niveau de risque, cartographie, score de santé, alertes, vue à 360°.

Les fonctions lisent les relations par .all() : précharger verifications, capacites, evaluations, conventions__obligations
et conventions__tranches__condition pour les listes.
"""
from datetime import timedelta

from .models import Capacite, Convention, Obligation, Partenaire, Reglage, Tranche, Verification

E, C = Partenaire.Etape, Convention.Statut
VERIFICATIONS = ("Documents légaux (statuts, récépissé, registre)", "États financiers", "Listes de sanctions (ONU, UE, OFAC)",
                 "Intégrité et références")
DOMAINES = ("Gouvernance", "Finances", "Programmes", "Suivi-évaluation", "Protection", "Genre")
ETAPES = list(E.values)
SIGNEES = (C.SIGNEE, C.RESILIEE)
ALERTE_FIN, ALERTE_OBLIGATION = 60, 30  # jours


def reglage():
    return Reglage.objects.get_or_create(pk=1)[0]


def initialiser(partenaire):
    """Vérifications de diligence et domaines de la grille de capacités, à la création du partenaire."""
    Verification.objects.bulk_create([Verification(partenaire=partenaire, libelle=l) for l in VERIFICATIONS])
    Capacite.objects.bulk_create([Capacite(partenaire=partenaire, domaine=d) for d in DOMAINES])


def niveau_risque(capacites):
    """Moyenne ≥ 3 faible, ≥ 2 modéré, sinon élevé ; aucun niveau tant qu'une note manque."""
    notes = [c.note for c in capacites]
    if not notes or None in notes:
        return None
    moyenne = sum(notes) / len(notes)
    return 'faible' if moyenne >= 3 else 'modere' if moyenne >= 2 else 'eleve'


def quadrant(partenaire):
    if partenaire.influence is None or partenaire.interet is None:
        return None
    influence, interet = partenaire.influence >= 4, partenaire.interet >= 4
    return ("Gérer étroitement" if influence and interet else "Satisfaire" if influence
            else "Tenir informé" if interet else "Surveiller")


def motif_refus_avancer(partenaire):
    """Message qui empêche de passer à l'étape suivante, ou None."""
    etape = partenaire.etape
    if etape == E.DILIGENCE:
        verifications = list(partenaire.verifications.all())
        if any(not v.resultat for v in verifications):
            return "Donnez un résultat à chaque vérification de la diligence."
        if any(v.resultat == Verification.Resultat.NON_CONFORME for v in verifications):
            return "Une vérification est non conforme : le partenariat ne peut pas continuer en l'état."
    elif etape == E.CAPACITES and niveau_risque(partenaire.capacites.all()) is None:
        return "Notez tous les domaines de la grille de capacités."
    elif etape == E.FORMALISATION:
        return "Le partenaire passe en mise en œuvre à la signature de sa convention."
    elif etape in (E.EVALUATION, E.CLOTURE):
        return "La suite se décide dans l'évaluation annuelle." if etape == E.EVALUATION else "Le partenariat est clôturé."
    return None


def suivante(etape):
    return ETAPES[ETAPES.index(etape) + 1]


def condition_remplie(tranche):
    o = tranche.condition
    return o is None or (o.faite and (o.type != Obligation.Type.RAPPORT_FINANCIER or o.pieces_verifiees))


# ─── Score de santé (M31-06) ─────────────────────────────────────────────────

def taux_obligations(partenaire, jour):
    """Part des obligations échues tenues, sur les conventions signées ou résiliées ; None s'il n'y en a aucune."""
    echues = [o for c in partenaire.conventions.all() if c.statut in SIGNEES for o in c.obligations.all() if o.echeance < jour]
    return round(100 * sum(o.faite for o in echues) / len(echues)) if echues else None


def sante(partenaire, jour):
    evaluations = list(partenaire.evaluations.all())
    if not evaluations:
        return None
    derniere = evaluations[-1]
    composantes = [n * 20 for n in (derniere.valeur_ajoutee, derniere.relation, derniere.avis_partenaire)]
    taux = taux_obligations(partenaire, jour)
    if taux is not None:
        composantes.append(taux)
    score = round(sum(composantes) / len(composantes))
    return {'score': score, 'niveau': 'bon' if score >= 75 else 'a_surveiller' if score >= 50 else 'critique',
            'obligations_tenues': taux, 'evaluation': derniere.annee}


# ─── Alertes (calculées à la lecture) ─────────────────────────────────────────

def _rouge(texte):
    return {'niveau': 'rouge', 'texte': texte}


def _orange(texte):
    return {'niveau': 'orange', 'texte': texte}


def alerte_obligation(o, jour):
    if o.faite:
        return None
    if o.echeance < jour:
        return _rouge(f"En retard depuis le {o.echeance:%d/%m/%Y} : {o.libelle}")
    if (o.echeance - jour).days <= ALERTE_OBLIGATION:
        return _orange(f"À rendre le {o.echeance:%d/%m/%Y} : {o.libelle}")
    return None


def tranche_bloquee(t, jour):
    return t.statut == Tranche.Statut.PREVUE and t.date_prevue <= jour and not condition_remplie(t)


def alertes_convention(c, jour):
    if c.statut != C.SIGNEE:
        return []
    resultat = []
    if c.date_fin:
        if c.date_fin < jour:
            resultat.append(_rouge(f"Échue le {c.date_fin:%d/%m/%Y} : renouveler, prolonger par avenant ou clore"))
        elif (c.date_fin - jour).days <= ALERTE_FIN:
            resultat.append(_orange(f"Se termine le {c.date_fin:%d/%m/%Y}"))
    resultat += [a for o in c.obligations.all() if (a := alerte_obligation(o, jour))]
    resultat += [_orange(f"Tranche {t.numero} bloquée : rapport attendu ou pièces à vérifier")
                 for t in c.tranches.all() if tranche_bloquee(t, jour)]
    return resultat


def alertes_partenaire(partenaire, jour):
    resultat = [_orange(f"Réserve à la diligence : {v.libelle}") for v in partenaire.verifications.all()
                if v.resultat == Verification.Resultat.RESERVE]
    if partenaire.etape == E.MISE_EN_OEUVRE:
        evaluations = list(partenaire.evaluations.all())
        signatures = [c.date_signature for c in partenaire.conventions.all() if c.date_signature]
        depuis = evaluations[-1].date if evaluations else min(signatures, default=None)
        if depuis and jour - depuis > timedelta(days=365):
            resultat.append(_orange("Évaluation annuelle à faire"))
    for c in partenaire.conventions.all():
        resultat += [{**a, 'texte': f"{c.reference} — {a['texte']}"} for a in alertes_convention(c, jour)]
    return resultat


# ─── Vue à 360° (M31-07) ─────────────────────────────────────────────────────

def vue360(partenaire, jour):
    conventions = list(partenaire.conventions.all())
    resultat = {
        'conventions': [{'id': c.id, 'reference': c.reference, 'objet': c.objet, 'type': c.get_type_display(),
                         'statut': c.get_statut_display(), 'montant': c.montant, 'date_fin': c.date_fin} for c in conventions],
        'obligations': [{'id': o.id, 'convention': c.reference, 'convention_id': c.id, 'libelle': o.libelle,
                         'type': o.get_type_display(), 'echeance': o.echeance, 'alerte': alerte_obligation(o, jour)}
                        for c in conventions if c.statut == C.SIGNEE for o in c.obligations.all() if not o.faite],
        'interactions': [{'id': i.id, 'date': i.date, 'type': i.get_type_display(), 'objet': i.objet}
                         for i in partenaire.interactions.all()[:10]],
        'montant_conventions': sum(c.montant for c in conventions if c.statut == C.SIGNEE),
        'bailleur': None,
    }
    b = partenaire.bailleur
    if b:
        financements = list(b.financements.select_related('programme', 'projet'))
        resultat['bailleur'] = {
            'nom': b.nom,
            'financements': [{'id': f.id, 'programme': f.programme.nom, 'projet': f.projet.intitule if f.projet else None,
                              'convention': f.convention_ref, 'prevu': f.montant_prevu, 'realise': f.montant_realise,
                              'statut': f.get_statut_display()} for f in financements],
            'total_prevu': sum(f.montant_prevu for f in financements),
            'total_realise': sum(f.montant_realise for f in financements),
            'propositions': [{'id': p.id, 'reference': p.reference, 'intitule': p.intitule, 'statut': p.get_statut_display()}
                             for p in b.propositions.all()],
            'opportunites': [{'id': o.id, 'reference': o.reference, 'intitule': o.intitule, 'statut': o.get_statut_display()}
                             for o in b.opportunites.all()],
            'risques': [{'id': r.id, 'reference': r.reference, 'intitule': r.intitule, 'statut': r.get_statut_display()}
                        for r in b.risques.all()],
        }
    return resultat
