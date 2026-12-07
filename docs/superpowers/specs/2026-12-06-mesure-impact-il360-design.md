# IMPACT'LAB 360 — Mesure d'impact à 1, 2 et 3 ans et retour sur investissement (M26), premier passage

Date : 06/12/2026. Source : cahier des charges IMPACT'LAB 360 V1.1, bloc F, module M26 (« le CDC »). L'utilisateur a choisi un premier passage de bout en bout, simplifié : le suivi des bénéficiaires et le calcul économique.

## But

Suivre chaque bénéficiaire à 12, 24 et 36 mois après sa sortie, en tirer des courbes par cohorte et un effet par différence de différences. Calculer le coût complet de chaque projet, ses ratios coût-efficacité, son ROI, son SROI, sa VAN et son effet de levier, avec trois scénarios. Produire une fiche d'impact par projet et un rapport annuel. Utilisateurs : S&E (MERL), Responsable Programmes, RAF (finances), Direction.

## Périmètre

| Exigence du CDC | Couvert ici | Reporté |
|---|---|---|
| M26-01 Enquêtes programmées | une enquête de référence et trois de suivi (12, 24, 36 mois après la sortie) par bénéficiaire, statut, relances comptées, taux de réponse et attrition par vague | envoi par SMS, WhatsApp ou courriel, collecte mobile, formulaires libres |
| M26-02 Cohortes et courbes | courbes par vague (emploi, revenu moyen, entreprises actives, emplois créés), désagrégées par sexe, tranche d'âge, handicap et vulnérabilité (M27, avec consentement) | cohortes par région ou par année |
| M26-03 Comparaison | groupe de comparaison (inscriptions rejetées de la cohorte), différence de différences sur le revenu et l'emploi ; méthode qualitative retenue et notes | outils d'analyse de contribution |
| M26-04 Coût complet et ratios | charges analytiques validées + frais de structure (taux réglable) + dons en nature et bénévolat valorisés du projet ; coût par bénéficiaire, personne insérée, entreprise active, entreprise active à 3 ans, emploi créé | autres clés de répartition |
| M26-05 Valeurs de référence | bibliothèque sourcée et datée, validée par la Direction | — |
| M26-06 Ajustements | aubaine, déplacement, attribution, dégressivité, actualisation, durée, hypothèses et sources, par projet | — |
| M26-07 ROI, SROI, VAN, levier | par projet, par programme et par axe ; scénarios bas, central et haut | — |
| M26-08 Comparaison | tableau des projets (coût par bénéficiaire, par emploi créé, SROI, emplois par million de FCFA) | — |
| M26-09 Rapports | fiche d'impact par projet et rapport annuel, à imprimer | mise en page graphique |
| M26-10 Dossier de vérification | la fiche d'impact reprend hypothèses, sources et carte d'impact | — |
| Grille des 4E, IRIS+, ODD | — | tout |

## Données

Application Django `apps.mesure_impact`, API sous `/api/mesure-impact/` (le chemin `/impact` sert déjà au tableau de bord).

