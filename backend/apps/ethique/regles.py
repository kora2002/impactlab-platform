"""Règles du module Éthique (M21) : délais et circuit des alertes, droits d'accès, exclusion pour conflit d'intérêts,
campagne annuelle et statistiques anonymisées."""
import secrets
from datetime import date, timedelta

from django.contrib.auth import get_user_model
from django.contrib.auth.hashers import check_password
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from .models import Acces, Alerte, Declaration, Formation, Habilitation, Message, Reglage, Signature

# Délais du code : jours ouvrés, sauf l'enquête en jours calendaires
DELAI_ACCUSE, DELAI_RECEVABILITE, DELAI_ENQUETE, DELAI_REPONSE, DELAI_RECOURS = 3, 10, 60, 10, 15
ALPHABET = 'ABCDEFGHJKMNPQRSTUVWXYZ23456789'  # sans 0, O, 1, I ni L, faciles à confondre
CONSULTATION = 'Consultation'
ACCUSE = ("Nous avons bien reçu votre signalement. Il est traité en toute confidentialité par le référent éthique ; "
          "vous serez informé(e) ici de sa recevabilité.")
Statut = Alerte.Statut


def reglage():
    return Reglage.objects.get_or_create(pk=1)[0]


def nom(compte):
    return compte.get_full_name() or compte.username if compte else ''


def jours_ouvres(depart, n):
    """La date n jours ouvrés (du lundi au vendredi) après depart ; jours fériés non déduits."""
    jour = depart
    while n > 0:
        jour += timedelta(days=1)
        n -= jour.weekday() < 5
    return jour


# ─── Code secret du lanceur d'alerte ──────────────────────────────────────────

def nouveau_code():
    brut = ''.join(secrets.choice(ALPHABET) for _ in range(12))
    return f"{brut[:4]}-{brut[4:8]}-{brut[8:]}"


def normaliser(code):
    return ''.join(c for c in str(code or '').upper() if c.isalnum())


def retrouver(numero, code):
    """L'alerte de ce numéro si le code est le bon, sinon None (même réponse pour un numéro ou un code faux)."""
    alerte = Alerte.objects.filter(numero=str(numero or '').strip().upper()).first()
    return alerte if alerte and check_password(normaliser(code), alerte.code_hache) else None


# ─── Droits et journal ────────────────────────────────────────────────────────

def habilite(compte):
    return bool(compte and compte.is_authenticated and compte.is_active
                and Habilitation.objects.filter(compte=compte).exists())


def alertes_visibles(compte):
    """Les alertes d'un compte habilité, sauf celles où il est mis en cause (récusation)."""
    return Alerte.objects.exclude(mis_en_cause=compte) if habilite(compte) else Alerte.objects.none()


def destinataires(alerte):
    """Les habilités à prévenir pour cette alerte, sans les personnes qu'elle met en cause."""
    return (get_user_model().objects.filter(habilitation_ethique__isnull=False, is_active=True)
            .exclude(pk__in=alerte.mis_en_cause.values('pk')))


def journal(alerte, compte, action):
    """Inscrit l'accès ; une consultation répétée par le même compte dans les 10 minutes n'est notée qu'une fois."""
    if action == CONSULTATION and alerte.acces.filter(
            compte=compte, action=CONSULTATION, date__gte=timezone.now() - timedelta(minutes=10)).exists():
        return
    Acces.objects.create(alerte=alerte, compte=compte, action=action)


# ─── Délais ───────────────────────────────────────────────────────────────────

def echeance(alerte):
    """(libellé, date, due par le référent) de la prochaine échéance de l'alerte, ou None une fois close."""
    a = alerte
    if a.statut == Statut.RECUE:
        return "Accusé de réception", jours_ouvres(a.date_reception, DELAI_ACCUSE), True
    if a.statut == Statut.ACCUSEE:
        return "Décision de recevabilité", jours_ouvres(a.date_reception, DELAI_RECEVABILITE), True
    if a.statut == Statut.ENQUETE:
        return "Conclusions de l'enquête", a.date_recevabilite + timedelta(days=DELAI_ENQUETE), True
    if a.statut == Statut.CONCLUE:
        return "Fin du droit de réponse", jours_ouvres(a.date_conclusions, DELAI_REPONSE), False
    if a.statut == Statut.DECIDEE:
        return "Fin du délai de recours", jours_ouvres(a.date_decision, DELAI_RECOURS), False
    return None


