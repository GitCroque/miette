<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/images/banniere-sombre.png">
    <img src="docs/images/banniere-clair.png" alt="Miette : des histoires, des coloriages et des jeux pour les tout-petits, sur une imprimante de caisse. Quatre tickets sortent de l'imprimante." width="100%">
  </picture>
</p>

<p align="center">
  <a href="https://github.com/GitCroque/miette/actions/workflows/image.yml"><img src="https://github.com/GitCroque/miette/actions/workflows/image.yml/badge.svg?branch=main" alt="Tests et image"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/licence-MIT-C2532F" alt="Licence MIT"></a>
  <img src="https://img.shields.io/badge/python-3.12%2B-2F6B70" alt="Python 3.12 ou plus">
</p>

<p align="center">
  <a href="#ce-qui-sort-du-rouleau">Tickets</a> ·
  <a href="#lapplication">Application</a> ·
  <a href="#comment-ça-marche">Fonctionnement</a> ·
  <a href="#installer">Installer</a> ·
  <a href="#configuration">Configuration</a> ·
  <a href="#vie-privée">Vie privée</a> ·
  <a href="#matériel">Matériel</a> ·
  <a href="#développer">Développer</a>
</p>

Miette est une application web auto-hébergée qui pilote une imprimante thermique
de caisse. Depuis son téléphone, un parent demande une histoire pour son enfant,
la lit à l'écran, puis l'imprime avec son illustration. L'enfant garde le ticket.

Les histoires sont écrites par Claude pour des enfants à partir de 2 ans. Miette
imprime aussi des coloriages, des labyrinthes, des points à relier et des
cherche et trouve.

## Ce qui sort du rouleau

<table>
  <tr>
    <td rowspan="2" align="center" valign="top">
      <img src="docs/images/ticket-histoire.png" width="330" alt="Ticket d'une histoire : « La pomme du hérisson », pour Lou, avec un hérisson dessiné au-dessus du titre"><br>
      <b>Histoire illustrée</b><br>
      <sub>100 à 200 mots selon l'âge</sub>
    </td>
    <td align="center" valign="top">
      <img src="docs/images/ticket-coloriage.png" width="205" alt="Ticket de coloriage : un chat, avec « le chat » écrit en grand dessous"><br>
      <b>Coloriage</b><br>
      <sub>avec le nom du sujet en grand</sub>
    </td>
    <td align="center" valign="top">
      <img src="docs/images/ticket-labyrinthe.png" width="205" alt="Ticket de labyrinthe : aide l'écureuil à retrouver sa pomme de pin"><br>
      <b>Labyrinthe</b><br>
      <sub>quatre niveaux</sub>
    </td>
  </tr>
  <tr>
    <td align="center" valign="top">
      <img src="docs/images/ticket-points.png" width="205" alt="Ticket de points à relier, numérotés de 1 à 10"><br>
      <b>Points à relier</b><br>
      <sub>six formes</sub>
    </td>
    <td align="center" valign="top">
      <img src="docs/images/ticket-cherche.png" width="205" alt="Ticket de cherche et trouve : entoure les 3 poissons"><br>
      <b>Cherche et trouve</b><br>
      <sub>des petits dessins à repérer</sub>
    </td>
  </tr>
</table>

<sub>Tickets composés par le code de Miette. Les enfants sont fictifs, le texte est
un exemple et les dessins viennent du dépôt.</sub>

## L'application

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/images/ecrans-sombre.png">
    <img src="docs/images/ecrans-clair.png" alt="Trois écrans de Miette sur téléphone : l'accueil avec une carte par enfant, l'aperçu d'une histoire avant impression, l'historique des tickets" width="100%">
  </picture>
</p>

- **Une histoire surprise**, pour un enfant ou pour tous ensemble, ou une
  histoire d'occasion : anniversaire, fêtes, voyage, premières fois.
- **Une demande en clair** : « un coloriage de poule », « une histoire sur la
  tétine pour Lou ».
- **Un aperçu avant d'imprimer.** Rien ne sort sans un appui sur Imprimer. Un
  aperçu perdu en route (téléphone verrouillé, réseau coupé) se reprend depuis
  l'accueil pendant 24 heures.
- **Une fiche par enfant** : prénom, mois de naissance, doudou, animaux, crèche,
  nounou, copains. L'âge règle la longueur et le vocabulaire, les détails se
  glissent dans les histoires.
