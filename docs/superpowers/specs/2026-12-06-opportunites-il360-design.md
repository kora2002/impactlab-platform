# IMPACT'LAB 360 — Veille et suivi des appels d'offres et appels à projets (M30), première version de bout en bout

Date : 06/12/2026. Source : cahier des charges IMPACT'LAB 360 V1.1 du 06/11/2026, bloc G, module M30 (« le CDC »), et le tableau des circuits (« Go / No-Go d'une opportunité : Responsable Programmes (grille de notation) → DE »). Conception validée le 06/12/2026 (périmètre « De bout en bout, simplifié »).

## But

Repérer, qualifier et suivre jusqu'à leur issue les appels auxquels Impact'Lab peut répondre, seul ou en consortium : décider Go ou No-Go sur une grille commune, ne rien rater des échéances, garder à jour les pièces administratives de soumission et voir ce que la mobilisation des ressources rapporte face au besoin du plan. Utilisateurs : Responsable Programmes, Direction Exécutive, RAF, S&E.

## Périmètre

| Exigence du CDC | Couvert ici | Reporté |
|---|---|---|
| M30-01 Veille | saisie des opportunités, sources réglables (bailleur, portail, ambassade, fondation, autre), étiquettes (thème, pays, type, montant, axe du plan), axe proposé d'office | réception d'alertes par courriel, flux de veille automatiques |
| M30-02 Fiche | bailleur, référence de l'appel, objet, lots, montant ou plafond, cofinancement exigé, critères d'éligibilité et d'évaluation, dates (questions, visite, dépôt), lien et fichier de l'appel | plusieurs fichiers par appel |
| M30-03 Go / No-Go | grille pondérée réglable (7 critères du CDC au départ), avis des responsables, décision de la DE | — |
| M30-04 Rétroplanning | 8 tâches type calculées depuis la date de dépôt au moment du Go, assignables ; alertes J-15, J-7, J-2 et tâches en retard | alertes envoyées par courriel |
| M30-05 Pièces administratives | registre commun (récépissé, attestations fiscale et sociale, états financiers, attestations de référence, autre) avec date de validité, alertes expirée et expire sous 30 jours | — |
| M30-06 Consortium | rôle d'Impact'Lab, partenaires avec rôle, tâches, part du budget, lettre d'engagement reçue | accord de consortium (M31) |
| M30-07 Suivi post-soumission | journal (accusé de réception, clarification, négociation, résultat, débriefing), résultat, débriefing et leçons apprises | — |
| M30-08 Pipeline | sollicité, obtenu, en attente et en attente pondéré par la probabilité ; taux de succès par bailleur, thème et type ; besoin à mobiliser de l'année (MAB du plan en exécution, PTBA s'il existe) | — |
| M30-09 Lien avec les achats (M18) | — | tout |

L'évaluation des risques au Go / No-Go (M28-07) passe par le critère « risques » de la grille ; aucun risque n'est créé dans M28.

## Données

Application Django `apps.opportunites`. Aucun modèle d'une autre application n'est modifié.

