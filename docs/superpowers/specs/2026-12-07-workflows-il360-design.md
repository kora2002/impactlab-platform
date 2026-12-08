# M20 — Référentiel des procédures et moteur de workflows (IMPACT'LAB 360)

## But

Publier le manuel de procédures dans la plateforme, versionné par note numérotée, et faire tourner les circuits de validation
qui n'existent pas encore dans un module, avec signature simple de chaque décision, journal d'audit non modifiable et
indicateurs de contrôle interne. Exigences M20-01 à M20-08 du cahier des charges et § 10 « Circuits de validation et seuils ».

Les circuits déjà codés dans les modules (réquisitions, bons de commande, réception et paiement dans `apps/decaissements`,
congés dans `apps/personnel`, conventions, propositions, alertes éthiques…) ne sont pas réécrits : le référentiel les décrit
et renvoie vers leur écran ; le moteur sert aux circuits sans module.

## Périmètre

| Exigence | Fait ici | Reste |
| :-- | :-- | :-- |
| M20-01 (E) Manuel publié, aide contextuelle | Procédures structurées (objet, champ, règles, acteurs, documents, modèles) ; composant `<AideProcedure code="…" />` | Poser le composant sur les écrans des autres modules ; texte intégral du manuel à saisir (la bibliothèque livre titres, rubriques, seuils et acteurs) |
| M20-02 (E) Moteur paramétrable | Circuits et étapes à l'écran : ordre, rôle, seuil de montant, délai en jours ouvrés, rôle d'escalade ; délégations et intérims datés ; retard et escalade calculés | Conditions par type, projet, bailleur ; acteurs par entité (M22) ; jours fériés |
| M20-03 (E) Bibliothèque | 20 circuits livrés en données initiales ; 16 marqués « exécutés par un module » avec leur écran, 4 sur le moteur (paie, recrutement, révision budgétaire, rapport mensuel) | Migrer un jour les circuits codés vers le moteur |
| M20-04 (E) Signature | Horodatage, identité du compte, empreinte SHA-256 du contenu validé chaînée à l'étape précédente ; contrôle « intacte / altérée » | Signature à valeur probante (certificat, prestataire qualifié) ; documents signés des autres modules |
| M20-05 (E) Journal d'audit | Intergiciel : chaque écriture d'un compte connecté (qui, quand, IP, navigateur, chemin, réponse) ; valeurs avant / après pour les objets du module ; ni modification ni suppression par l'API ou l'admin | Valeurs avant / après des autres modules ; écritures anonymes (clé d'API M24) |
| M20-06 (E) Versions du manuel | Notes numérotées du PCA ou de la DE ; versions publiées figées ; la demande garde la version en vigueur à sa date | — |
| M20-07 (E) Modèles de documents | Modèles à champs `{{nom}}`, pré-remplis depuis une demande, page imprimable | Modèles des annexes réelles du manuel à saisir ; export PDF |
| M20-08 (I) Indicateurs | Par circuit du moteur : demandes, en cours, délai moyen, rejets, dossiers bloqués | Dérogations ; indicateurs des circuits codés dans les modules |

Aucune signature qualifiée ni envoi de courriel : la signature est une **signature simple** (traçabilité interne), **elle n'a
pas de valeur probante** au sens d'une signature électronique qualifiée ; les avis passent par les notifications internes.

## Données (`apps.workflows`)

- `Note` : numéro (celui de la note signée, unique), auteur `pca` ou `de`, objet, date, fichier, saisie par.
- `Procedure` : une ligne par version — code (commun aux versions), version, titre, rubrique du manuel, objet, champ
  d'application, règles, acteurs, documents, modèles, note, date d'effet, publiée par et le. Unique (code, version).
- `Circuit` : code, libellé, source, condition en clair, code de procédure, module et écran qui l'exécutent déjà, actif.
- `Etape` : circuit, ordre, libellé, rôle, seuil (FCFA), délai (jours ouvrés), rôle d'escalade.
- `Delegation` : nature (délégation de signature, intérim), titulaire, remplaçant, début, fin, motif.
- `Demande` : `DEM-AAAA-NNN`, circuit, version de procédure, objet, montant, description, demandeur, statut (en cours,
  approuvée, rejetée), dates de dépôt et de clôture.
- `Validation` : étape copiée du circuit à la création (ordre, libellé, rôle, délai, escalade), début, décision, auteur,
  pour le compte de, date, commentaire, empreinte, date d'escalade.
- `Modele` : code, titre, annexe, corps à champs `{{nom}}`.
- `Journal` : date, compte et identifiant, méthode, chemin, statut de la réponse, IP, navigateur, objet, avant, après.

## Règles

1. Une procédure publiée ne se modifie ni ne se supprime. Une nouvelle version d'un code existant exige une note du PCA ou
   de la DE et une date d'effet au moins égale à celle de la dernière version.
2. La version en vigueur à une date est la plus récente déjà entrée en vigueur ; les autres sont « remplacées » ou « à venir ».
3. À la création, la demande retient la version en vigueur ce jour-là et copie les étapes du circuit dont le seuil est vide
   ou inférieur au montant ; modifier le circuit ensuite ne touche pas les demandes déposées.
4. Un circuit exécuté par un module, ou désactivé, refuse les demandes du moteur. Le code d'un circuit existant ne change
   plus : il entre dans les signatures, et le changer les ferait toutes passer pour « altérées ».
5. L'étape en cours revient au rôle de l'étape, au remplaçant désigné d'un titulaire de ce rôle pendant sa période (la
   décision mentionne le titulaire), ou, délai dépassé, au rôle d'escalade (Direction par défaut), qui voit alors la
   demande. Une délégation dont le titulaire est le demandeur ne donne aucun droit sur sa demande.