def en_retard(alerte, jour=None):
    e = echeance(alerte)
    return bool(e and e[2] and (jour or date.today()) > e[1])


# ─── Circuit ──────────────────────────────────────────────────────────────────

def _texte(donnees, cle):
    return str(donnees.get(cle) or '').strip()


def _exiger(alerte, *statuts):
    if alerte.statut not in statuts:
        raise ValidationError(f"Action impossible : l'alerte est « {alerte.get_statut_display().lower()} ».")


def accuser(alerte, compte, donnees):
    _exiger(alerte, Statut.RECUE)
    alerte.statut, alerte.date_accuse = Statut.ACCUSEE, date.today()
    alerte.save(update_fields=['statut', 'date_accuse'])
    Message.objects.create(alerte=alerte, auteur=compte, texte=_texte(donnees, 'texte') or ACCUSE)
    return "Accusé de réception"


def statuer(alerte, compte, donnees):
    _exiger(alerte, Statut.ACCUSEE)
    recevable, motif = donnees.get('recevable') in (True, 'true', '1', 1), _texte(donnees, 'motif')
    if not recevable and not motif:
        raise ValidationError("Motivez l'irrecevabilité.")
    alerte.recevable, alerte.date_recevabilite, alerte.motif_recevabilite = recevable, date.today(), motif
    alerte.statut = Statut.ENQUETE if recevable else Statut.CLOSE
    alerte.date_cloture = None if recevable else date.today()
    alerte.save()
    return "Alerte déclarée recevable" if recevable else "Alerte déclarée irrecevable et close"


def conclure(alerte, compte, donnees):
    _exiger(alerte, Statut.ENQUETE)
    conclusions, sanction, niveau = _texte(donnees, 'conclusions'), _texte(donnees, 'sanction'), donnees.get('niveau')
    if not conclusions:
        raise ValidationError("Rédigez les conclusions de l'enquête.")
    niveau = str(niveau or '').strip() or None
    if niveau is not None and niveau not in [str(n) for n in Alerte.Niveau.values]:
        raise ValidationError("Le niveau de faute va de 1 à 5.")
    if sanction and niveau is None:
        raise ValidationError("Une sanction suppose des faits établis : indiquez le niveau de faute.")
    alerte.conclusions, alerte.niveau, alerte.sanction = conclusions, niveau and int(niveau), sanction
    alerte.statut, alerte.date_conclusions = Statut.CONCLUE, date.today()
    alerte.save()
    return "Conclusions rendues"


def decider(alerte, compte, donnees):
    _exiger(alerte, Statut.CONCLUE)
    decision = _texte(donnees, 'decision')
    if not decision:
        raise ValidationError("Rédigez la décision.")
    if 'reponse' in donnees:
        alerte.reponse = _texte(donnees, 'reponse')
    fin = jours_ouvres(alerte.date_conclusions, DELAI_REPONSE)
    if not alerte.reponse and date.today() <= fin:
        raise ValidationError(f"La personne mise en cause peut répondre jusqu'au {fin:%d/%m/%Y} : "
                              "notez sa réponse ou attendez la fin du délai.")
    alerte.decision, alerte.statut, alerte.date_decision = decision, Statut.DECIDEE, date.today()
    alerte.save()
    return "Décision prise"


def former_recours(alerte, compte, donnees):
    _exiger(alerte, Statut.DECIDEE)
    recours, fin = _texte(donnees, 'recours'), jours_ouvres(alerte.date_decision, DELAI_RECOURS)
    if alerte.date_recours:
        raise ValidationError("Un recours est déjà enregistré.")
    if not recours:
        raise ValidationError("Décrivez le recours.")
    if date.today() > fin:
        raise ValidationError(f"Le délai de recours a expiré le {fin:%d/%m/%Y}.")
    alerte.recours, alerte.date_recours = recours, date.today()
    alerte.save(update_fields=['recours', 'date_recours'])
    return "Recours enregistré"