- **Un historique** pour relire, réimprimer sans nouvel appel au modèle, mettre
  en favori ou supprimer.
- **L'état de l'imprimante** (papier, capot, massicot), lu avant chaque ticket.

La page s'adapte au téléphone, à la tablette et à l'ordinateur, en clair et en
sombre. Elle s'ajoute à l'écran d'accueil.

## Comment ça marche

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/images/schema-sombre.png">
    <img src="docs/images/schema-clair.png" alt="Schéma. À la maison : le téléphone envoie une demande à Miette, qui rend un aperçu, puis envoie le ticket à l'imprimante. En ligne : Claude reçoit la consigne et la fiche et rend l'histoire, le modèle d'image reçoit un sujet et rend un dessin." width="100%">
  </picture>
</p>

1. **Le texte.** Claude reçoit une situation du quotidien, au plus une petite
   émotion et quelques détails de la fiche. Les titres récents sont écartés pour
   éviter les redites.
2. **L'illustration.** Claude décrit le dessin en quelques mots d'anglais, sans
   aucun nom, et un modèle d'image le dessine pendant qu'on lit l'aperçu. Sans
   clé OpenRouter, ou si le modèle échoue, Claude dessine lui-même en SVG.
3. **Le ticket.** Pillow compose la page entière en image noir et blanc, à la
   largeur exacte de l'imprimante.
4. **Les jeux** sont calculés sur place, sans appel à un modèle : ils sont
   instantanés et gratuits, et chaque labyrinthe a une sortie.

Coût mesuré à l'automne 2026 avec les modèles par défaut : environ 2,5 centimes
par histoire et 4 centimes par dessin.

<details>
<summary><b>Pourquoi ces modèles</b></summary>
<br>

- **Claude Opus 5.5 pour le texte**, en effort bas : une histoire de 150 mots
  n'en demande pas davantage. Haiku 4.5 a été écarté au premier essai, il
  laissait environ une faute de français par histoire.
- **Un refus des filtres de sécurité** est rejoué côté Anthropic sur le modèle de
  repli recommandé (`fallbacks: "default"`).
- **MAI Image 2.6 pour les dessins**, mis au trait en 1 bit et gardés tels quels
  dans la base.
- **Le repli en SVG** est nettoyé (seules les formes passent), puis rendu avec
  resvg. Un sujet seul sort net, une scène à plusieurs personnages se brouille :
  l'illustration se limite à un élément de l'histoire.
- **Les personnages des jeux** ont été tirés une fois de MAI Image 2.6 et sont
  rangés dans `miette/dessins/`.

</details>

## Installer

