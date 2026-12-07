from collections import defaultdict

from django.db.models import Q, Sum

from .models import Affectation, Pointage, Reglage


def reglage():
    return Reglage.objects.get_or_create(pk=1)[0]


def _mois(jour):
    return (jour.year, jour.month)


def fenetre(jour):
    """Les douze derniers mois, mois en cours compris, du plus ancien au plus récent."""
    annee, mois = jour.year, jour.month
    return [((annee * 12 + mois - 1 - recul) // 12, (annee * 12 + mois - 1 - recul) % 12 + 1) for recul in range(11, -1, -1)]


def alertes(indemnites, jour, regl):
    """Risque de requalification en contrat de travail (M14-04) : indemnités élevées sur un mois, ou régulières."""
    totaux = defaultdict(int)
    for indemnite in indemnites:
        totaux[_mois(indemnite.date)] += indemnite.montant
    mois = fenetre(jour)
    resultat = []
    eleves = [m for m in mois if totaux[m] >= regl.seuil_mensuel]
    if eleves:
        annee, numero = eleves[-1]
        seuil = f"{regl.seuil_mensuel:,}".replace(",", " ")
        resultat.append({"type": "montant", "libelle": f"{len(eleves)} mois à {seuil} FCFA d'indemnités ou plus, le dernier en {numero:02d}/{annee}"})
    serie = plus_longue = 0
    for m in mois:
        serie = serie + 1 if totaux[m] else 0
        plus_longue = max(plus_longue, serie)
    if plus_longue >= regl.seuil_mois:
        resultat.append({"type": "frequence", "libelle": f"Indemnités versées {plus_longue} mois de suite"})
    return resultat


def valorisation(du, au):
    """Heures × taux figé au pointage (M14-05), par projet ; les heures sans affectation forment leur propre ligne."""
    lignes = {}
    for p in Pointage.objects.filter(date__range=(du, au)).select_related('affectation__projet'):
        projet = p.affectation.projet if p.affectation_id else None
        ligne = lignes.setdefault(projet.id if projet else None, {"projet": projet.id if projet else None, "code": projet.code if projet else None,
                                                                   "heures": 0, "valeur": 0, "benevoles": set()})
        ligne["heures"] += p.heures
        ligne["valeur"] += p.heures * p.taux
        ligne["benevoles"].add(p.benevole_id)
    resultat = [{**l, "heures": float(l["heures"]), "valeur": round(l["valeur"]), "benevoles": len(l["benevoles"])}
                for l in sorted(lignes.values(), key=lambda l: (l["code"] is None, l["code"] or ""))]
    return {"du": du, "au": au, "lignes": resultat, "heures": sum(l["heures"] for l in resultat), "valeur": sum(l["valeur"] for l in resultat)}


def attestation(benevole, du, au):
    affectations = (Affectation.objects.filter(benevole=benevole, debut__lte=au).filter(Q(fin__isnull=True) | Q(fin__gte=du))
                    .select_related('projet', 'activite'))
    heures = benevole.pointages.filter(date__range=(du, au)).aggregate(t=Sum('heures'))['t'] or 0
    return {"du": du, "au": au, "affectations": list(affectations), "heures": float(heures)}