def clore(alerte, compte, donnees):
    _exiger(alerte, Statut.DECIDEE)
    issue, fin = _texte(donnees, 'issue'), jours_ouvres(alerte.date_decision, DELAI_RECOURS)
    if alerte.date_recours and not issue:
        raise ValidationError("Indiquez l'issue du recours avant de clore.")
    if not alerte.date_recours and date.today() <= fin:
        raise ValidationError(f"Le délai de recours court jusqu'au {fin:%d/%m/%Y} : la clôture attend sa fin.")
    alerte.issue_recours, alerte.statut, alerte.date_cloture = issue, Statut.CLOSE, date.today()
    alerte.save()
    return "Alerte close"


ACTIONS = {'accuser': accuser, 'statuer': statuer, 'conclure': conclure, 'decider': decider,
           'recours': former_recours, 'clore': clore}


# ─── Conflits d'intérêts ──────────────────────────────────────────────────────

def conflit(compte=None, mandat=None, **objet):
    """La déclaration ponctuelle qui écarte ce compte ou ce mandataire de cet objet (resolution, fournisseur,
    intervenant), s'il y en a une."""
    return Declaration.objects.filter(type=Declaration.Type.PONCTUELLE, compte=compte, mandat=mandat, **objet).first()


# ─── Campagne et statistiques ─────────────────────────────────────────────────

def campagne(annee):
    """Signatures, déclarations annuelles et formations PEAS de l'année, compte actif par compte."""
    comptes = get_user_model().objects.filter(is_active=True).order_by('last_name', 'first_name', 'username')
    signes = {(s.compte_id, s.document): s.date for s in Signature.objects.filter(annee=annee)}
    declarants = set(Declaration.objects.filter(type=Declaration.Type.ANNUELLE, annee=annee, compte__isnull=False)
                     .values_list('compte_id', flat=True))
    formes = set(Formation.objects.filter(theme=Formation.Theme.PEAS, date__year=annee).values_list('compte_id', flat=True))
    lignes = [{'compte': c.id, 'nom': nom(c), 'role': c.get_role_display(),
               'code': signes.get((c.id, 'code')), 'peas': signes.get((c.id, 'peas')),
               'declaration': c.id in declarants, 'formation_peas': c.id in formes} for c in comptes]

    def part(cle):
        return round(100 * sum(1 for ligne in lignes if ligne[cle]) / len(lignes)) if lignes else None

    return {'annee': annee, 'comptes': len(lignes), 'lignes': lignes,
            'taux': {cle: part(cle) for cle in ('code', 'peas', 'declaration', 'formation_peas')}}


def statistiques(annee):
    """Chiffres anonymisés des alertes reçues dans l'année : ni numéro ni nom."""
    alertes = list(Alerte.objects.filter(date_reception__year=annee))

    def compter(champ, choix):
        return [{'cle': cle, 'libelle': libelle, 'nombre': sum(1 for a in alertes if getattr(a, champ) == cle)}
                for cle, libelle in choix]

    def moyenne(valeurs):
        return round(sum(valeurs) / len(valeurs), 1) if valeurs else None

    return {
        'annee': annee, 'total': len(alertes),
        'categories': compter('categorie', Alerte.Categorie.choices),
        'statuts': compter('statut', Alerte.Statut.choices),
        'niveaux': compter('niveau', Alerte.Niveau.choices),
        'irrecevables': sum(1 for a in alertes if a.recevable is False),
        'en_retard': sum(1 for a in alertes if en_retard(a)),
        'delai_accuse': moyenne([(a.date_accuse - a.date_reception).days for a in alertes if a.date_accuse]),
        'delai_traitement': moyenne([(a.date_cloture - a.date_reception).days for a in alertes if a.date_cloture]),
    }
