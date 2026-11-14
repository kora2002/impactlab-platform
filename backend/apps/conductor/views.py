from datetime import date

import openpyxl
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from openpyxl.styles import Font, PatternFill
from rest_framework import generics, status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.users.permissions import LectureResponsableEcritureMERL

from . import indicateurs
from .donnees import charger
from .importer import COLONNES, LIBELLES, entetes_modele, importer, table_depuis_nom
from .lecture import cle, date_ as lire_date
from .models import CibleCohorte, Doublon, ImportConductor, JeuneLeader, JeunePair, PresenceJour, ReleveKPI
from .serializers import CibleCohorteSerializer

PAR_PAGE = 50
ROLES_DONNEES_PERSONNELLES = ('direction', 'merl')


def rounds_connus():
    return sorted(set(CibleCohorte.objects.values_list('round', flat=True))
                  | set(ImportConductor.objects.values_list('round', flat=True)))


def round_demande(request):
    """Round passé en paramètre, sinon celui du dernier import, sinon le dernier qui a des cibles."""
    demande = request.query_params.get('round')
    if demande:
        return demande
    dernier = ImportConductor.objects.first()
    if dernier:
        return dernier.round
    connus = rounds_connus()
    return connus[-1] if connus else ''


class VueConductor(APIView):
    permission_classes = [LectureResponsableEcritureMERL]


class RoundsView(VueConductor):
    """GET /api/conductor/rounds/"""
    def get(self, request):
        return Response({'rounds': rounds_connus(), 'courant': round_demande(request)})


class SyntheseView(VueConductor):
    """GET /api/conductor/synthese/?round="""
    def get(self, request):
        donnees = charger(round_demande(request))
        return Response({**indicateurs.synthese(donnees), 'controles': indicateurs.controles(donnees)})


class ClassementJLView(VueConductor):
    """GET /api/conductor/jl/?round="""
    def get(self, request):
        return Response(indicateurs.classement(charger(round_demande(request))))


class FicheJLView(VueConductor):
    """GET /api/conductor/jl/<id>/"""
    def get(self, request, pk):
        jl = get_object_or_404(JeuneLeader, pk=pk)
        # le nom du JL peut être écrit autrement dans la présence quotidienne (casse, apostrophe)
        noms = [nom for nom in PresenceJour.objects.filter(round=jl.round)
                .values_list('nom_jl', flat=True).distinct() if cle(nom) == cle(jl.nom)]
        seances = PresenceJour.objects.filter(round=jl.round, nom_jl__in=noms).values_list('date', 'present')
        fiche = indicateurs.fiche_jl(charger(jl.round), jl.pk, seances)
        if request.user.role not in ROLES_DONNEES_PERSONNELLES:
            fiche['identite']['email'] = None
        return Response(fiche)


class ListeJPView(VueConductor):
    """GET /api/conductor/jp/?round=&q=&jl=&statut=&alerte=1&page="""
    def get(self, request):
        donnees = indicateurs.preparer(charger(round_demande(request)))
        params = request.query_params
        jps = donnees['jps']
        if params.get('q'):
            recherche = cle(params['q'])
            jps = [j for j in jps if recherche in cle(j['nom'])]
        if params.get('jl'):
            jps = [j for j in jps if str(j['jl_id']) == params['jl']]
        if params.get('statut'):
            jps = [j for j in jps if j['statut'] == params['statut']]
        if params.get('alerte'):
            jps = [j for j in jps if j['alerte'] or j['doublon']]
        page = int(params['page']) if params.get('page', '').isdigit() and params['page'] != '0' else 1
        debut = (page - 1) * PAR_PAGE
        return Response({
            'total': len(jps), 'page': page, 'par_page': PAR_PAGE,
            'resultats': [indicateurs.ligne_jp(j) for j in jps[debut:debut + PAR_PAGE]],
        })


class FicheJPView(VueConductor):
    """GET /api/conductor/jp/<id>/"""
    def get(self, request, pk):
        jp = get_object_or_404(JeunePair, pk=pk, est_test=False)
        seances = PresenceJour.objects.filter(round=jp.round, id_jp=jp.id_jp) \
            .order_by('date').values('date', 'present', 'module')
        fiche = indicateurs.fiche_jp(charger(jp.round), jp.pk, seances)
        if request.user.role not in ROLES_DONNEES_PERSONNELLES:
            fiche['identite']['telephone'] = fiche['identite']['email'] = None
        return Response(fiche)


