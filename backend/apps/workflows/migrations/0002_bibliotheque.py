"""Bibliothèque livrée (M20-03) : les circuits du cahier des charges (§ 10), une procédure par circuit (version 1), la
procédure de mise à jour du manuel et trois modèles de documents. Les circuits déjà exécutés par un module portent ce
module et son écran ; les autres passent par le moteur. Les étapes, seuils et délais restent modifiables à l'écran."""
from datetime import date

from django.db import migrations

D, F, R = 'direction', 'finances', 'responsable'
REQUISITIONS = ('Finances › Réquisitions', '/finances/requisitions')
MOTEUR = ('', '')

# code, libellé, source, seuil ou condition, (module, écran), étapes [(libellé, rôle, seuil FCFA, délai en jours ouvrés)]
CIRCUITS = [
    ('da', "Demande d'achat", 'Manuel VIII.1-2', "≤ 50 000 FCFA : DE, PCA ou président d'entité ; au-delà : approbation "
     "renforcée (CA ou DE). Mise en concurrence : 1 offre jusqu'à 250 000, 3 offres jusqu'à 5 M, consultation ou AO au-delà.",
     REQUISITIONS, [('Vérification des finances', F, None, 3), ('Mise en concurrence', F, None, 10),
                    ("Approbation DE, PCA ou président d'entité", D, None, 3), ('Approbation renforcée (CA ou DE)', D, 50_000, 5)]),
    ('bc', 'Bon de commande', 'Manuel VIII.1', "Émis sur l'offre retenue d'une demande d'achat approuvée.", REQUISITIONS,
     [('Émission du bon de commande', F, None, 3)]),
    ('reception', 'Réception', 'Manuel VIII.1', "> 250 000 FCFA : commission de réception désignée par le PCA ou la DE, avec PV.",
     REQUISITIONS, [('Constat de réception', F, None, 3), ('Commission de réception et PV', D, 250_000, 5)]),
    ('decaissement', 'Décaissement', 'Manuel VI.4 ; Statuts art. 26', "Espèces jusqu'à 250 000 FCFA avec visa préalable et "
     "régularisation sous 48 h ; au-delà, chèque ou virement et double signature.", REQUISITIONS,
     [('Visa préalable DE ou PCA', D, None, 2), ('Paiement par le Trésorier ou le RAF', F, None, 2), ('Seconde signature', D, 250_000, 2)]),
    ('caisse', 'Caisse', 'Manuel VI.2', "Plancher 100 000 FCFA, plafond 500 000 FCFA : réapprovisionnement ou reversement en banque.",
     ('Finances › Caisse', '/finances/caisse'), [('Réapprovisionnement ou reversement', F, None, 2), ('Autorisation DE', D, None, 2)]),
    ('avance', 'Avance à justifier', 'Manuel VI.4', "Justification des dépenses, complément et retour du reliquat.",
     ('Finances › Justifications', '/finances/justifications'), [('Vérification des pièces', F, None, 5), ('Régularisation', F, None, 3)]),
    ('mission', 'Mission', 'Manuel IV.3-4', "Toute mission : ordre, avance, rapport et régularisation des frais.",
     ('Finances › Missions', '/finances/missions'),
     [('Supérieur hiérarchique', R, None, 2), ('Avance du RAF', F, None, 2), ('Rapport et régularisation', F, None, 10)]),
    ('conge', 'Congé et absence', 'Manuel IV', "Demande de l'agent, décision de la Direction.", ('Ressources › Personnel', '/personnel'),
     [('Décision de la Direction', D, None, 3)]),
    ('paie', 'Paie mensuelle', 'Manuel IV.4', "Mensuelle : RH, RAF, DE ou PCA, puis paiement.", MOTEUR,
     [('Contrôle du RAF', F, None, 2), ('Approbation DE ou PCA', D, None, 2), ('Paiement', F, None, 2)]),
    ('recrutement', 'Recrutement', 'Manuel IV', "Besoin exprimé par un responsable ; budget vérifié ; décision de la DE.", MOTEUR,
     [('Avis du responsable de programme', R, None, 3), ('Disponibilité budgétaire (RAF)', F, None, 3), ('Décision de la DE', D, None, 5)]),
    ('consultant', 'Honoraires de consultant', 'Manuel IV.6', "Par livrable : point focal, RAF (contrôle CNPS, retenue), DE ou PCA.",
     ('Ressources › Consultants', '/consultants'),
     [('Validation du point focal', R, None, 5), ('Contrôle du RAF', F, None, 3), ('Approbation DE ou PCA', D, None, 3)]),
    ('adhesion', "Adhésion d'un membre", 'Statuts ; Règlement intérieur', "Demande vérifiée, avis du Bureau exécutif, agrément.",
     ('Gouvernance › Membres', '/membres'),
     [('Vérification de la demande', D, None, 5), ('Avis du Bureau exécutif', D, None, 10), ('Agrément', D, None, 10)]),
    ('sanction', "Sanction d'un membre", 'RI art. 9-11', "1er degré : CA (avertissement, blâme, suspension) ; 2e degré : AG (radiation).",
     ('Gouvernance › Membres', '/membres'), [('Instruction et droit de réponse', D, None, 10), ("Décision du CA ou de l'AG", D, None, 10)]),
    ('pv', 'Procès-verbal de réunion', 'Statuts', "PV d'une réunion d'organe, résolutions et actions de suivi.",
     ('Gouvernance', '/gouvernance'), [('Rédaction du PV', D, None, 5), ('Clôture de la réunion', D, None, 5)]),
    ('ptba', 'Budget annuel et PTBA', 'Statuts ; Manuel V.1', "Annuel : entités, comité budgétaire, DE, vote du CA, AG.",
     ('Planification › Plan stratégique', '/planification'),
     [('Comité budgétaire', D, None, 10), ('Validation de la DE', D, None, 5), ('Vote du CA', D, None, 15), ("Présentation à l'AG", D, None, 30)]),
    ('revision', 'Révision budgétaire', 'Manuel V.3', "Événement majeur : Trésorier, entités, DE ou PCA, comité budgétaire sous 3 semaines.",
     MOTEUR, [('Avis des entités', R, None, 5), ('Avis DE ou PCA', D, None, 3), ('Comité budgétaire', D, None, 15)]),
    ('rapport_mensuel', 'Rapport mensuel de projet', 'Manuel IX.5', "À rendre 10 jours après la fin du mois : chargé de projet, "
     "chef de projet, DE.", MOTEUR, [('Revue du chef de projet', R, None, 3), ('Visa de la DE', D, None, 3)]),
    ('signalement', 'Signalement éthique', 'Code de conduite éthique V26.1', "Accusé sous 3 jours ouvrés, recevabilité sous 10, "
     "conclusions sous 60 jours.", ('Gouvernance › Éthique et alertes', '/ethique'),
     [('Accusé de réception', D, None, 3), ('Recevabilité', D, None, 10), ('Enquête et conclusions', D, None, 60)]),
    ('proposition', "Soumission d'une proposition", 'CDC M29', "Toute proposition : rédacteur, Responsable Programmes, RAF (budget), DE.",
     ('Mobilisation des ressources › Propositions', '/propositions'),
     [('Responsable Programmes', R, None, 3), ('Budget (RAF)', F, None, 3), ('Signature de la DE', D, None, 3)]),
    ('convention', 'Convention de partenariat', 'CDC M31', "Seuil paramétrable (25 000 000 FCFA par défaut) : deuxième signature du PCA au-delà.",
     ('Mobilisation des ressources › Partenariats et conventions', '/partenariats'),
     [('Visa du RAF', F, None, 3), ('Signature de la DE', D, None, 3), ('Deuxième signature (PCA)', D, 25_000_000, 5)]),
]

