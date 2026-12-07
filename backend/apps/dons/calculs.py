from django.db.models import Sum

from apps.comptabilite.models import Encaissement, Recette

from .models import Don, Reglage

S, F = Don.Statut, Don.Forme
FIGES = ('donateur', 'date', 'forme', 'montant', 'projet', 'programme')  # ne changent plus après le contrôle


def seuil():
    return Reglage.objects.get_or_create(pk=1)[0].seuil_alerte


def _total(dons):
    return dons.aggregate(t=Sum('montant'))['t'] or 0


def _valider(don, utilisateur):
    """Un don financier validé devient une recette de nature « don » que les Finances encaissent (M13-05)."""
    don.statut = S.VALIDE
    if don.forme == F.FINANCIER and not don.recette_id:
        don.recette = Recette.objects.create(nature=Recette.Nature.DON, tiers=str(don.donateur)[:200], libelle=f"Don {don.numero}",
                                             projet=don.projet, montant=don.montant, echeance=don.date, auteur=utilisateur)
    don.save()


def enregistrer(don, utilisateur):
    """Après la saisie : sous le seuil d'alerte, le don est validé tout de suite ; sinon il attend la Direction (M13-07)."""
    if don.montant < seuil():
        _valider(don, utilisateur)
    return don


def controler(don, decision, utilisateur, jour, note=""):
    """Décision de la Direction sur un don à vérifier. ValueError si elle est impossible."""
    if don.statut != S.A_VERIFIER:
        raise ValueError("Ce don a déjà été contrôlé.")
    note = (note or "").strip()
    if decision == "refuser" and not note:
        raise ValueError("Le motif du refus est obligatoire.")
    don.note_controle, don.controle_par, don.controle_le = note, utilisateur, jour
    if decision == "valider":
        _valider(don, utilisateur)
    else:
        don.statut = S.REFUSE
        don.save()
    return don


def registre(annee, donateur=None):
    """Dons validés de l'année, dans l'ordre du registre du manuel (M13-06)."""
    dons = Don.objects.filter(statut=S.VALIDE, date__year=annee).select_related('donateur', 'projet', 'programme')
    return (dons.filter(donateur=donateur) if donateur else dons).order_by('date', 'id')


def attestation(donateur, annee):
    dons = registre(annee, donateur)
    return {"annee": annee, "dons": list(dons), "financier": _total(dons.filter(forme=F.FINANCIER)),
            "nature": _total(dons.filter(forme=F.NATURE))}


def fonds_affectes():
    """Par projet, depuis le début : dons financiers validés, part encaissée, valorisation des dons en nature."""
    lignes = {}
    for don in Don.objects.filter(statut=S.VALIDE, projet__isnull=False).select_related('projet'):
        ligne = lignes.setdefault(don.projet_id, {"projet": don.projet_id, "code": don.projet.code, "intitule": don.projet.intitule,
                                                  "financier": 0, "encaisse": 0, "nature": 0})
        ligne["financier" if don.forme == F.FINANCIER else "nature"] += don.montant
    encaisse = (Encaissement.objects.filter(recette__don__statut=S.VALIDE, recette__don__projet__isnull=False)
                .values('recette__don__projet').annotate(t=Sum('montant')))
    for e in encaisse:
        lignes[e['recette__don__projet']]["encaisse"] = e['t']
    return sorted(lignes.values(), key=lambda l: l["code"])


def synthese(annee):
    valides = Don.objects.filter(statut=S.VALIDE, date__year=annee)
    return {"annee": annee, "financier": _total(valides.filter(forme=F.FINANCIER)), "nature": _total(valides.filter(forme=F.NATURE)),
            "donateurs": valides.values('donateur').distinct().count(),
            "a_verifier": Don.objects.filter(statut=S.A_VERIFIER).count(), "seuil": seuil(), "fonds_affectes": fonds_affectes()}