Il faut une imprimante ESC/POS sur le réseau local, une
[clé de l'API Anthropic](https://platform.claude.com) et Docker. Une
[clé OpenRouter](https://openrouter.ai) est conseillée pour les dessins. L'image
publiée est construite pour `linux/amd64`.

```bash
docker run -d --name miette -p 8090:8090 -v miette-data:/data \
  -e MIETTE_IMPRIMANTE=192.168.1.50 \
  -e ANTHROPIC_API_KEY=... \
  -e OPENROUTER_API_KEY=... \
  ghcr.io/gitcroque/miette:latest
```

Ouvrir ensuite `http://<hôte>:8090` sur le téléphone, créer les fiches dans les
réglages et ajouter la page à l'écran d'accueil.

> [!WARNING]
> Miette n'a pas d'authentification. Pour l'ouvrir hors de la maison, la placer
> derrière un proxy qui en fournit une (Cloudflare Access, par exemple).

## Configuration

| Variable | Rôle | Défaut |
|---|---|---|
| `MIETTE_IMPRIMANTE` | Adresse de l'imprimante sur le réseau local | **obligatoire** |
| `ANTHROPIC_API_KEY` | Clé de l'API Anthropic | **obligatoire** |
| `OPENROUTER_API_KEY` | Clé OpenRouter, pour les coloriages et les illustrations | aucun : dessins par Claude |
| `MIETTE_IMPRIMANTE_PORT` | Port ESC/POS brut | `9100` |
| `MIETTE_MODELE` | Modèle Claude | `claude-opus-5-5` |
| `MIETTE_MODELE_COLORIAGE` | Modèle d'image, identifiant OpenRouter | `microsoft/mai-image-2.6` |
| `MIETTE_LIMITE_JOUR` | Plafond quotidien d'histoires et de coloriages (les jeux n'y comptent pas) | aucun plafond |
| `MIETTE_DONNEES` | Dossier de la base SQLite | `/data` dans l'image |
| `SENTRY_DSN` | DSN d'un projet [Sentry](https://sentry.io), pour suivre les pannes | aucun : rien ne part |
| `SENTRY_ENVIRONMENT` | Environnement affiché dans Sentry | `production` |

## Vie privée

Les fiches et les histoires sont enregistrées dans une base SQLite, sur le volume
du conteneur. Voici ce qui en sort :

| Destinataire | Ce qu'il reçoit |
|---|---|
| **Anthropic** | Pour écrire l'histoire : prénom, âge et détails des fiches choisies, derniers titres. Pour une demande en clair : la demande et les prénoms des fiches. |
| **OpenRouter** | Pour une illustration : une description en anglais, jamais l'histoire. Pour un coloriage : son sujet, tel qu'il a été demandé. |
| **Sentry** | Rien par défaut. Avec un DSN : de quoi comprendre une panne, sans contenu. |

Si un prénom ou un mot à majuscule des fiches se glisse dans la description d'une
illustration, rien ne part chez OpenRouter et Claude dessine l'illustration
lui-même.

<details>
<summary><b>Le détail de ce qui part chez Sentry</b></summary>
<br>

**Envoyé** : le type d'une erreur et sa pile (fichier, fonction, ligne), les
messages écrits dans ce dépôt, la durée de chaque étape, le modèle appelé avec
ses jetons et son code d'échec, les logs de l'app, la version de l'image.

**Jamais envoyé** : le titre ou le texte d'une histoire, une consigne envoyée à un
modèle, la description d'une illustration, le sujet d'un coloriage, une demande
en clair, les fiches des enfants ni l'âge qui en est tiré, les corps de requête,
les en-têtes, les cookies, l'adresse de qui ouvre la page.

Le message d'une erreur venue d'une bibliothèque est retiré lui aussi, car il
peut citer la valeur qui l'a fait échouer : il reste dans les logs du conteneur.
En dernier filet, les mots propres des fiches sont masqués dans tout ce qui part.
Les filtres sont dans `miette/telemetry.py`, leurs tests dans
`tests/test_telemetry.py`.

Une chose échappe à l'app : Sentry déduit une ville de l'adresse d'où le serveur
lui écrit, et la joint à chaque événement. L'adresse elle-même n'est pas gardée si
le projet Sentry est réglé pour ne pas stocker les adresses IP.

</details>

## Matériel

Miette est développée et mesurée sur une **Epson TM-T88VI** Ethernet, avec un
rouleau de 80 mm.

| Caractéristique | Valeur |
|---|---|
| Largeur utile | 512 points, 42 colonnes en Font A |
| Résolution | 180 dpi dans les deux sens |
| Connexion | ESC/POS brut sur TCP 9100, une seule à la fois |
| Profil `python-escpos` | `TM-T88V`, aux mêmes caractéristiques |

Pour une autre machine, adapter les valeurs de `miette/ticket.py` : une image plus
large que la zone utile est tronquée sans avertissement. L'app sérialise ses accès
à l'imprimante et garde l'état affiché quelques secondes en cache.

## Développer

```bash
python3 -m venv .venv && .venv/bin/pip install -e ".[dev]"
.venv/bin/pytest
MIETTE_IMPRIMANTE=... ANTHROPIC_API_KEY=... .venv/bin/uvicorn miette.app:app --reload --port 8090
```

| Script de `outils/` | Usage |
|---|---|
| `preview.py` | Tous les jeux en PNG avec leurs contrôles, pour les juger sans papier |
| `mire.py`, `premier_ticket.py` | Mire de référence, pour mesurer une imprimante |
| `dessins_fixes.py` | Dessins des jeux, à tirer de nouveau après l'ajout d'un personnage |
| `icones.py` | Icônes de l'app web |

## Licence

Code sous [licence MIT](LICENSE). Polices Fredoka, Gelasio et Nunito sous SIL Open
Font License, voir `miette/fonts/`. Les dessins de `miette/dessins/` ont été
générés par MAI Image 2.6.