6. Le demandeur ne valide jamais sa propre demande. Un rejet exige un motif et clôt la demande. La décision nomme l'étape
   visée : une étape qui n'est plus en cours est refusée, et un double clic ne valide pas deux étapes. Une même personne
   ne signe qu'une étape d'une demande, elle-même ou par un remplaçant : un circuit qui passe deux fois par le même rôle
   (paie, révision budgétaire) demande deux comptes de ce rôle.
7. Échéance : début de l'étape + délai en jours ouvrés (lundi à vendredi, fériés non déduits). Au-delà, l'étape est en
   retard et le dossier « bloqué ». La commande `escalader_circuits` (à planifier chaque jour) prévient une fois le rôle
   d'escalade.
8. Signature : à chaque décision, empreinte SHA-256 du contenu validé (référence, circuit, version de procédure, objet,
   montant, description, nombre d'étapes, étape, décision, statut de la demande après la décision, commentaire, auteur,
   remplacé, date à la seconde, empreinte précédente). Si le dossier change après coup, ou si une décision prise n'a pas
   d'empreinte, la signature apparaît « altérée ».
9. Notifications : l'étape suivante notifie son rôle ; la clôture notifie le demandeur.
10. Journal : l'intergiciel `apps.workflows.journal.JournalMiddleware` inscrit toute requête POST, PUT, PATCH ou DELETE d'un
    compte connecté, quelle que soit l'application ; les requêtes anonymes (signalement éthique public, connexion) ne sont
    pas inscrites, pour ne pas lever l'anonymat. Une panne d'écriture du journal est consignée dans les journaux du serveur
    sans changer la réponse, l'écriture métier étant déjà enregistrée. Le modèle refuse modification et suppression, y
    compris en masse ; l'admin est en lecture seule ; l'API n'offre que la lecture, à la Direction.
11. Droits : lecture du référentiel par tout le personnel ; circuits, étapes et modèles paramétrés par la Direction et les
    Finances (RAF) ; notes, versions et délégations par la Direction ; indicateurs pour la Direction et les Finances.
    Demandes : la Direction et les Finances voient tout, les autres leurs demandes et celles qui passent par leur rôle.

## API (`/api/workflows/`)

`choix/`, `notes/`, `procedures/` (+ `?code=`, `<id>/` en lecture), `aide/<code>/`, `circuits/` (+ `<id>/`), `etapes/`
(+ `<id>/`), `delegations/` (+ `<id>/`), `demandes/` (+ `?statut=`, `<id>/`, `<id>/approuver|rejeter/` avec
`{etape, commentaire}`), `modeles/` (+ `<id>/?demande=`), `journal/` (paginé, `?compte=&chemin=&du=&au=`), `indicateurs/`.
Un paramètre mal formé (`?demande=abc`, date invalide, commentaire qui n'est pas du texte) répond 400.

## Écrans

- `/procedures` (menu Gouvernance › Procédures et circuits) : onglets Manuel (procédures et notes), Circuits (bibliothèque et
  paramétrage), Demandes, Délégations et intérims, Modèles de documents, Indicateurs, Journal d'audit — selon le rôle.
- `/procedures/manuel/:code` : version choisie, historique des versions, publication d'une nouvelle version.
- `/procedures/demandes/:id` : dossier, étapes signées (empreinte, intacte ou altérée), décision, document pré-rempli.
- `/procedures/modeles/:id/imprimer?demande=` : champs à compléter et page imprimable.

## Tests

Bibliothèque livrée et refus des circuits de module, aide contextuelle ; étapes selon le montant, circuit complet et
signature altérée ; refus (rôle, demandeur, motif, demande close) ; délégation et intérim ; retard, escalade et
indicateurs ; versions du manuel (note exigée, date, version figée, version applicable) ; journal (intergiciel, avant /
après, autre module, non modifiable, droits) ; modèle pré-rempli ; étape visée et une signature par personne ; panne du
journal sans effet sur la réponse ; empreinte couvrant statut et nombre d'étapes ; remplaçant du demandeur sans droit ;
code de circuit figé ; entrées mal formées ; rôle d'escalade qui voit et tranche ; annulation de la bibliothèque qui garde
le reste (16 tests).

## Questions ouvertes

- Rôles : la plateforme n'a que cinq rôles ; PCA, CA, comité budgétaire et RH sont rattachés à Direction ou Finances.
- Délais par étape (2 à 60 jours ouvrés) choisis par défaut, hors ceux du cahier des charges (révision ≤ 3 semaines,
  rapport mensuel à J+10, alertes éthiques).
- Date d'entrée en vigueur du manuel actuel : 1er janvier 2026 par défaut.
- Circuit de recrutement : étapes proposées (responsable, RAF, DE), à confirmer.
- Adresse IP : celle vue par le serveur ; derrière un proxy inverse, il faut lui faire transmettre l'adresse réelle.