MODELES = [
    ('fiche-demande', 'Fiche de demande', '',
     "FICHE DE DEMANDE N° {{reference}}\n\nCircuit : {{circuit}}\nProcédure applicable : {{procedure}}\n"
     "Demandeur : {{demandeur}}    Date : {{date}}\n\nObjet : {{objet}}\nMontant : {{montant}}\n\nDescription :\n{{description}}\n\n"
     "Visa 1 : {{signataire_1}}\nVisa 2 : {{signataire_2}}\nVisa 3 : {{signataire_3}}\n"),
    ('pv-reception', 'Procès-verbal de réception', 'Manuel VIII.1',
     "PROCÈS-VERBAL DE RÉCEPTION\n\nRéférence de la commande : {{reference}}\nObjet : {{objet}}\nFournisseur : {{fournisseur}}\n"
     "Date et lieu de la réception : {{date_reception}}, {{lieu}}\n\nMembres de la commission :\n{{membres_commission}}\n\n"
     "Observations :\n{{observations}}\n\nConclusion de la commission : {{conclusion}}\n\nSignatures des membres :\n\n\n"),
    ('note-manuel', 'Note de modification du manuel', 'Manuel I.2',
     "NOTE N° {{numero_note}}\n\nAuteur : {{auteur}}\nDate : {{date}}\n\nObjet : modification de la procédure « {{procedure}} »\n\n"
     "Modifications apportées :\n{{modifications}}\n\nDate d'entrée en vigueur : {{date_effet}}\n"
     "Les opérations engagées avant cette date restent régies par la version précédente.\n\nSignature :\n\n\n"),
]

