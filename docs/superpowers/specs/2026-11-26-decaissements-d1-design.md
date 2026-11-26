# Décaissements, lot D1 : de la réquisition à l'approbation — conception

Date : 26/11/2026. Sources : notes manuscrites de l'utilisateur (trois premières étapes du circuit), cahier des charges IMPACT'LAB 360 V1.1 (M17-02, M18-01, M18-02, M20-03, M20-05, §10 « Circuits de validation et seuils », §12.3), maquette `Impact-Lab-GDC/finance-manager` (menu et référence REQ-AAAA-NNN).

## But

Faire passer toute dépense d'Impact'Lab par la plateforme, de la demande au paiement. Le lot D1 couvre les quatre premières étapes :

1. **Demande** : formulaire de réquisition (projet, activité facultative, objet, justification).
2. **Chiffrage sur la période** : lignes de besoin (quantité × prix unitaire × nombre de mois à partir d'un premier mois), total et échéancier mensuel calculés.
3. **Vérification finance** : l'équipe finance impute la demande sur une ou plusieurs lignes budgétaires du projet ; le disponible de chaque ligne est affiché ; un dépassement exige une dérogation motivée.
4. **Approbation** : Direction ; au-delà de 50 000 FCFA, approbation renforcée par une deuxième personne de la Direction.

Les lots suivants : D2 (mise en concurrence, bon de commande, réception, facture), D3 (paiement, caisse, double signature, avances, rapport financier par bailleur).

## Données

Application Django `apps.decaissements`.

| Modèle | Rôle |
|---|---|
| `LigneBudgetaire` | Ligne du budget d'un projet au format du bailleur : projet, convention facultative, code, libellé, montant prévu (FCFA entiers). |
| `Requisition` | Demande : référence REQ-AAAA-NNN posée à la création, projet, activité, demandeur, objet, justification, statut. |
| `LigneBesoin` | Désignation, quantité, prix unitaire, premier mois, nombre de mois. |
| `Imputation` | Part d'une réquisition sur une ligne budgétaire, posée par la vérification. |
| `Decision` | Piste d'audit : étape, sens (validée, renvoyée, rejetée), auteur, commentaire, dérogation, date. |

Statuts : brouillon → à vérifier → à approuver → approuvée ; rejetée est définitif ; un renvoi ramène au brouillon et efface les imputations.

Situation d'une ligne budgétaire : prévu ; réservé (demandes à approuver) ; engagé (demandes approuvées) ; disponible = prévu − réservé − engagé. Le lot D2 déplacera l'engagement au bon de commande.

## Règles (module `regles.py`)

- Seul le demandeur modifie, soumet ou supprime sa demande, et seulement au brouillon. Une demande soumise a au moins une ligne de besoin et un total positif.
- Vérification : rôle finances, jamais le demandeur ; la somme des imputations égale le total ; chaque ligne appartient au projet de la demande ; une imputation au-delà du disponible exige un commentaire, enregistré comme dérogation.
- Approbation : rôle direction, jamais le demandeur ni le vérificateur ; une personne n'approuve qu'une fois ; deux personnes distinctes au-delà de 50 000 FCFA (seuil en constante, à rendre paramétrable avec le moteur de règles M04).
- Renvoi et rejet : par le vérificateur à l'étape de vérification, par la Direction à l'étape d'approbation ; motif obligatoire.

## API

Sous `/api/decaissements/` : `projets/` (projets et activités, pour tout utilisateur connecté), `lignes/` et `lignes/<id>/` (lecture : direction, finances, responsable, MERL ; écriture : direction, finances), `requisitions/` et `requisitions/<id>/` (la direction et les finances voient tout, les autres leurs propres demandes), `requisitions/<id>/<action>/` avec `soumettre`, `verifier`, `approuver`, `renvoyer`, `rejeter`. La fiche renvoie aussi les actions permises à la personne connectée.

## Écrans

Nouvelle rubrique « Finances » du menu : Réquisitions, Budgets des projets, Financements (déplacé depuis « Ressources »). Pages `/finances/requisitions`, `/finances/requisitions/nouvelle`, `/finances/requisitions/:id`, `/finances/budgets`. Ces écrans sont les premiers construits avec Tailwind CSS et des composants façon shadcn/ui aux couleurs de la charte ; les autres pages passeront ensuite. L'accueil affiche les demandes à vérifier (finances) et à approuver (direction).

## Hors périmètre de D1

Signature électronique, pièces jointes, notifications par courriel, délégations et intérims, seuils paramétrables à l'écran, lien avec les lignes PTBA, devises autres que le FCFA, rattachement du suivi Conductor au projet Going Beyond.
