"""Règles du module Entités (M22) : arborescence, nomination et équipe, cloisonnement par entité, conversion en FCFA et
tableau comparatif consolidé au siège."""
from collections import defaultdict

from django.db.models import Count, Sum

from apps.mesure_impact.models import Suivi
from apps.notifications.services import notifier
from apps.projets.models import Projet

from .models import Affectation, Entite

T = Entite.Type
COPIES = ('devise', 'taux_fcfa', 'seuil_caisse', 'seuil_validation')  # ce qu'une installation reprend de son modèle


def nom(compte):
    return (compte.get_full_name() or compte.username) if compte else ''


def sous_entites(entite):
    """Les identifiants de l'entité et de toutes celles qui lui sont rattachées, à tout niveau."""
    enfants = defaultdict(list)
    for pk, parent in Entite.objects.values_list('pk', 'parent'):
        enfants[parent].append(pk)
    ids, a_voir = {entite.pk}, [entite.pk]
    while a_voir:
        for pk in enfants[a_voir.pop()]:
            if pk not in ids:
                ids.add(pk)
                a_voir.append(pk)
    return ids


# ─── Cloisonnement (M22-04) ───────────────────────────────────────────────────

def perimetre(compte):
    """None : le compte voit tout (Direction, siège, compte sans affectation) ; sinon les entités qu'il voit :
    la sienne et celles qui lui sont rattachées."""
    affectation = Affectation.objects.filter(compte=compte).select_related('entite').first()
    if compte.role == 'direction' or affectation is None or affectation.entite.type == T.SIEGE:
        return None
    return sous_entites(affectation.entite)


def entites_visibles(compte):
    ids = perimetre(compte)
    entites = Entite.objects.select_related('parent', 'responsable')
    return entites if ids is None else entites.filter(pk__in=ids)


def projets_visibles(compte):
    ids = perimetre(compte)
    return Projet.objects.all() if ids is None else Projet.objects.filter(entite__in=ids)


# ─── Devise locale (M22-03) ───────────────────────────────────────────────────

def en_fcfa(montant, entite):
    return round(montant * entite.taux_fcfa)


def en_devise_locale(montant_fcfa, entite):
    return round(montant_fcfa / entite.taux_fcfa)


# ─── Nomination et équipe ─────────────────────────────────────────────────────

def responsable_ailleurs(compte, pk):
    """L'entité, autre que celle-ci (pk vide à l'installation), dont ce compte est déjà responsable."""
    return Entite.objects.filter(responsable=compte).exclude(pk=pk).first()


def affecter(compte, entite):
    Affectation.objects.update_or_create(compte=compte, defaults={'entite': entite})


def nommer(entite, auteur):
    """Le responsable nommé rejoint l'équipe de son entité et en est averti."""
    affecter(entite.responsable, entite)
    notifier([entite.responsable], f"Nomination : responsable de {entite.nom}",
             f"Vous êtes nommé(e) responsable de l'entité {entite.nom} ({entite.get_type_display().lower()}).",
             lien=f"/entites/{entite.pk}", sauf=auteur)


# ─── Tableau comparatif et consolidation (M22-05) ─────────────────────────────

def comparatif(compte):
    """Une ligne par entité visible (projets, budget, bénéficiaires suivis, équipe) et le total consolidé en FCFA.
    Les budgets des projets sont saisis en FCFA ; la devise locale en donne l'équivalent."""
    projets = projets_visibles(compte)
    entites = list(entites_visibles(compte))
    par_entite = {l['entite']: l for l in projets.order_by().values('entite').annotate(nombre=Count('id'), budget=Sum('budget'))}
    suivis = Suivi.objects.filter(projet__in=projets).order_by()
    beneficiaires = dict(suivis.values('projet__entite').annotate(n=Count('beneficiaire', distinct=True))
                         .values_list('projet__entite', 'n'))
    equipes = dict(Affectation.objects.filter(entite__in=entites).order_by().values('entite').annotate(n=Count('id'))
                   .values_list('entite', 'n'))

    def ligne(entite, pk, libelle):
        budget = (par_entite.get(pk) or {}).get('budget') or 0
        return {'id': pk, 'nom': libelle, 'type_libelle': entite.get_type_display() if entite else '',
                'devise': entite.devise if entite else 'XOF', 'projets': (par_entite.get(pk) or {}).get('nombre', 0),
                'budget_fcfa': budget, 'budget_local': en_devise_locale(budget, entite) if entite else budget,
                'beneficiaires': beneficiaires.get(pk, 0), 'equipe': equipes.get(pk, 0)}

    lignes = [ligne(e, e.pk, e.nom) for e in entites]
    if None in par_entite:  # seuls ceux qui voient tout voient les projets non rattachés
        lignes.append(ligne(None, None, 'Projets non rattachés'))
    total = {'projets': sum(l['projets'] for l in lignes), 'budget_fcfa': sum(l['budget_fcfa'] for l in lignes),
             'beneficiaires': suivis.values('beneficiaire').distinct().count(), 'equipe': sum(l['equipe'] for l in lignes)}
    return {'lignes': lignes, 'total': total}
