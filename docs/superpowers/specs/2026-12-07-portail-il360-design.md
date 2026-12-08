# M24 — Portail et intégrations aux plateformes Impact'Lab (IMPACT'LAB 360)

## But

Faire d'IMPACT'LAB 360 le socle de données et d'identité de l'écosystème numérique d'Impact'Lab : les plateformes (site web, Academy, incubation, ASSO-PRO, Blêblê, outils de collecte) lisent l'API avec une clé et reçoivent des webhooks signés ; le registre des bénéficiaires est dédoublonné et le consentement tracé ; membres, bénévoles, consultants, bailleurs et partenaires, donateurs ont un espace extranet en lecture ; cotisations et dons se paient en ligne (simulé) ; les objets principaux s'exportent en CSV et JSON et les bénéficiaires s'importent en CSV. Exigences M24-01 à M24-06 du cahier des charges.

## Périmètre retenu (« Tout, simplifié »)

| Exigence | Fait ici | Reste |
| --- | --- | --- |
| M24-01 SSO OpenID Connect, comptes et rôles centralisés | Applications clientes (une par plateforme) : clé d'API aléatoire gardée hachée, portées en lecture, dernier usage, révocation définitive. Comptes et rôles restent ceux d'IMPACT'LAB 360 (page Équipe, comptes du portail). | Fournisseur OpenID Connect : voir « Vers l'OIDC » ci-dessous. |
| M24-02 API REST documentée et webhooks | Documentation OpenAPI déjà exposée (`/api/schema/`, `/api/docs/`) ; les deux authentifications du module y sont décrites. Webhooks : abonnements (nom, adresse http/https, événements, secret), corps JSON signé HMAC-SHA256, journal des envois, bouton « Tester ». Événements : bénéficiaire créé, bénéficiaires importés, bénéficiaires fusionnés, don enregistré, cotisation ou adhésion payée, paiement en ligne confirmé. | Événements activités, indicateurs, projets ; nouvel essai automatique des envois échoués ; file de tâches (envoi synchrone aujourd'hui) ; appel épinglé sur l'adresse IP contrôlée (aujourd'hui, urllib résout le nom une seconde fois : un rebond DNS reste possible entre le contrôle et l'appel). |
| M24-03 Registre unique, dédoublonnage, consentement tracé | Détection des doublons par téléphone (sans indicatif ni espaces), e-mail (sans casse) et identifiant (sans espaces) ; fusion par la Direction ; identifiants multiples par fiche ; consentement au partage tracé (décision, source, auteur, date). Les plateformes ne lisent que les bénéficiaires ayant consenti. | Marquer deux fiches comme personnes distinctes (numéro familial partagé) ; dédoublonnage à la saisie dans l'écran Bénéficiaires. |
| M24-04 Portail extranet | Comptes du portail reliés à une fiche (membre, bénévole, consultant, bailleur ou partenaire, donateur), créés par la Direction ; pages `/portail` et `/portail/paiements` ; lecture seule de ses propres données ; changement de mot de passe. | Saisie depuis le portail (mise à jour de coordonnées, dépôt de livrables, candidature) ; espace public d'inscription. |
| M24-05 Paiements en ligne et rapprochement | Intention de paiement (référence PL-AAAA-NNN, opérateur Orange Money, MTN MoMo, Moov Money ou Wave), confirmation par un retour simulé : crée la cotisation (avec son reçu) ou le don (contrôle éthique et recette compris), ajoute une ligne au relevé du portefeuille Mobile Money pour le rapprochement, notifie les Finances. | **Agrégateur de paiement réel à brancher** (voir « Vers l'agrégateur ») ; prestations payantes ; encaissement automatique de la recette. |
| M24-06 Connecteurs d'import / export | Export CSV (Excel) et JSON : bénéficiaires, membres, projets, dons. Import CSV des bénéficiaires avec contrôle des doublons (registre et fichier) et rapport (créés, doublons écartés, erreurs). | Import Excel déjà disponible dans Bénéficiaires ; connecteur REST déjà disponible dans Connecteurs ; échange XLSForm (M25). |

Hors périmètre : aucun appel réel à un fournisseur d'identité ni de paiement ; aucun envoi de courriel ou de SMS.

## Données (`apps.portail`)

- `Application` : nom, plateforme (site, academy, incubation, asso_pro, bleble, collecte, autre), préfixe de la clé (10 caractères), empreinte SHA-256 de la clé, portées (bénéficiaires, membres, projets, dons), créée par et le, dernier usage, révoquée le.
- `Abonnement` : nom, adresse, événements, secret de signature, actif, créé par et le. `Envoi` : abonnement, événement, corps, code HTTP, réussi, erreur, date.
- `Identifiant` : bénéficiaire, nature (« Pièce d'identité » par défaut), valeur.
- `Consentement` : bénéficiaire, accordé ou retiré, source (formulaire papier, en ligne, accord oral, import), saisi par, date.
- `Fusion` : fiche gardée, copie des champs de la fiche supprimée (dont son ancien numéro), par, date.
- `ComptePortail` : compte de connexion (un pour un), espace, numéro de la fiche ; un seul compte par fiche.
- `PaiementEnLigne` : référence PL-AAAA-NNN, compte du portail, objet (cotisation ou don), opérateur, numéro Mobile Money, montant, année (cotisation), projet soutenu (don), statut (en attente, confirmé, échoué), référence de l'opérateur, dates ; cotisation, don et ligne de relevé produits.

Aucune migration dans les autres applications.

## Distinguer les comptes du portail

Un compte du portail est un compte `Utilisateur` ordinaire, au rôle « terrain » (le plus restreint), relié à sa fiche par `ComptePortail`. Ce choix ne touche ni les cinq rôles existants ni la table des comptes, et le cloisonnement ne dépend pas du rôle : l'authentification JWT du projet est remplacée par `JWTCloisonne`, identique à celle de simplejwt, qui refuse (403) à un compte du portail toute adresse hors de `/api/portail/espace/`, `/api/users/profil/` et `/api/users/changer-mdp/`. Même si quelqu'un lui donnait un rôle interne, il ne verrait rien d'autre. La réponse de connexion porte `utilisateur.portail` (l'espace, ou `null`) ; le frontend envoie alors le compte sur `/portail` et ne lui montre jamais les écrans internes. Une ligne ajoutée à `apps/users/views.py` (réponse de connexion).

Limite connue : ces comptes apparaissent dans la page Équipe et dans les listes de comptes internes avec le rôle « Équipe terrain » ; les exclure (`compte_portail__isnull=True`) le jour où l'on reprend ces listes.

## Règles

1. La clé d'une application (`il_` + 43 caractères aléatoires) n'est montrée qu'à sa création ; seule son empreinte SHA-256 est gardée. Une plateforme lit `GET /api/portail/donnees/<objet>/` avec l'en-tête `X-Cle-Api` : sans clé 401, clé inconnue ou révoquée 401, objet hors de ses portées 403. La révocation est définitive.
2. Les plateformes ne reçoivent que les bénéficiaires dont le dernier consentement enregistré est un accord.
3. Un webhook est un POST JSON `{evenement, date, donnees}` ; l'en-tête `X-Impactlab-Signature` vaut `sha256=` + HMAC-SHA256(secret, corps), `X-Impactlab-Evenement` porte l'événement. Le secret n'est montré qu'à la création. Les données envoyées sont minimales (numéros, montants) : le détail se lit par l'API, avec la clé et ses portées.
4. Les événements partent une fois la transaction validée, de façon synchrone (5 secondes au plus par abonnement). Tout l'envoi est protégé : un échec (adresse, réseau, données, journal) ne lève jamais d'exception, n'empêche jamais l'enregistrement, n'arrête pas l'envoi aux abonnements suivants, et s'inscrit au journal (ou, si le journal lui-même échoue, aux traces du serveur). Seules les adresses http et https sont acceptées ; une adresse qui résout vers une IP privée, de bouclage, lien-local ou réservée (169.254.169.254, localhost, 10.x…) est refusée à la saisie et à chaque envoi ; les redirections ne sont pas suivies (le code 3xx s'inscrit au journal comme un échec). L'import CSV émet un seul événement pour toutes les fiches créées.
5. Clés de dédoublonnage : les 10 derniers chiffres du téléphone (8 chiffres au moins), l'e-mail en minuscules, chaque identifiant sans espaces en majuscules. Deux fiches qui partagent une clé forment un groupe ; le groupe affiche les critères communs.
6. Seule la Direction fusionne. La fusion rattache à la fiche gardée tout ce qui visait le doublon (inscriptions, suivis, structures, documents, profil d'inclusion, identifiants, consentements…), complète les champs vides de la fiche gardée, garde une copie du doublon, supprime le doublon et émet l'événement « bénéficiaires fusionnés ». Si une ligne du doublon ne peut pas suivre parce que la fiche gardée a déjà son équivalent (même cohorte, même structure, même profil d'inclusion…), la fusion est refusée et le message nomme cette ligne : aucune ligne n'est supprimée en silence. Ce refus, comme une donnée protégée qui bloque, laisse tout inchangé.
7. Le consentement se trace par ajout : chaque accord ou retrait est une ligne (décision, source, auteur, date) ; le dernier fait foi.
8. Un compte du portail est créé par la Direction : espace, fiche existante (un compte par fiche), identifiant libre, mot de passe provisoire conforme aux règles du projet. La Direction ferme ou rouvre l'accès ; un compte fermé est refusé dès sa requête suivante.
9. Espaces (lecture seule, ses propres données) : membre (fiche, cotisation de l'année due, payée et reste, à jour ou non, paiements et reçus) ; bénévole (affectations, heures pointées) ; consultant (missions, livrables) ; bailleur ou partenaire (conventions hors brouillon, projets reliés par ces conventions ou par les financements de son bailleur, avec activités et avancement, financements) ; donateur (dons).
10. Paiement en ligne : ouvert aux espaces membre (cotisation de l'année) et donateur (don, éventuellement orienté vers un projet en démarrage ou en exécution) ; 100 FCFA au moins et 2 000 000 FCFA au plus par paiement ; une cotisation ne dépasse pas le reste dû de l'année (refusée si la cotisation est soldée) ; numéro Mobile Money de 8 chiffres au moins.
11. Retour de l'opérateur (simulé tant que `PAIEMENT_SIMULE` est vrai, refusé sinon), une seule fois par paiement : un échec clôt le paiement ; un succès crée le paiement de cotisation (mode Mobile Money, référence de l'opérateur, reçu numéroté) ou le don (mode Mobile Money, contrôle éthique de M13 : sous le seuil il est validé et devient une recette, au-dessus il attend la Direction), ajoute une ligne au relevé du premier portefeuille Mobile Money actif de la Trésorerie, notifie les Finances et émet « paiement en ligne confirmé ».
12. Export (Direction) : CSV séparé par des points-virgules avec la marque BOM pour Excel, ou JSON. Dans le CSV, une cellule texte qui commence par `=`, `+`, `-`, `@`, une tabulation ou un retour chariot est préfixée d'une apostrophe, pour qu'Excel ne l'exécute pas comme une formule (un téléphone « +225… » sort donc « '+225… »). Import (Direction) : CSV UTF-8 ou Excel (Windows-1252), séparateur point-virgule ou virgule, 5 Mo au plus ; colonnes obligatoires nom, prenom, genre, telephone ; facultatives email, localite, identifiant, consentement (oui/non). Une ligne invalide ou en doublon (au registre ou plus haut dans le fichier) n'est pas créée ; le rapport donne la ligne et le motif.

## Vers l'OIDC (M24-01)

Aucun fournisseur OpenID Connect n'est installé et l'ajout de paquets est exclu ici. Pour l'authentification unique : installer un fournisseur (django-oauth-toolkit avec son module OIDC, ou un Keycloak externe), déclarer chaque plateforme comme client OIDC (identifiant, secret, adresses de retour) à la place ou en plus des `Application` actuelles, publier `/.well-known/openid-configuration`, mettre le rôle et l'espace du portail dans les revendications du jeton d'identité, puis brancher le bouton « Se connecter avec Impact'Lab » sur chaque plateforme. Les comptes, rôles et comptes du portail d'IMPACT'LAB 360 restent la source.

## Vers l'agrégateur de paiement (M24-05)

Le paiement est simulé : `regles.payer` crée l'intention, `regles.simuler_retour` tient lieu de la réponse de l'opérateur. Le réglage `PAIEMENT_SIMULE` (variable d'environnement, faux par défaut ; vrai seulement en démonstration) ouvre ce retour simulé au titulaire : **le mettre à faux en production**, sinon un titulaire peut confirmer un paiement qu'il n'a pas fait (cotisation « à jour », don validé). Pour le vrai : appeler l'agrégateur (CinetPay, PayDunya, Hub2…) dans `payer` avec la référence PL et le montant, puis exposer une adresse publique de retour qui vérifie la signature de l'agrégateur et appelle `regles.confirmer(paiement, reussi, reference_operateur)`, déjà prête. Prévoir un portefeuille par opérateur si les relevés sont séparés (aujourd'hui, le premier portefeuille Mobile Money actif reçoit tout).

## API (`/api/portail/`)

- Direction : `choix/`, `applications/` (+ `<id>/revoquer/`), `abonnements/` (+ `<id>/`, `<id>/tester/`), `envois/`, `registre/` (+ `<id>/`, `<id>/consentement/`, `<id>/identifiants/`), `identifiants/<id>/`, `doublons/`, `fusions/`, `comptes/` (+ `<id>/`), `fiches/<espace>/`, `export/<objet>/<csv|json>/`, `import/beneficiaires/`.
- Direction et Finances (lecture) : `paiements/`, `choix/`.
- Plateformes (clé `X-Cle-Api`) : `donnees/<beneficiaires|membres|projets|dons>/` (paginé).
- Comptes du portail : `espace/`, `espace/paiements/` (+ `<id>/simuler/`).

## Écrans

- `/integrations` (menu Administration, « Intégrations et portail ») : onglets Applications clientes, Webhooks (abonnements et journal), Registre et doublons, Comptes du portail, Paiements en ligne (seul onglet des Finances), Import et export ; lien vers la documentation OpenAPI.
- `/portail` : espace du compte (fiche, données de l'espace, changement de mot de passe) ; `/portail/paiements` : paiement en ligne simulé et historique (membres et donateurs).

## Tests (`apps/portail/tests.py`, 17)

Clé hachée, portées, consentement et révocation ; webhook signé (HMAC vérifié ; DNS et réseau simulés : `socket.getaddrinfo` et les gestionnaires HTTP d'urllib) et journal ; essai en échec et adresse refusée ; journal en panne sans exception ni arrêt des abonnements suivants ; adresses internes refusées à la saisie et à l'envoi, redirection non suivie ; détection par téléphone, e-mail et identifiant ; fusion (rattachement, champs complétés, trace, droits, numéro ou corps mal formé) ; fusion refusée quand une inscription du doublon heurte celle de la fiche gardée ; consentement tracé ; cloisonnement d'un compte du portail par un vrai jeton JWT (ouverture ou fermeture mal formée refusée) ; espace bailleur limité à ses projets ; cotisation soldée par paiement simulé (reste dû, reçu, relevé, notification, double retour refusé) ; don en ligne, plafond, retour mal formé et contrôle éthique ; bénévole sans paiement ; import CSV avec doublons et rapport ; export CSV (cellules de formule neutralisées) et JSON ; clés de dédoublonnage.

## Questions ouvertes

- Qui gère les intégrations : la Direction seule aujourd'hui (pas de rôle « Responsable Digitalisation ») ; les agents de terrain doivent-ils pouvoir enregistrer le consentement ?
- Consentement : une seule finalité (partage dans l'écosystème Impact'Lab) ; faut-il distinguer d'autres finalités (communication, photos) ?
- Les bénéficiaires eux-mêmes ont-ils un espace du portail (non demandé par le CDC) ?
- Montants du paiement en ligne (100 FCFA au moins et 2 000 000 FCFA au plus retenus, à aligner sur les plafonds de l'agrégateur) et portefeuille Mobile Money qui reçoit les paiements.
- Exports internes : limités à la Direction ; faut-il les ouvrir au Suivi-évaluation ?