- `Reglage` (une seule ligne) : seuil conseillé pour un Go, en % (60 par défaut).
- `CritereGrille` : libellé, poids (entier ≥ 1), ordre, actif. Créés à la première lecture s'il n'y en a aucun : alignement stratégique, éligibilité, chances de succès, capacités, cofinancement, risques, rentabilité (poids 1).
- `Source` : nom, type, lien, bailleur facultatif.
- `Opportunite` : référence OPP-AAAA-NNN posée à l'enregistrement, intitulé (objet), type (appel à projets, appel à propositions, appel d'offres de services, manifestation d'intérêt), bailleur (obligatoire), source, référence de l'appel, lots, montant ou plafond (FCFA), cofinancement exigé (%), critères d'éligibilité, critères d'évaluation, date des questions, date de visite, date limite de dépôt (obligatoire), lien, fichier, thème, pays, axe (`planification.AxeStrategique`, facultatif), programme (facultatif, exigé au Go), responsable (utilisateur), rôle (seul, chef de file, membre), probabilité de succès (%, 30 par défaut), montant sollicité, montant obtenu, statut, date et auteur de la décision, motif de la décision, date de soumission, débriefing, leçons, proposition liée (`propositions.Proposition`, un pour un, facultative).
- `Note` : opportunité, libellé, poids (copiés de la grille à la création de l'opportunité, figés ensuite), note de 0 à 5 (vide tant qu'elle n'est pas donnée).
- `Avis` : opportunité, auteur, avis (Go, No-Go, réserve), commentaire, date.
- `Tache` : opportunité, libellé, échéance, assignée à, faite.
- `Partenaire` : opportunité, nom, rôle (chef de file, membre), tâches, part du budget (FCFA), lettre d'engagement reçue.
- `Evenement` : opportunité, type (accusé de réception, clarification, négociation, résultat, débriefing, autre), date, description, auteur.
- `Piece` : type, libellé, fichier, date d'émission, date de validité (facultative), notes.

Statuts d'une opportunité : en veille, chez la DE, Go, No-Go, soumise, retenue, rejetée, abandonnée.

## Règles

1. Score de la grille = Σ(note × poids) / Σ(5 × poids) × 100, arrondi à l'entier ; vide tant qu'une note manque. Au-dessus du seuil, l'écran conseille un Go ; la DE décide.
2. À la création, si l'axe n'est pas donné, l'axe du plan dont le libellé partage le plus de mots (5 lettres et plus, sans accents) avec l'intitulé et le thème est posé d'office ; aucun mot commun, aucun axe.
3. Transmettre à la DE (Direction ou Responsable) : opportunité en veille, toutes les notes données. La DE seule décide : Go, ou No-Go avec motif obligatoire. Elle peut renvoyer en veille avec un commentaire.
4. Go : le programme doit être choisi. Une proposition M29 est créée (intitulé, bailleur, programme, référence de l'appel, date limite, plafond ; note conceptuelle pour une manifestation d'intérêt, proposition complète sinon ; rédacteur = responsable de l'opportunité, à défaut la DE), initialisée comme dans M29. Le rétroplanning est créé : analyse du dossier et répartition des rôles (J-21), questions au bailleur (date des questions, à défaut J-18), collecte des pièces administratives (J-14), premier jet technique (J-12), budget (J-10), relecture et contrôle de conformité (J-5), validation et signature DE (J-3), dépôt (J-1) ; une échéance déjà passée devient aujourd'hui.
5. Une fois la proposition liée, la soumission, la retenue et le rejet se font dans M29 et l'opportunité suit (date de soumission, montant obtenu = montant demandé au bailleur, motifs et leçons). Sans proposition liée, la Direction marque elle-même l'opportunité soumise, retenue (montant obtenu) ou rejetée. Abandon possible avant la décision du bailleur.
6. Alertes (calculées à la lecture) : dépôt dans 15, 7 ou 2 jours ou moins pour une opportunité en veille, chez la DE ou Go ; tâche non faite dont l'échéance est passée ; pièce expirée, ou qui expire dans les 30 jours.
7. Pipeline de l'année (date limite dans l'année) : sollicité = montant demandé de la proposition liée dès qu'elle a un budget, à défaut montant sollicité, à défaut plafond ; en attente = Go et soumises ; pondéré = Σ en attente × probabilité ; obtenu = Σ montants obtenus des retenues ; taux de succès = retenues ÷ (retenues + rejetées). Besoin à mobiliser : budget − financement extérieur − fonds propres de l'année dans la MAB du plan en exécution (à défaut le plus récent), et dans le PTBA de l'année s'il existe.
8. Droits : lecture pour les rôles de pilotage (direction, responsable, merl, finances) ; saisie des opportunités, notes, tâches, partenaires et événements pour direction et responsable ; avis pour les rôles de pilotage ; décision, réglages, sources pour la direction ; pièces pour direction, finances et responsable.

## API

Sous `/api/opportunites/` : `reglage/`, `criteres/`, `sources/`, `opportunites/` (liste avec score et alertes, création), `opportunites/<id>/` (fiche complète), `opportunites/<id>/<action>/` (transmettre, renvoyer, go, no_go, soumettre, retenir, rejeter, abandonner), `notes/<id>/`, `avis/`, `taches/`, `partenaires/`, `evenements/` (et leurs détails), `pieces/`, `alertes/`, `pipeline/?annee=`, `choix/`.

## Écrans

- « Appels et opportunités » dans la rubrique « Mobilisation des ressources » : onglets Opportunités (liste, filtre par statut, alertes, nouvelle opportunité), Pipeline, Pièces administratives, Réglages (grille, seuil, sources).
- Fiche d'une opportunité : bandeau du circuit avec les avis et les décisions, lien vers la proposition créée ; onglets Fiche, Grille, Rétroplanning, Consortium, Suivi.

## Tests

Référence ; score de la grille ; transmission refusée tant que la grille est incomplète ; décision réservée à la DE ; Go qui crée la proposition et le rétroplanning ; No-Go sans motif refusé ; alertes de dépôt et expiration des pièces ; chiffres du pipeline ; opportunité retenue quand M29 retient la proposition ; axe proposé d'office.

## Questions ouvertes

- Le seuil conseillé de 60 % et les poids égaux sont des valeurs de départ à faire confirmer par la DE.
- Le rôle « chargé(e) de mobilisation des ressources » n'existe pas dans la plateforme : il saisit avec le rôle Responsable.
