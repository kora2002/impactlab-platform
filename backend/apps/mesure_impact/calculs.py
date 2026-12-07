"""Calculs de la mesure d'impact (M26) : programmation des enquêtes, taux, courbes, différence de différences, coût complet, SROI."""
from collections import defaultdict

from django.db.models import DecimalField, F, Max, Q, Sum

from apps.benevoles.models import Pointage
from apps.comptabilite.models import Ecriture, Ventilation
from apps.dons.models import Don
from apps.inclusion import calculs as inclusion
from apps.risques.calculs import ajouter_mois

from .models import Enquete, Parametres, Reglage, Resultat, Suivi

VAGUES = [v.value for v in Enquete.Vague]
SUIVIES = VAGUES[1:]                                   # 12, 24, 36 : la référence ne compte pas comme suivi
EN_EMPLOI = {Enquete.Emploi.SALARIE, Enquete.Emploi.AUTO_EMPLOI}
CRITERES = ("sexe", "age", "handicap", "vulnerabilite")
R = Enquete.Statut.REPONDUE


def reglage():
    return Reglage.objects.get_or_create(pk=1)[0]


def parametres(projet):
    return Parametres.objects.get_or_create(projet=projet)[0]


# ─── Programmation ────────────────────────────────────────────────────────────

def date_sortie(inscription, projet):
    """Dernière sortie d'étape, sinon fin de la cohorte, sinon fin du projet."""
    derniere = inscription.progressions.aggregate(d=Max('date_sortie'))['d']
    return derniere or inscription.cohorte.date_fin or projet.date_fin


def dates_prevues(sortie):
    return {vague: ajouter_mois(sortie, vague) for vague in VAGUES}


def programmer(projet, cohorte):
    """Suit les inscriptions validées (groupe suivi) et rejetées (comparaison) de la cohorte ; renvoie les comptes."""
    groupes = {'validee': Suivi.Groupe.SUIVI, 'rejetee': Suivi.Groupe.COMPARAISON}
    deja = set(projet.suivis_impact.values_list('beneficiaire_id', flat=True))
    comptes = {'suivis': 0, 'comparaison': 0, 'deja_suivis': 0, 'sans_date': 0}
    for inscription in cohorte.inscriptions.filter(statut__in=groupes).select_related('cohorte'):
        if inscription.beneficiaire_id in deja:
            comptes['deja_suivis'] += 1
            continue
        sortie = date_sortie(inscription, projet)
        if not sortie:
            comptes['sans_date'] += 1
            continue
        groupe = groupes[inscription.statut]
        suivi = Suivi.objects.create(projet=projet, beneficiaire_id=inscription.beneficiaire_id, cohorte=cohorte,
                                     groupe=groupe, date_sortie=sortie)
        Enquete.objects.bulk_create(Enquete(suivi=suivi, vague=v, date_prevue=d) for v, d in dates_prevues(sortie).items())
        comptes['suivis' if groupe == Suivi.Groupe.SUIVI else 'comparaison'] += 1
    return comptes


def recaler(suivi):
    """Après un changement de date de sortie : seules les enquêtes encore à faire bougent."""
    prevues = dates_prevues(suivi.date_sortie)
    for enquete in suivi.enquetes.filter(statut=Enquete.Statut.A_FAIRE):
        enquete.date_prevue = prevues[enquete.vague]
        enquete.save(update_fields=['date_prevue'])


# ─── États et taux ────────────────────────────────────────────────────────────

def etat(enquete, jour):
    if enquete.statut != Enquete.Statut.A_FAIRE:
        return enquete.statut
    return 'a_relancer' if enquete.date_prevue <= jour else 'a_venir'


def taux(enquetes, jour):
    """Par vague : échues, répondues, taux de réponse et attrition, en %."""
    lignes = []
    for vague in VAGUES:
        echues = [e for e in enquetes if e.vague == vague and e.date_prevue <= jour]
        repondues = sum(e.statut == R for e in echues)
        t = round(100 * repondues / len(echues)) if echues else None
        lignes.append({'vague': vague, 'echues': len(echues), 'repondues': repondues,
                       'taux_reponse': t, 'attrition': None if t is None else 100 - t})
    return lignes


# ─── Courbes et désagrégation ─────────────────────────────────────────────────

def _moyenne(valeurs):
    valeurs = [v for v in valeurs if v is not None]
    return round(sum(valeurs) / len(valeurs)) if valeurs else None


def _part(oui, total):
    return round(100 * oui / total) if total else None


def point(reponses):
    """Indicateurs d'une vague sur des enquêtes répondues."""
    actives = [e.entreprise_active for e in reponses if e.entreprise_active is not None]
    return {'effectif': len(reponses),
            'taux_emploi': _part(sum(e.emploi in EN_EMPLOI for e in reponses), len(reponses)),
            'revenu_moyen': _moyenne([e.revenu_mensuel for e in reponses]),
            'taux_entreprises_actives': _part(sum(actives), len(actives)),
            'emplois_crees': sum(e.emplois_crees or 0 for e in reponses)}


