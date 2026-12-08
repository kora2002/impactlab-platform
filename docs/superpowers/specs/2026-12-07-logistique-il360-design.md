# M19 — Logistique, missions, courrier et archives (IMPACT'LAB 360)

## But

Outiller les procédures administratives du manuel (chapitre III : courrier, visites, archives, stocks, immobilisations) et
la gestion des missions (chapitre IV.3 et IV.4). Exigences M19-01 à M19-07 du cahier des charges.

## Périmètre retenu (« Tout, simplifié »)

| Exigence | Fait ici | Reste |
| --- | --- | --- |
| M19-01 Courrier et courriels (E) | Registre arrivée et départ, numéro chronologique par année (CA-AAAA-NNN, CD-AAAA-NNN), numérisation jointe, imputation avec instructions et échéance, notification de la personne chargée, suite donnée, retard, départ « en réponse à » une arrivée, export CSV du registre | Lecture automatique d'une boîte de courriel ; accusé de réception envoyé à l'expéditeur |
| M19-02 Visites et appels (S) | Registre simple tenu par le secrétariat | — |
| M19-03 Archives (E) | Plan de classement avec durée de conservation et sort final, métadonnées, trois niveaux d'accès, versions, recherche plein texte (métadonnées et contenu des fichiers texte et Word), liste des documents échus, élimination par la Direction | Lecture du contenu des PDF et des images (OCR) ; verrouillage d'un document en cours de modification |
| M19-04 Stocks (I) | Fiches de stock (entrées, sorties, solde), bon de sortie numéroté BS-AAAA-NNN, sortie refusée au-delà du solde, seuil d'alerte et notification | Inventaire périodique avec écarts ; valorisation du stock |
| M19-05 Immobilisations (I) | Registre, code IM-AAAA-NNN, catégorie, site, affectation à un compte, sortie (cession, rebut, perte ou vol) | Étiquette QR, inventaire physique sur mobile, amortissements (M17-11) |
| M19-06 Missions (E) | Barème modifiable par zone, demande avec frais calculés et avance au barème, ordre de mission imprimable (fonction tirée du Personnel), visa de la structure d'accueil daté pendant la mission avec scan, personnel en mission du jour | Rien de refait : approbation, versement de l'avance, rapport, justification et régularisation restent dans `apps.comptabilite` (`/finances/missions`) |
| M19-07 Parc et réservations (S) | Ressources (véhicules, salles, équipements) et réservations sans chevauchement | Carnet de bord, carburant, entretien des véhicules |

Aucun service extérieur : seules des notifications internes sont déposées.

## Données (`apps.logistique`)

- `Courrier` : numéro, sens, canal, date, correspondant, objet, référence, fichier (stockage privé), en réponse à, statut
  (`enregistre`, `impute`, `traite`), imputé à, instructions, échéance, dates d'imputation et de traitement, suite, traité
  par, enregistré par.
- `Visite` : type (visite, appel), date et heure, personne, organisme, contact, objet, personne rencontrée, suite.
- `Rubrique` : code, intitulé, durée de conservation (années), sort final (destruction, conservation définitive).
- `Archive` : rubrique, titre, référence, date du document, émetteur, mots-clés, description, accès (`interne`,
  `restreint`, `confidentiel`), texte extrait de la dernière version, déposé par. `Version` : numéro, fichier (stockage
  privé), commentaire, déposée par, date.
- `Bareme` : zone, indemnité par jour, hébergement par nuit.
- `FraisMission` (un pour une `comptabilite.Mission`) : zone et taux copiés du barème, transport, autres frais,
  structure d'accueil, visa (signataire, date, observations, scan, noté par).
- `Article` (désignation, unité, seuil) et `Mouvement` (entrée ou sortie, quantité, date, numéro de bon, tiers, motif).
- `Immobilisation` : code, désignation, catégorie, n° de série, date d'acquisition, valeur, site, affecté à, sortie,
  date de sortie, note.
- `Ressource` (nom, type, description, réservable) et `Reservation` (ressource, début, fin, objet, demandeur).

## Règles

1. Le secrétariat (rôles Direction et Finances) enregistre le courrier, l'impute, tient les visites, le plan de
   classement, le barème, les stocks, les immobilisations et les ressources.
2. Le numéro du courrier est attribué à l'enregistrement, dans l'ordre chronologique de l'année et par sens ; il ne
   change plus et le courrier ne se supprime pas. Le sens d'un courrier enregistré ne change pas ; sa date n'est pas
   dans le futur.
3. Seul un courrier arrivé non traité s'impute (à un compte actif) et se traite ; l'imputation notifie la personne
   chargée. La suite donnée est obligatoire pour marquer traité, par la personne chargée ou le secrétariat. Un départ
   « en réponse à » une arrivée la marque traitée, qu'il y soit relié à l'enregistrement ou après coup. Une arrivée non
   traitée dont l'échéance est passée est en retard.
4. Hors secrétariat, chacun ne voit que les courriers qui lui sont imputés.
5. Archives : tout le personnel voit les documents internes ; l'encadrement (Direction, Responsables, Suivi-évaluation,
   Finances) aussi les restreints ; la Direction tout ; le déposant voit toujours ses documents. Les fichiers ne sortent
   que par les vues protégées.