class AlertesView(VueConductor):
    """GET /api/conductor/alertes/?round="""
    def get(self, request):
        donnees = charger(round_demande(request))
        liste = indicateurs.alertes(donnees)
        par_type = {}  # un compteur par type d'alerte, au niveau le plus grave rencontré
        for alerte in liste:
            ligne = par_type.setdefault(alerte['type'], {'type': alerte['type'], 'niveau': alerte['niveau'], 'nb': 0})
            ligne['nb'] += 1
            if alerte['niveau'] == 'rouge':
                ligne['niveau'] = 'rouge'
        return Response({
            'date_ref': donnees['date_ref'], 'total': len(liste), 'alertes': liste,
            'par_type': list(par_type.values()),
        })


class DoublonsView(VueConductor):
    """GET /api/conductor/doublons/?round=  ·  POST {round, groupe, traite} : marque un groupe traité"""
    def get(self, request):
        return Response(indicateurs.groupes_doublons(charger(round_demande(request))))

    def post(self, request):
        modifies = Doublon.objects.filter(
            round=request.data.get('round'), groupe=request.data.get('groupe')
        ).update(traite=bool(request.data.get('traite')))
        if not modifies:
            return Response({'detail': 'Groupe introuvable.'}, status=status.HTTP_404_NOT_FOUND)
        return Response({'modifies': modifies})


class HistoriqueView(VueConductor):
    """GET /api/conductor/historique/?round=  → une ligne par date de relevé, une colonne par indicateur"""
    def get(self, request):
        lignes = {}
        for releve in ReleveKPI.objects.filter(round=round_demande(request)).values('date_ref', 'code', 'valeur'):
            lignes.setdefault(releve['date_ref'], {'date': releve['date_ref']})[releve['code']] = releve['valeur']
        return Response(list(lignes.values()))


class ImportView(VueConductor):
    """POST /api/conductor/import/  (fichier, round, date_ref, table facultative si le fichier est bien nommé)"""
    def post(self, request):
        fichier = request.FILES.get('fichier')
        if not fichier:
            return Response({'detail': 'Aucun fichier fourni.'}, status=status.HTTP_400_BAD_REQUEST)
        table = request.data.get('table') or table_depuis_nom(fichier.name)
        if table not in COLONNES:
            return Response(
                {'detail': 'Table non reconnue. Nommez le fichier JP, JL, Apprentissage, Connexion, '
                           'PresenceJL, PresenceJour, Anomalies ou Doublons, ou choisissez la table.'},
                status=status.HTTP_400_BAD_REQUEST)
        round_ = (request.data.get('round') or '').strip()
        if not round_:
            return Response({'detail': 'Round obligatoire.'}, status=status.HTTP_400_BAD_REQUEST)
        date_ref = lire_date(request.data.get('date_ref')) or date.today()
        try:
            return Response(importer(table, fichier, round_, date_ref, request.user))
        except ValueError as erreur:
            return Response({'detail': str(erreur)}, status=status.HTTP_400_BAD_REQUEST)


class ImportsView(VueConductor):
    """GET /api/conductor/imports/?round=  → tables attendues et journal des derniers imports"""
    def get(self, request):
        journal = ImportConductor.objects.filter(round=round_demande(request)).values(
            'table', 'date_ref', 'nb_lignes', 'nb_rejets', 'fichier', 'created_at', 'utilisateur__username')[:40]
        return Response({
            'tables': [{'table': table, 'libelle': libelle} for table, libelle in LIBELLES.items()],
            'journal': list(journal),
        })


class ModeleView(VueConductor):
    """GET /api/conductor/modele/<table>/  → classeur vide aux colonnes de l'annexe A"""
    def get(self, request, table):
        if table not in COLONNES:
            return Response({'detail': 'Table inconnue.'}, status=status.HTTP_404_NOT_FOUND)
        classeur = openpyxl.Workbook()
        feuille = classeur.active
        feuille.title = table
        feuille.append(entetes_modele(table))
        for cellule in feuille[1]:
            cellule.font = Font(bold=True, color='FFFFFF')
            cellule.fill = PatternFill(start_color='1F3A5F', end_color='1F3A5F', fill_type='solid')
            feuille.column_dimensions[cellule.column_letter].width = 22
        reponse = HttpResponse(
            content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
        reponse['Content-Disposition'] = f'attachment; filename="modele_{table}.xlsx"'
        classeur.save(reponse)
        return reponse


class CibleListCreateView(generics.ListCreateAPIView):
    """GET/POST /api/conductor/cibles/?round="""
    serializer_class   = CibleCohorteSerializer
    permission_classes = [LectureResponsableEcritureMERL]

    def get_queryset(self):
        cibles = CibleCohorte.objects.all()
        round_ = self.request.query_params.get('round')
        return cibles.filter(round=round_) if round_ else cibles


class CibleDetailView(generics.RetrieveUpdateDestroyAPIView):
    """GET/PUT/PATCH/DELETE /api/conductor/cibles/<id>/"""
    serializer_class   = CibleCohorteSerializer
    permission_classes = [LectureResponsableEcritureMERL]
    queryset           = CibleCohorte.objects.all()