EFFET = date(2026, 1, 1)  # entrée en vigueur du manuel actuel, à confirmer


def livrer(apps, schema_editor):
    Circuit, Etape, Procedure, Modele = (apps.get_model('workflows', m) for m in ('Circuit', 'Etape', 'Procedure', 'Modele'))
    modeles = {code: Modele.objects.create(code=code, titre=titre, annexe=annexe, corps=corps) for code, titre, annexe, corps in MODELES}
    for code, libelle, source, condition, (module, lien), etapes in CIRCUITS:
        circuit = Circuit.objects.create(code=code, libelle=libelle, source=source, condition=condition, procedure=code,
                                         module=module, lien=lien)
        Etape.objects.bulk_create([Etape(circuit=circuit, ordre=i, libelle=l, role=r, seuil=s, delai=j)
                                   for i, (l, r, s, j) in enumerate(etapes, 1)])
        acteurs = ' → '.join(['Demandeur'] + [f"{l} ({ROLE[r]}{f', au-delà de {s:,} FCFA'.replace(',', ' ') if s else ''})"
                                              for l, r, s, _ in etapes])
        p = Procedure.objects.create(code=code, titre=libelle, rubrique=source, regles=condition, acteurs=acteurs, date_effet=EFFET)
        if not module:
            p.modeles.add(modeles['fiche-demande'])
        if code == 'reception':
            p.modeles.add(modeles['pv-reception'])
    manuel = Procedure.objects.create(
        code='manuel', titre='Mise à jour du manuel de procédures', rubrique='Manuel I.2', date_effet=EFFET,
        objet="Faire évoluer le manuel de procédures sans perdre la règle applicable à chaque opération.",
        champ="Toutes les procédures du manuel publiées dans la plateforme.",
        regles="Toute modification passe par une note numérotée du PCA ou de la DE. La nouvelle version s'applique à sa date "
               "d'effet ; les versions remplacées sont conservées ; les opérations en cours restent régies par la version "
               "applicable à leur date.",
        acteurs="PCA ou DE (note) → Direction (publication dans la plateforme)",
        documents="Note signée, jointe à la note enregistrée.")
    manuel.modeles.add(modeles['note-manuel'])


def retirer(apps, schema_editor):
    """Retire la seule bibliothèque livrée : les circuits, versions et modèles créés depuis restent."""
    codes = [c[0] for c in CIRCUITS]
    apps.get_model('workflows', 'Procedure').objects.filter(code__in=codes + ['manuel'], version=1).delete()
    apps.get_model('workflows', 'Circuit').objects.filter(code__in=codes).delete()  # leurs étapes suivent
    apps.get_model('workflows', 'Modele').objects.filter(code__in=[m[0] for m in MODELES]).delete()


ROLE = {D: 'Direction', F: 'Finances', R: 'Responsable de programme'}


class Migration(migrations.Migration):
    dependencies = [('workflows', '0001_initial')]
    operations = [migrations.RunPython(livrer, retirer)]