- `Reglage` (une ligne) : taux de frais de structure en % des coûts directs (10 par défaut), écart des scénarios en % (20 par défaut).
- `Suivi` : projet, bénéficiaire (un suivi par couple), cohorte d'origine, groupe (suivi ou comparaison), date de sortie.
- `Enquete` : suivi, vague (0 référence, 12, 24, 36), date prévue, statut (à faire, répondue, injoignable, refus), date de réponse, relances et date de la dernière, grille fixe (situation d'emploi : salarié, auto-emploi, sans emploi, en études ; revenu mensuel ; entreprise active ; emplois créés ; financements levés), commentaire, auteur.
- `ValeurReference` : libellé, unité, valeur en FCFA, source, date de la source, validée, validée par, date de validation.
- `Parametres` (un par projet) : aubaine, déplacement, attribution, dégressivité, taux d'actualisation (en %), durée en années, hypothèses et sources, méthode qualitative, notes.
- `Resultat` (ligne de la carte d'impact) : projet, libellé, source de la quantité (saisie, personnes en emploi, entreprises actives, emplois créés), quantité saisie, valeur de référence.

## Règles

Module `calculs.py`.

1. Programmer le suivi d'une cohorte du programme du projet : inscriptions validées → groupe suivi, rejetées → groupe de comparaison. Un bénéficiaire déjà suivi pour le projet est ignoré. Date de sortie : dernière sortie d'étape, sinon fin de la cohorte, sinon fin du projet ; sans aucune, le bénéficiaire est compté « sans date » et pas suivi.
2. Dates prévues : référence à la date de sortie, puis sortie + 12, 24 et 36 mois. Changer la date de sortie recale les enquêtes encore à faire.
3. Une enquête est échue quand sa date prévue est passée ou atteinte. État : répondue, injoignable, refus, à relancer (à faire et échue), à venir.
4. Taux de réponse d'une vague = répondues / échues ; attrition = 1 − taux de réponse.
5. Saisie : une enquête répondue exige la situation d'emploi et prend la date du jour si aucune n'est donnée ; une enquête non répondue n'a pas de grille.
6. Courbes : sur les enquêtes répondues du groupe suivi, par vague : effectif, taux d'emploi (salarié ou auto-emploi), revenu moyen, taux d'entreprises actives (parmi les réponses renseignées), emplois créés. Désagrégation par sexe, tranche d'âge à la sortie (aides de M27), handicap et vulnérabilité (oui, non, inconnu).
7. Différence de différences par vague, en panel (bénéficiaires ayant répondu à la référence et à la vague) : (variation moyenne du groupe suivi) − (variation moyenne du groupe de comparaison), sur le revenu et le taux d'emploi. Vide si l'un des groupes n'a aucune paire.
8. Quantités reprises des enquêtes : pour chaque bénéficiaire suivi, sa dernière réponse de suivi (12, 24 ou 36) ; personnes en emploi, entreprises actives, emplois créés et financements levés en somme ; entreprises actives à 3 ans sur la vague 36.
9. Coût complet = coûts directs (ventilations analytiques du projet sur des comptes de charge de classe 6, écritures validées, tous exercices) + frais de structure (coûts directs × taux, arrondi au franc) + contributions en nature (dons en nature validés du projet + heures de bénévolat × taux enregistré).
10. Carte d'impact : seule une valeur validée par la Direction peut servir. Impact net = quantité brute × (1 − aubaine) × (1 − déplacement) × (1 − attribution). Valeur de l'année n = impact net × valeur de référence × (1 − dégressivité)^(n−1), actualisée par (1 + taux)^n, pour n de 1 à la durée.
11. VA des bénéfices = somme des valeurs actualisées. ROI = (VA − coût complet) / coût complet ; SROI = VA / coût complet ; VAN = VA − coût complet ; levier = financements levés / coût complet. Vides si le coût complet est nul. Scénarios : VA × (1 − écart), VA, VA × (1 + écart).
12. Valeur de référence : modifier le montant, l'unité, la source ou sa date la repasse en « proposée » ; une valeur utilisée par une carte d'impact ne se supprime pas.
13. Regroupements : par programme et par axe stratégique (axes des actions du projet) ; un projet rattaché à plusieurs axes compte dans chacun ; SROI du groupe = somme des VA / somme des coûts.

## API

`reglage/`, `valeurs/`, `valeurs/<id>/`, `valeurs/<id>/valider/`, `projets/` (comparaison et regroupements), `projets/<id>/` (synthèse), `projets/<id>/programmer/`, `parametres/<projet>/`, `resultats/`, `resultats/<id>/`, `suivis/?projet=`, `suivis/<id>/`, `enquetes/?etat=&projet=`, `enquetes/<id>/`, `enquetes/<id>/relancer/`, `rapport/?annee=`.

Lecture : direction, responsable, MERL, finances. Programmation, enquêtes, paramètres et carte d'impact : direction, MERL, responsable. Valeurs de référence : proposées par direction, MERL, finances ; validées par la Direction. Réglage : direction, finances.

## Écrans

- `/mesure-impact`, onglets dans l'adresse : Projets (comparaison, par programme, par axe), Enquêtes (filtre d'état, relance, saisie), Valeurs de référence, Réglages.
- `/mesure-impact/projets/:id` : Suivi (programmation, enquêtes par bénéficiaire), Cohorte (taux de réponse, courbes, désagrégation, différence de différences), Coûts (coût complet et ratios), Carte d'impact et SROI (ajustements, résultats, scénarios).
- `/mesure-impact/projets/:id/fiche` : fiche d'impact à imprimer. `/mesure-impact/rapport/:annee` : rapport annuel à imprimer.
- Lien « Impact et ROI » dans la rubrique Impact du menu, rôles de pilotage.

## Tests

Programmation (groupes, date de sortie, doublons, sans date), recalage des dates, états et taux, saisie et ses contrôles, courbes et désagrégation, différence de différences, coût complet, carte d'impact et SROI (calcul à la main), valeur non validée refusée et validation qui saute à la modification, regroupements, droits.

## Questions ouvertes

- Taux de frais de structure : 10 % retenu faute de valeur dans le CDC.
- Écart des scénarios : ± 20 % retenu.
- Taux d'actualisation par défaut : 3,5 %, valeur courante des guides SROI, à confirmer.
- La référence est mesurée à la sortie, faute d'enquête d'entrée (M25 collecte non construite) : la différence de différences mesure donc l'évolution après la sortie.
