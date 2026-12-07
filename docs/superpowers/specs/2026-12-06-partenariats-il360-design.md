# IMPACT'LAB 360 — Partenariats et conventions (M31), première version de bout en bout

Date : 06/12/2026. Source : cahier des charges IMPACT'LAB 360 V1.1 du 06/11/2026, bloc G, module M31 (« le CDC »), et le tableau des circuits (« Convention de partenariat : seuil paramétrable ; Responsable Programmes → RAF → DE ; PCA au-delà du seuil »). Conception validée le 06/12/2026 (périmètre « De bout en bout, simplifié »).

## But

Gérer la relation avec tous les partenaires d'Impact'Lab, de l'identification à l'évaluation, ainsi que les conventions, accords de consortium et sous-subventions : savoir à tout moment où en est chaque partenariat, ce qui a été signé, ce qui est dû et si la relation se porte bien. Utilisateurs : Direction Exécutive et adjointe, Responsable Programmes, RAF, chargé(e)s de projets.

## Périmètre

| Exigence du CDC | Couvert ici | Reporté |
|---|---|---|
| M31-01 Registre (CRM) | fiche partenaire (8 catégories du CDC), contacts, entités concernées (texte), intérêt stratégique, cartographie influence / intérêt, journal des échanges, réunions et engagements avec suites | entités structurées (M22) |
| M31-02 Cycle de vie | 6 étapes et la clôture, diligence (4 vérifications avec pièce), grille de capacités (6 domaines) et niveau de risque, passages contrôlés | criblage automatique contre les listes de sanctions |
| M31-03 Conventions | 4 types, modèles de clauses, circuit Responsable → RAF → DE, deuxième signature de la Direction (PCA) au-delà du seuil, scan signé, obligations (rapports, audits, visibilité), échéances, avenants, alertes | signature électronique |
| M31-04 Sous-subventions | tranches conditionnées à un rapport remis et, pour un rapport financier, aux pièces de dépenses vérifiées ; risque et capacités du partenaire sur la convention | appel à candidatures et sélection, paiement par les décaissements (le versement est enregistré) |
| M31-05 Visibilité | obligations de type visibilité avec preuve ; leur liste forme le plan de communication partenaires | — |
| M31-06 Évaluation | évaluation annuelle (valeur ajoutée, qualité de la relation, avis du partenaire sur Impact'Lab), score de santé, décision renouveler ou clore | questionnaire envoyé au partenaire |
| M31-07 Vue à 360° | conventions, obligations dues, échanges ; par la fiche bailleur liée : financements et projets, propositions M29, opportunités M30, risques M28 | — |
| M31-08 Portail partenaire | — | tout (M24) |

L'évaluation des risques d'un nouveau partenariat (M28-07) passe par la diligence et la grille de capacités ; aucun risque n'est créé dans M28.

## Données

Application Django `apps.partenariats`. Aucun modèle d'une autre application n'est modifié. Un partenaire peut être relié (un pour un, facultatif) à une fiche `financements.Bailleur` : c'est ce lien qui ouvre la vue à 360° sur les financements, propositions, opportunités et risques, tous rattachés au bailleur.

- `Reglage` (une seule ligne) : seuil au-delà duquel une deuxième personne de la Direction signe pour le PCA (25 000 000 FCFA par défaut).
- `ModeleConvention` : libellé, type de convention, clauses.
- `Partenaire` : nom, sigle, catégorie (financier, technique, institutionnel, public, académique, privé, associatif, média), pays, adresse, site, courriel, téléphone, entités concernées, intérêt stratégique, influence et intérêt (1 à 5, facultatifs), bailleur lié, responsable du suivi, étape (identification, diligence, capacités, formalisation, mise en œuvre, évaluation, clôturé), motif de clôture, date de création.
- `Contact` : nom, fonction, courriel, téléphone, principal.
- `Interaction` : type (échange, réunion, engagement, autre), date, objet, compte rendu, suite à donner, échéance, faite, auteur.
- `Verification` (diligence) : libellé, résultat (en attente, conforme, réserve, non conforme), commentaire, pièce, date, auteur. Créées à la création du partenaire : documents légaux, états financiers, listes de sanctions (ONU, UE, OFAC), intégrité et références.
- `Capacite` : domaine, note de 1 à 4 (vide tant qu'elle n'est pas donnée), commentaire. Créées à la création du partenaire : gouvernance, finances, programmes, suivi-évaluation, protection, genre.
- `Convention` : référence CONV-AAAA-NNN posée à l'enregistrement, partenaire, type (protocole d'accord, convention de partenariat, accord de consortium, convention de sous-subvention), objet, projet (facultatif), opportunité M30 (facultative, pour un accord de consortium), montant (FCFA), dates de début et de fin, clauses, scan signé, statut (brouillon, chez le RAF, chez la DE, deuxième signature, signée, résiliée), date de signature, motif de résiliation.
- `Visa` : convention, étape, décision (soumise, visée, signée, renvoyée, résiliée), auteur, date, commentaire.
- `Obligation` : convention, type (rapport narratif, rapport financier, audit, visibilité, autre), libellé, échéance, faite, date, preuve, pièces de dépenses vérifiées (et par qui), notes.
- `Avenant` : convention, numéro, objet, date, nouvelle date de fin, nouveau montant, fichier.
- `Tranche` : convention de sous-subvention, numéro, montant, date prévue, obligation qui la conditionne, statut (prévue, versée), date et auteur du versement.
- `Evaluation` : partenaire, année, date, valeur ajoutée, qualité de la relation, avis du partenaire sur Impact'Lab (1 à 5), commentaire, décision (renouveler, clore), auteur.

## Règles

