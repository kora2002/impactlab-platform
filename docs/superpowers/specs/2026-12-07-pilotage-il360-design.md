# M23 — Tableaux de bord et reporting (IMPACT'LAB 360)

## But

Donner à chaque niveau de responsabilité une vue d'ensemble de la gouvernance, de la stratégie, des projets et des finances : les dix tableaux de bord du cahier des charges, les rapports standards à imprimer et une page publique « Notre impact ». Le module agrège les autres : il appelle leurs fonctions de calcul et ne recalcule aucune formule ; il additionne, compte et met en forme. Exigences M23-01 à M23-06.

## Périmètre retenu (« Tout, simplifié »)

| Exigence | Fait ici | Reste |
| :-- | :-- | :-- |
| M23-01 (E) tableaux interactifs, filtres, descente, export | Page « Pilotage » : les dix tableaux, chacun en chiffres clés, alertes et tableau détaillé ; visibles des seuls rôles destinataires. Filtres période (du, au) et entité là où la donnée le permet, projet et bailleur sur Projet et Finances ; lien vers l'écran détaillé et, ligne à ligne, vers la fiche ; export Excel et CSV de chaque tableau ; impression ou PDF par la page imprimable du navigateur. | Filtre par axe ; export en image ; graphiques. Cloisonner par entité les effectifs, la masse salariale, les absences et le hors projet (l'agent n'a qu'un libellé d'entité, pas de lien vers M22) et le tableau Genre et inclusion (l'inscription n'a pas de lien vers un projet). |
| M23-02 (E) rapports standards | Six rapports en page imprimable : mensuel projet (avec l'échéance J+10), budgétaire mensuel et trimestriel, trimestriel au CA, d'activités annuel, moral et financier à l'AG (avec compte de résultat et bilan). Contenu tiré des tableaux sur la période ; les parties à rédiger et les données absentes sont marquées « à compléter ». Mention en tête des chiffres qui sont ceux du jour. | Calcul « à date » : trésorerie, engagements, créances, financements reçus, avancement et retards, indicateurs et alertes recalculés à la fin d'une période passée. Rapports bailleurs (formats propres à chaque bailleur) ; génération automatique à date fixe ; texte rédigé enregistré dans le rapport. |
| M23-03 (I) générateur glisser-déposer, envois planifiés | — | Tout (aucun envoi de courriel réel dans ce lot). |
| M23-04 (I) page publique « Notre impact » | Page sans connexion, chiffres validés seulement, lus à chaque visite, débit limité. | Intégration au site web (lien ou iframe à poser par le site) ; cartes. |
| M23-05 (S) connecteur décisionnel | `GET /api/pilotage/tableaux/` renvoie en JSON les tableaux du compte, avec les mêmes filtres : Power BI, Metabase ou Looker Studio le lisent avec le jeton du compte. | Accès par clé d'API de longue durée (à brancher sur les clés du portail M24) ; entrepôt de données. |
| M23-06 (S) assistant en langage naturel | — | Tout. |

## Données

Aucune table : `apps.pilotage` n'a ni modèle ni migration. Tout est lu dans les modules existants à chaque demande.

## Correspondance des profils du CDC et des rôles du compte

| Profil du CDC | Rôle du compte |
| :-- | :-- |
| PCA, CA, DE | direction |
| Responsables, chefs de projets, Responsable Programmes | responsable |
| RAF, Trésorier, RH, contrôle interne | finances |
| Point focal genre, suivi de l'impact | merl |
| Bailleurs, partenaires, public | aucun compte interne : page publique (impact) ; extranet du portail M24 pour les bailleurs |

| Tableau | Rôles | Sources appelées | Écran détaillé |
| :-- | :-- | :-- | :-- |
| Gouvernance | direction | `gouvernance.regles.tableau_de_bord`, `etat_presences` | `/gouvernance`, fiches de réunion |
| Stratégie 360° | direction | `opportunites.calculs.plan_en_vigueur`, `planification.calculs.mab` | `/planification/<plan>` |
| PTBA | direction, responsable | `planification.calculs.ptba` et `mab`, `projets.calculs.execution` | `/planification/<plan>` |
| Projet | direction, responsable | `projets.calculs.execution` et `finances`, `suivi_evaluation.calculs.etat_echeance`, paiements | `/projets`, fiches projet |
| Finances | direction, finances | `decaissements.regles.situation`, `solde_caisse`, `alertes_caisse` ; `comptabilite.operations.solde`, `situation_recette` ; `membres.calculs.appel` ; `dons.calculs.synthese` | `/finances/cockpit` |
| RH | direction, finances | `personnel.calculs.cout_mensuel`, `imputation` | `/personnel` |
| Impact et ROI | direction, merl | `mesure_impact.calculs.comparaison`, `regrouper`, `point`, `etat` | `/mesure-impact`, fiches d'impact |
| Genre et inclusion | direction, merl | `inclusion.calculs.tableau_de_bord`, `etat_cohorte` | `/inclusion` |
| Risques | direction, finances | `risques.calculs.rapport`, `carte` | `/risques` |
| Mobilisation des ressources | direction, responsable | `opportunites.calculs.pipeline`, `partenariats.calculs.alertes_convention`, propositions | `/opportunites?onglet=pipeline` |

Chaque tableau est un sous-ensemble des droits de lecture du module source : il n'ouvre rien que l'écran détaillé n'ouvre déjà.

## Règles

1. Un tableau n'est calculé et renvoyé qu'aux rôles destinataires ci-dessus ; la Direction voit les dix. Un compte sans tableau (terrain) reçoit un refus.
2. Période par défaut : du 1er janvier de l'année à aujourd'hui ; une date mal écrite, hors des années 2000 à 2100, ou un début après la fin est refusé.
3. Entité : seules les entités du périmètre du compte (règle M22-04) ; le choix d'une entité retient ses projets et ceux des entités qui lui sont rattachées. Projet : seul un projet du périmètre ; avec une entité choisie, un projet qui n'en relève pas est refusé avec un message qui le dit. À l'écran, changer d'entité vide le projet choisi et la liste des projets se limite à l'entité. Bailleur : les projets qu'il finance ; sur Projet, l'acquis et le reçu ne comptent que ses conventions ; sur Finances, les lignes budgétaires de ses conventions.
4. Chaque tableau dit les filtres qu'il applique. Le périmètre d'entité s'applique d'office à un compte cloisonné, comme si son entité était choisie. Une donnée sans lien avec un projet (trésorerie, caisse, cotisations, dons, effectifs, masse salariale, absences, gouvernance, plan) porte sur toute l'organisation, comme dans le module source ; le tableau le signale. En particulier :
   - Risques : avec une entité (choisie ou d'office), seuls les risques, incidents, actions et recommandations rattachés à ses projets ;
   - RH : avec une entité, seule l'imputation suit l'entité. Le hors projet ne se rattache à aucune entité (l'entité d'un agent est un libellé libre) : il figure sur une ligne à part « Hors projet (toute l'organisation) », hors des totaux, et la part hors projet n'est pas calculée (« — ») plutôt que fausse ;
   - Genre et inclusion : une inscription ne se rattache à aucun projet (cohorte → programme, qui peut couvrir plusieurs entités) ; le tableau est fermé aux comptes cloisonnés, écran et export compris. La Direction le voit sans filtre d'entité.
5. Repères de période : Gouvernance prend l'année de la fin de période et son calendrier ; PTBA, cotisations, dons, enquêtes d'impact et pipeline prennent l'année de la fin de période ; Risques le trimestre qui la contient ; RH la masse salariale du dernier mois et l'imputation des mois de la période ; Genre et inclusion les inscriptions faites dans la période.
6. Exécution physique d'une action du PTBA : moyenne de l'avancement des projets du périmètre qui lui sont rattachés ; résultats : indicateurs de l'année au vert (80 % et plus) sur ceux qui ont une cible.
7. Export Excel et CSV : titre, période, note, chiffres clés, toutes les alertes, toutes les lignes. Un texte qui commence par `=`, `+`, `-` ou `@` est précédé d'une apostrophe pour ne jamais être lu comme une formule ; les caractères de contrôle, refusés par le format Excel, sont retirés. Le CSV, séparé par des points-virgules, écrit les décimales avec une virgule.
8. Un rapport s'ouvre aux rôles qui voient toutes ses parties (Direction pour CA, activités annuel et AG ; Direction et Finances pour les rapports budgétaires ; Direction et responsables pour le rapport mensuel projet, qui exige le projet). Périodes : mois, trimestre ou année ; le rapport mensuel projet indique l'échéance J+10 (le 10 du mois suivant).
9. Dans un rapport, une partie à rédiger (faits marquants, difficultés, perspectives, rapport moral…) ou sans donnée (aucun exercice comptable, aucun PTBA) est marquée « à compléter ». Chaque rapport porte en tête une mention datée : trésorerie, caisse, engagements, payé et disponible, créances, financements acquis et reçus, avancement et retards, niveau des indicateurs, mesure d'impact, pipeline, suivi des actions et recommandations sur les risques, alertes des projets, des finances et des conventions sont ceux du jour où le rapport est produit, non ceux de la fin de la période ; décaissements, réunions, inscriptions, absences, heures imputées, incidents, niveau des risques, cotisations et dons suivent la période.
10. Page publique : aucune connexion, tout jeton ignoré, 60 lectures par minute et par adresse. Chiffres validés seulement : personnes ayant une inscription validée, part de femmes, localités, programmes concernés, et, d'après les enquêtes de suivi répondues (12, 24 ou 36 mois), personnes en emploi, entreprises actives et emplois créés. Des totaux, jamais une personne.
11. Une personne compte une fois, même suivie sur plusieurs projets : personnes en emploi, entreprises actives et emplois créés se lisent sur sa dernière enquête de suivi répondue, tous projets confondus (date de réponse la plus récente, à défaut date prévue, puis vague la plus avancée). La règle vaut pour la page publique et pour les chiffres clés du tableau Impact (bénéficiaires suivis, emplois créés, taux d'emploi de chaque vague) ; les lignes par projet comptent la personne dans chacun de ses projets.

## API (`/api/pilotage/`)

- `options/` : entités (avec les entités qui leur sont rattachées), projets (avec leur entité) et bailleurs des filtres ; rapports ouverts au rôle.
- `tableaux/?du=&au=&entite=&projet=&bailleur=` : tableaux du rôle en JSON (page et connecteur décisionnel).
- `tableaux/<code>/<excel|csv>/?filtres` : un tableau dans un fichier.
- `rapports/<code>/?annee=&mois=|trimestre=&projet=` : rapport standard ; codes `mensuel-projet`, `budgetaire-mensuel`, `budgetaire-trimestriel`, `trimestriel-ca`, `activites-annuel`, `ag`.
- `impact/` : chiffres publics, sans connexion.

## Écrans

- `/pilotage` (menu Gouvernance, en tête) : filtres, choix d'un rapport standard, puis les tableaux du rôle ; boutons Voir le détail, Excel, CSV ; bouton d'impression.
- `/pilotage/rapports/<code>?…` : rapport imprimable (mise en page des documents de dons et de mesure d'impact).
- `/notre-impact` : page publique, à côté de `/signaler`.

## Tests

Droits par rôle (dix tableaux pour la Direction, sous-ensembles pour les autres, refus du terrain), reprise des calculs du module Projets, filtres projet, bailleur (acquis limité à ses conventions) et entité, cloisonnement par entité (Projet, Risques, RH ; Inclusion fermé au compte cloisonné), hors projet à part avec une entité, projet hors de l'entité choisie, filtres invalides (dates hors 2000-2100 comprises), alerte de caisse, MAB et PTBA (budget, exécution physique, indicateurs), exports Excel et CSV (formules neutralisées, caractères de contrôle retirés, virgule décimale), rapport mensuel projet (projet exigé, J+10, parties à compléter), mention des chiffres du jour, droits des rapports et état financier à compléter, page publique (inscriptions validées seulement, jeton ignoré, limite de débit), emploi et entreprises comptés une fois par personne.

## Questions ouvertes

- Correspondance des profils : RH et contrôle interne rattachés au rôle finances, point focal genre au rôle merl, faute de rôles dédiés.
- Chiffres publiés sur la page publique et leur définition de « validé » ; limite de 60 lectures par minute.
- Part du budget sensible au genre et exécution budgétaire par action ou par axe : à compléter tant que les lignes budgétaires ne portent ni marqueur genre ni action du plan.
- Absences : une absence qui déborde de la période compte pour tous ses jours.
- Compte cloisonné : il voit, comme sur Finances, les chiffres sans lien avec un projet (effectifs, masse salariale, hors projet, trésorerie), signalés « toute l'organisation ». Faut-il plutôt les lui masquer ?