def modalites(suivi):
    """Modalité de chaque critère de désagrégation pour un bénéficiaire, à sa date de sortie."""
    situation = inclusion.situation(suivi.beneficiaire, suivi.date_sortie)
    oui_non = lambda v: 'inconnu' if v is None else 'oui' if v else 'non'  # noqa: E731
    return {'sexe': situation['genre'] or 'inconnu', 'age': inclusion.tranche_age(situation['age']),
            'handicap': oui_non(situation['handicap']), 'vulnerabilite': oui_non(situation['vulnerable'])}


def courbes(suivis, critere=None):
    """Points par vague du groupe suivi ; avec un critère, une série par modalité."""
    series = defaultdict(lambda: defaultdict(list))
    for suivi in suivis:
        if suivi.groupe != Suivi.Groupe.SUIVI:
            continue
        cle = modalites(suivi)[critere] if critere else 'ensemble'
        for enquete in suivi.enquetes.all():
            if enquete.statut == R:
                series[cle][enquete.vague].append(enquete)
    return {cle: [{'vague': v, **point(par_vague.get(v, []))} for v in VAGUES] for cle, par_vague in sorted(series.items())}


def difference_de_differences(suivis):
    """Par vague de suivi, en panel : variation moyenne du groupe suivi moins celle du groupe de comparaison."""
    paires = defaultdict(lambda: defaultdict(list))     # vague → groupe → [(référence, vague)]
    for suivi in suivis:
        reponses = {e.vague: e for e in suivi.enquetes.all() if e.statut == R}
        if 0 not in reponses:
            continue
        for vague in SUIVIES:
            if vague in reponses:
                paires[vague][suivi.groupe].append((reponses[0], reponses[vague]))

    def variation(couples, mesure):
        valeurs = [mesure(apres) - mesure(avant) for avant, apres in couples
                   if mesure(avant) is not None and mesure(apres) is not None]
        return sum(valeurs) / len(valeurs) if valeurs else None

    revenu = lambda e: e.revenu_mensuel                       # noqa: E731
    emploi = lambda e: 100 if e.emploi in EN_EMPLOI else 0    # noqa: E731
    lignes = []
    for vague in SUIVIES:
        ligne = {'vague': vague, 'paires_suivi': len(paires[vague]['suivi']), 'paires_comparaison': len(paires[vague]['comparaison'])}
        for nom, mesure in (('revenu', revenu), ('emploi', emploi)):
            traite, temoin = variation(paires[vague]['suivi'], mesure), variation(paires[vague]['comparaison'], mesure)
            ligne[nom] = None if traite is None or temoin is None else round(traite - temoin)
        lignes.append(ligne)
    return lignes


# ─── Quantités, coûts et ratios ───────────────────────────────────────────────

def quantites(suivis):
    """Dernière réponse de suivi (12, 24 ou 36 mois) de chaque bénéficiaire du groupe suivi."""
    q = {'beneficiaires': 0, 'emploi': 0, 'entreprises': 0, 'entreprises_3_ans': 0, 'emplois': 0, 'financements_leves': 0}
    for suivi in suivis:
        if suivi.groupe != Suivi.Groupe.SUIVI:
            continue
        q['beneficiaires'] += 1
        reponses = [e for e in suivi.enquetes.all() if e.statut == R and e.vague in SUIVIES]
        if not reponses:
            continue
        derniere = max(reponses, key=lambda e: e.vague)
        q['emploi'] += derniere.emploi in EN_EMPLOI
        q['entreprises'] += derniere.entreprise_active is True
        q['entreprises_3_ans'] += derniere.vague == 36 and derniere.entreprise_active is True
        q['emplois'] += derniere.emplois_crees or 0
        q['financements_leves'] += derniere.financements_leves or 0
    return q


def cout_complet(projet, taux_structure):
    """Coûts directs de l'analytique (classe 6, écritures validées, tous exercices) + structure + contributions en nature."""
    ventilations = Ventilation.objects.filter(projet=projet, ligne_ecriture__ecriture__statut=Ecriture.Statut.VALIDEE,
                                              ligne_ecriture__compte__classe=6).aggregate(
        debit=Sum('montant', filter=Q(ligne_ecriture__debit__gt=0)), credit=Sum('montant', filter=Q(ligne_ecriture__credit__gt=0)))
    directs = (ventilations['debit'] or 0) - (ventilations['credit'] or 0)
    structure = round(directs * taux_structure / 100)
    dons = Don.objects.filter(projet=projet, forme=Don.Forme.NATURE, statut=Don.Statut.VALIDE).aggregate(t=Sum('montant'))['t'] or 0
    heures = Pointage.objects.filter(affectation__projet=projet).aggregate(t=Sum(F('heures') * F('taux'), output_field=DecimalField()))['t'] or 0
    nature = dons + round(heures)
    return {'directs': directs, 'structure': structure, 'dons_nature': dons, 'benevolat': round(heures),
            'nature': nature, 'total': directs + structure + nature}