6. Chacun peut archiver ; seuls le déposant et le secrétariat modifient la fiche ou ajoutent une version (numéro suivant).
   Formats acceptés : PDF, Office, texte, images, courriels ; 20 Mo au plus.
7. Recherche : chaque mot doit figurer dans le titre, la référence, les mots-clés, la description, l'émetteur, la
   rubrique ou le texte de la dernière version (fichiers .txt, .csv, .md et .docx). Le texte est lu en UTF-8, ou en
   UTF-16 si le fichier commence par sa marque (BOM) ; les octets nuls sont retirés. Un .docx dont le texte décompressé
   dépasse 20 Mo, ou un fichier illisible, se dépose sans texte extrait.
8. Conservation : la durée de la rubrique (200 ans au plus) court à partir de la date du document. Seule la Direction
   élimine un document, et seulement une fois cette durée écoulée et si la rubrique prévoit la destruction.
9. Missions : jours comptés départ et retour inclus, une nuit de moins que de jours ; frais = jours × indemnité +
   nuits × hébergement + transport + autres frais. L'avance vaut ces frais, ou moins sur demande, jamais plus. Les taux
   sont copiés dans la mission : réviser le barème ne change pas le passé. Transport et autres frais : un milliard de
   FCFA au plus chacun.
10. La demande crée la mission de la comptabilité (mêmes contrôles : retour après le départ, ligne du projet choisi) ;
    approbation par la Direction, avance par les Finances, rapport et régularisation y restent.
11. Le visa d'accueil se note après l'approbation et jusqu'à la régularisation, par le missionnaire ou le secrétariat ;
    il est daté entre le départ et le retour.
12. Stock : une sortie ne dépasse jamais le solde et reçoit un numéro de bon de sortie ; passer au seuil ou dessous
    notifie le secrétariat.
13. Immobilisation : une sortie porte son motif et sa date, et retire l'affectation. Vider le motif remet le bien en
    service et efface la date de sortie.
14. Réservation : la fin suit le début, la ressource est réservable et aucun créneau ne chevauche un autre ; le
    contrôle est refait à l'écriture, ressource verrouillée, pour que deux demandes simultanées passent l'une après
    l'autre. Le demandeur ou le secrétariat l'annule.

## API (`/api/logistique/`)

`comptes/` ; `courriers/` (+ `<id>/`, `<id>/fichier/`, `<id>/imputer|traiter/`) ; `visites/` (+ `<id>/`) ;
`rubriques/` (+ `<id>/`) ; `archives/` (`?q=&rubrique=&echues=1`, + `<id>/`, `<id>/versions/`) ;
`versions/<id>/fichier/` ; `bareme/` (+ `<id>/`) ; `missions/` (+ `<id>/`, `<id>/visa/`) ; `articles/` (+ `<id>/`) ;
`mouvements/` ; `immobilisations/` (+ `<id>/`) ; `ressources/` (+ `<id>/`) ; `reservations/` (+ `<id>/`).

## Écrans

- `/logistique` : onglets Courrier, Archives, Missions, Véhicules et salles (tous) ; Stocks et Immobilisations
  (encadrement) ; Visites et appels (secrétariat).
- `/logistique/courriers/:id` : enregistrement, imputation, suite donnée, numérisation.
- `/logistique/archives/:id` : métadonnées, conservation, versions, élimination.
- `/logistique/missions/:id` : ordre de mission imprimable, frais au barème, visa d'accueil, lien vers
  `/finances/missions/:id`. Le formulaire de demande de `/finances/missions` renvoie désormais vers la Logistique.

## Tests

`apps/logistique/tests.py` (15) : calcul au barème ; numérotation et droits d'enregistrement ; imputation, notification,
visibilité et traitement ; retard et départ en réponse (à l'enregistrement et après coup) ; niveaux d'accès et
téléchargement ; versions et recherche plein texte ; élimination ; durée de conservation bornée ; extraction (UTF-16,
octets nuls, .docx démesuré) ; demande de mission, avance et montants démesurés ; visa ; stock, bon de sortie et
alerte ; immobilisation, sortie et remise en service ; réservations, dont le contrôle refait à l'écriture.

## Questions ouvertes

- Rôles du secrétariat : Direction et Finances faute de rôle « assistant administratif » ou « logisticien ».
- Barème par zone seulement : faut-il des taux par catégorie de personnel (cadre, agent) ?
- Approbation par la Direction (circuit existant) plutôt que par le supérieur hiérarchique du Personnel.
- Faut-il exiger le visa d'accueil avant le dépôt du rapport ? (non bloquant aujourd'hui)
- Niveaux d'accès des archives : trois niveaux fixes ; une habilitation par personne ou par rubrique est-elle attendue ?
- Durées de conservation à saisir rubrique par rubrique selon le manuel III.4.
- Numérotation sur trois chiffres : au-delà de 999 courriers par an et par sens, l'aide commune `numero_suivant` est à
  revoir.