1. Cycle de vie (Direction ou Responsable, action « avancer ») : identification → diligence sans condition ; diligence → capacités quand les quatre vérifications ont un résultat et qu'aucune n'est « non conforme » ; capacités → formalisation quand tous les domaines sont notés ; formalisation → mise en œuvre d'office à la signature d'une convention ; mise en œuvre → évaluation à la main. La Direction peut clore à toute étape, motif obligatoire.
2. Niveau de risque des capacités : moyenne des notes ≥ 3 faible, ≥ 2 modéré, sinon élevé ; aucun niveau tant qu'une note manque.
3. Cartographie : influence et intérêt « hauts » à 4 ou 5. Haut / haut : gérer étroitement ; influence haute seule : satisfaire ; intérêt haut seul : tenir informé ; sinon surveiller. Non placé tant qu'une des deux notes manque.
4. Circuit d'une convention : la Direction ou un Responsable la soumet (objet, dates de début et de fin renseignées, partenaire arrivé à la formalisation ou au-delà, non clôturé) ; le RAF (Finances ou Direction) la vise ou la renvoie ; la DE (Direction) la signe ou la renvoie. Au-delà du seuil, la signature de la DE la passe en « deuxième signature » : une autre personne de la Direction signe pour le PCA. Tout renvoi demande un motif et ramène la convention en brouillon. Chaque étape laisse un visa. Seule une convention en brouillon se modifie ou se supprime ; le scan signé se dépose à tout moment avant la résiliation. La Direction résilie une convention signée, motif obligatoire.
5. Avenant (Direction, convention signée) : numéro suivant ; la nouvelle date de fin et le nouveau montant remplacent ceux de la convention ; le montant ne descend pas sous le total des tranches.
6. Tranches (convention de sous-subvention) : leur total ne dépasse pas le montant de la convention ; seule une tranche prévue se modifie. Versement (Finances ou Direction) : convention signée, et obligation qui conditionne la tranche faite, avec pièces de dépenses vérifiées s'il s'agit d'un rapport financier. La vérification des pièces revient aux Finances ou à la Direction, sur une obligation faite.
7. Score de santé (0 à 100) : moyenne des composantes disponibles parmi le taux d'obligations échues tenues (conventions signées ou résiliées du partenaire) et les trois notes de la dernière évaluation (note × 20) ; aucun score sans évaluation. ≥ 75 bon, ≥ 50 à surveiller, sinon critique. Une évaluation se saisit en mise en œuvre ou à l'étape évaluation ; « renouveler » ramène le partenaire en mise en œuvre, « clore » le clôture (commentaire obligatoire, repris comme motif).
8. Alertes (calculées à la lecture) : convention signée échue, ou qui se termine dans les 60 jours ; obligation non faite en retard, ou due dans les 30 jours ; tranche prévue dont la date est passée et la condition non remplie ; réserve à la diligence ; partenaire en mise en œuvre sans évaluation depuis plus d'un an (depuis la dernière évaluation, à défaut la première signature).
9. Droits : lecture pour les rôles de pilotage (direction, responsable, merl, finances) ; saisie des partenaires, contacts, échanges, diligence, capacités, conventions en brouillon, obligations, tranches et évaluations pour direction et responsable ; visa, vérification des pièces et versement pour finances et direction ; signature, deuxième signature, résiliation, avenants, clôture, réglage et modèles pour la direction.

## API

Sous `/api/partenariats/` : `reglage/`, `modeles/`, `choix/`, `partenaires/` (liste avec étape, cartographie, niveau de risque, score de santé et alertes ; création), `partenaires/<id>/` (fiche complète), `partenaires/<id>/<action>/` (avancer, clore), `partenaires/<id>/vue360/`, `contacts/`, `interactions/`, `verifications/<id>/`, `capacites/<id>/`, `evaluations/`, `conventions/` (liste, création), `conventions/<id>/` (fiche avec visas, obligations, avenants, tranches, alertes), `conventions/<id>/<action>/` (soumettre, viser, signer, renvoyer, resilier), `obligations/`, `obligations/<id>/verifier/`, `avenants/`, `tranches/`, `tranches/<id>/verser/`, `echeances/` (obligations à faire et tranches à verser, tous partenaires).

## Écrans

- « Partenariats et conventions » dans la rubrique « Mobilisation des ressources » : onglets Partenaires (liste, filtres par catégorie et étape, cartographie influence / intérêt, nouveau partenaire), Conventions (liste, filtre par statut, alertes), Échéances et visibilité (obligations à rendre, plan de communication, tranches à verser), Réglages (seuil, modèles de convention).
- Fiche d'un partenaire : étape en cours et actions ; onglets Fiche (identité, contacts), Diligence, Capacités, Échanges, Évaluations (score de santé), Vue 360°.
- Fiche d'une convention : bandeau du circuit avec les visas ; onglets Convention (clauses, scan signé), Obligations, Avenants, Tranches (sous-subvention).

## Tests

Référence ; passages du cycle de vie refusés tant que la diligence ou la grille est incomplète ; niveau de risque ; circuit complet avec deuxième signature au-delà du seuil (et refus du même signataire) ; soumission refusée avant la formalisation ; passage en mise en œuvre à la signature ; avenant ; tranche refusée tant que le rapport financier n'est pas vérifié, et total plafonné ; score de santé ; alertes ; droits ; vue à 360° par le bailleur lié.

## Questions ouvertes

- Le seuil de 25 000 000 FCFA pour la deuxième signature est une valeur de départ à faire confirmer par la DE et le PCA.
- Le PCA n'a pas de rôle dans la plateforme : la deuxième signature est donnée par un autre compte de la Direction, comme pour la double approbation des décaissements.
- Le rôle « chargé(e) de projets » n'a pas accès au module (rôle Équipe terrain) ; à ouvrir en lecture si la DE le souhaite.