def ratios(cout, q):
    division = lambda n: round(cout / n) if cout and n else None  # noqa: E731
    return {'par_beneficiaire': division(q['beneficiaires']), 'par_personne_inseree': division(q['emploi']),
            'par_entreprise_active': division(q['entreprises']), 'par_entreprise_active_3_ans': division(q['entreprises_3_ans']),
            'par_emploi_cree': division(q['emplois'])}


# ─── Carte d'impact et SROI ───────────────────────────────────────────────────

def quantite_brute(resultat, q):
    return resultat.quantite or 0 if resultat.source == Resultat.Source.SAISIE else q[resultat.source]


def valeur_actuelle(resultat, brute, p):
    """Impact net monétisé, dégressif et actualisé sur la durée des paramètres."""
    pc = lambda v: float(v) / 100  # noqa: E731
    net = brute * (1 - pc(p.aubaine)) * (1 - pc(p.deplacement)) * (1 - pc(p.attribution))
    return sum(net * resultat.valeur.valeur * (1 - pc(p.degressivite)) ** (n - 1) / (1 + pc(p.actualisation)) ** n
               for n in range(1, p.duree + 1)), net


def indicateurs(va, cout, leves):
    if not cout:
        return {'va': round(va), 'roi': None, 'sroi': None, 'van': None, 'levier': None}
    return {'va': round(va), 'roi': round((va - cout) / cout, 2), 'sroi': round(va / cout, 2),
            'van': round(va - cout), 'levier': round(leves / cout, 2)}


def carte(projet, p, q, cout, ecart):
    lignes, va = [], 0.0
    for resultat in projet.resultats_impact.select_related('valeur'):
        brute = quantite_brute(resultat, q)
        valeur, net = valeur_actuelle(resultat, brute, p)
        va += valeur
        lignes.append({'id': resultat.id, 'libelle': resultat.libelle, 'source': resultat.source,
                       'source_libelle': resultat.get_source_display(), 'quantite': resultat.quantite, 'brute': brute,
                       'nette': round(net, 1), 'valeur': resultat.valeur_id, 'valeur_libelle': resultat.valeur.libelle,
                       'valeur_unitaire': resultat.valeur.valeur, 'unite': resultat.valeur.unite,
                       'valeur_source': resultat.valeur.source, 'date_source': resultat.valeur.date_source, 'va': round(valeur)})
    e = float(ecart) / 100
    scenarios = [{'scenario': nom, **indicateurs(va * f, cout, q['financements_leves'])}
                 for nom, f in (('bas', 1 - e), ('central', 1), ('haut', 1 + e))]
    return lignes, scenarios


# ─── Synthèses ────────────────────────────────────────────────────────────────

def suivis_de(projet):
    return list(projet.suivis_impact.select_related('beneficiaire', 'beneficiaire__profil_inclusion')
                .prefetch_related('enquetes', 'beneficiaire__profil_inclusion__criteres'))


def economie(projet, suivis, r):
    """Coût, quantités, ratios, carte d'impact et scénarios d'un projet."""
    p, q = parametres(projet), quantites(suivis)
    cout = cout_complet(projet, r.taux_structure)
    lignes, scenarios = carte(projet, p, q, cout['total'], r.ecart_scenarios)
    return {'parametres': p, 'quantites': q, 'cout': cout, 'ratios': ratios(cout['total'], q),
            'carte': lignes, 'scenarios': scenarios}


def axes_de(projet):
    return sorted({(a.axe.numero, a.axe.libelle) for a in projet.actions.all()})


def ligne_comparaison(projet, r):
    eco = economie(projet, suivis_de(projet), r)
    central, cout, q = eco['scenarios'][1], eco['cout']['total'], eco['quantites']
    return {'projet': projet.id, 'code': projet.code, 'intitule': projet.intitule, 'programme': projet.programme.nom,
            'axes': [f"Axe {n} — {libelle}" for n, libelle in axes_de(projet)], 'cout': cout,
            'beneficiaires': q['beneficiaires'], 'emplois': q['emplois'], 'par_beneficiaire': eco['ratios']['par_beneficiaire'],
            'par_emploi_cree': eco['ratios']['par_emploi_cree'], 'va': central['va'], 'sroi': central['sroi'],
            'roi': central['roi'], 'emplois_par_million': round(q['emplois'] * 1_000_000 / cout, 2) if cout else None}


def regrouper(lignes, cle):
    groupes = defaultdict(lambda: {'cout': 0, 'va': 0, 'beneficiaires': 0, 'emplois': 0, 'projets': 0})
    for ligne in lignes:
        for nom in (ligne[cle] if isinstance(ligne[cle], list) else [ligne[cle]]) or ['Sans axe']:
            g = groupes[nom]
            for champ in ('cout', 'va', 'beneficiaires', 'emplois'):
                g[champ] += ligne[champ]
            g['projets'] += 1
    return [{'nom': nom, **g, 'sroi': round(g['va'] / g['cout'], 2) if g['cout'] else None} for nom, g in sorted(groupes.items())]


def comparaison(projets, r):
    lignes = [ligne_comparaison(p, r) for p in projets]
    return {'projets': lignes, 'programmes': regrouper(lignes, 'programme'), 'axes': regrouper(lignes, 'axes')}
