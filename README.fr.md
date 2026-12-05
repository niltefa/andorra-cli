# Andorra CLI

🌐 [Català](README.md) · [Español](README.es.md) · [English](README.en.md) · **Français**

**Toute l'Andorre, d'une seule voix.**
Les données et services de l'Andorre sont éparpillés sur des dizaines de sites, de
PDF et de portails qui ne se parlent pas. Andorra CLI les unifie derrière une seule
interface claire pour que tu puisses **le demander avec des mots** —depuis ton agent
(Claude Desktop ou le tien, via MCP) ou depuis le terminal— et obtenir une réponse
**réelle, en direct et vérifiable**. Rien d'inventé.

> L'Andorre n'a presque aucune API ouverte officielle. C'est précisément la lacune
> que comble Andorra CLI : normaliser ce qui est dispersé (RSS, données ouvertes,
> SIG officiels, *scraping* poli) et le servir de façon cohérente et honnête.

---

## Ce que tu peux lui demander

Des exemples réels, tels que tu les dirais :

🚗 **Mobilité et circulation**
- « Combien de places libres y a-t-il **en ce moment** au Parc Central ? » →
  compteur officiel en temps réel, avec tendance (se remplit / se vide).
- « Montre-moi les caméras de la CG-2 » · « Y a-t-il des incidents sur les
  routes ? » · « Combien de temps d'Encamp à Andorra la Vella maintenant ? »
- « Où est mon bus le plus proche et quand passe-t-il ? » (temps réel) · « Bornes
  de recharge électrique à Escaldes ».

🏔️ **Météo, neige et montagne**
- « Quelle est la limite pluie-neige demain à Ordino ? » · « Épaisseur et chutes de
  neige prévues sur 5 jours. »
- « Qualité de l'air et UV aujourd'hui » · « Niveau de pollen cette semaine. »
- « Refuges et chemins GR » · « Itinéraires de randonnée à proximité. »

📋 **Démarches et administration**
- « Quels documents me faut-il pour **renouveler ma résidence** ? » (qui, exigences,
  étapes, prix, délai) · « Y a-t-il un **rendez-vous** libre au Govern cette
  semaine ? »
- « Que dit le **BOPA** (journal officiel) d'aujourd'hui sur… ? » (recherche +
  **texte intégral**) · « Calendrier fiscal : quand l'IGI est-il dû ? »
- « Contact et démarches de mon comú » · « Nouveautés de la **CASS** (sécurité
  sociale) » · « Médecins conventionnés à proximité. »

🏠 **Au quotidien**
- « Appartements en **location** à Encamp sous 1 200 € » → annonces **en direct** de
  plusieurs portails immobiliers andorrans.
- « **Pharmacie de garde** ce soir » · « Essence la moins chère maintenant » · « Y
  a-t-il une **coupure de courant** dans mon secteur ? »
- « Restaurant italien à Escaldes » · « Salles de sport ouvertes à proximité » ·
  « Points de recyclage ».

🎭 **Loisirs et culture**
- « Qu'y a-t-il à faire ce week-end ? » (agenda culturel) · « Les titres de la
  presse du jour » · « Webcams des stations de ski ».
- « Où passe le match ce soir et sur quelle chaîne ? » (programme sportif TV).

Tout provient de **sources officielles ou vérifiables**, récupérées **sur le
moment**. Si une donnée n'existe pas ou ne peut être confirmée, le système te le dit
—il ne l'invente jamais.

---

## Comment l'utiliser

**Depuis le terminal**, sans rien installer d'autre :

```bash
python -m andorra_cli news --limit 5
python -m andorra_cli places --kind restaurant --query pizza
python -m andorra_cli bopa "llei del joc"
python -m andorra_cli doctor            # ce qu'il faut configurer pour chaque outil
```

**Depuis ton agent (MCP)** — Claude Desktop ou tout client MCP :

```bash
pip install -e ".[mcp]"
python -m andorra_cli.server            # stdio
```

```json
{
  "mcpServers": {
    "andorra": { "command": "python", "args": ["-m", "andorra_cli.server"] }
  }
}
```

Tu peux alors lui demander des choses comme *« trouve-moi un appartement en location
à Encamp sous 1 100 € »* ou *« quelles démarches fiscales existe-t-il ? »*. La
configuration pas à pas est dans **[`SETUP.md`](SETUP.md)**.

---

## Pourquoi tu peux lui faire confiance

- **Rien d'inventé.** Chaque réponse vient d'une source réelle et citée ; ce qui ne
  peut être vérifié est clairement signalé.
- **En direct.** Prix, places libres, rendez-vous ou le BOPA sont récupérés à chaque
  requête, pas depuis une liste figée.
- **Légal et bon citoyen.** Il ne contacte que des domaines d'une liste blanche,
  avec un User-Agent honnête, *rate-limit* et cache ; et chaque portail n'est lu
  **que si son `robots.txt` l'autorise**.
- **Sûr.** Lire est automatique ; **effectuer** une démarche (payer, réserver,
  signer) passe par une couche à confirmation humaine et ne stocke jamais tes
  identifiants.
- **Ouvert et auditable.** Sous licence MIT, un cœur uniquement en bibliothèque
  standard Python et **100 % de couverture de tests**.

---

## Tout ce qu'il couvre

Chaque outil déclare sa **source réelle** et son **état**.

| Domaine | Ce qu'il fait | Source réelle | État |
|------|--------|-----------|-------|
| **Actualités** | Titres de la presse andorrane | bondia, diari, altaveu, el poble, El Periòdic, La Veu Lliure (RSS) | ✅ en direct |
| **RTVA** | Titres + **grille TV/radio** (quoi et à quelle heure) | `rtva.ad` | ✅ en direct |
| **Agenda** | Agenda culturel **multi-sources** | agenda.ad + agrégateur | ✅ en direct |
| **Lieux (OSM)** | Restaurants, POI, parkings, aires de pique-nique | OpenStreetMap / Overpass | ✅ en direct |
| **Bus (horaires)** | Arrêts, départs et tracé de ligne | GTFS (flux communautaire) | ✅ en direct |
| **Bus (temps réel)** | Positions, départs et itinéraires en direct | FEDA/Mou-te (HAFAS) | ✅ en direct |
| **Routes** | Caméras, chasse-neige, incidents, temps de trajet | `app.mobilitat.ad` | ✅ en direct |
| **Parkings** | Emplacement et capacité + **places libres EN TEMPS RÉEL** (A. la Vella, avec tendance) | OSM + Comú A. la Vella (SIT) | ✅ en direct |
| **Recharge VE / vélo** | Bornes de recharge et stationnement vélo sécurisé | Govern · mobilité | ✅ en direct |
| **Météo** | Prévisions météorologiques | Open-Meteo (sans inscription) | ✅ en direct |
| **Neige / montagne** | Limite pluie-neige, épaisseur et chutes sur 5 jours | Open-Meteo | ✅ en direct |
| **Air** | Qualité de l'air (AQI) + UV + pollen | Open-Meteo / CAMS | ✅ en direct |
| **Avalanches** | Bulletin de danger (échelle 1-5) + source officielle | meteo.ad/estatneu | 🔗 lien officiel |
| **Carburants** | **Prix officiels** par station, en direct (volatils) | Govern · Office de l'Énergie | ✅ en direct |
| **Électricité** | **Alertes de coupure** FEDA (y a-t-il une coupure ?) | FEDA · bureau virtuel | ✅ en direct |
| **Statistiques** | Données ouvertes du Govern (SIG) | ArcGIS `sig.govern.ad` | ✅ en direct |
| **Population / macro** | Population 2003–2025 · PIB (World Bank) | SIG Govern · World Bank | ✅ en direct |
| **Tourisme / patrimoine** | ~395 POI · ~126 biens culturels · ~269 arbres · ~182 lacs | SIG du Govern | ✅ en direct |
| **Adresses / terrain** | Géocodeur direct et inverse · constructibilité · risque géologique · espaces protégés | Registre INSPIRE · IDE Andorra | ✅ en direct |
| **Pharmacies** | **De garde** (jour/nuit + Pas de la Casa) | PDF mensuel officiel → JSON | ✅ en direct |
| **Pages jaunes** | Entreprises (OSM) + consultation officielle | OSM + paginesgrogues.ad | ✅ en direct |
| **Achats** | Salles de sport, commerces et supermarchés | OpenStreetMap | ✅ en direct |
| **Santé** | Urgences 116/112 + centres de santé en direct | Govern/SAAS + OSM | ✅ en direct |
| **CASS** | Nouveautés + médecins conventionnés + hub de démarches | `cass.ad` | ✅ en direct |
| **Démarches** | Catalogue + **fiche de démarche** (exigences, prix, délai) en direct | Seu Electrònica `e-tramits.ad` | ✅ en direct |
| **Comuns** | Contact des 7 comuns + catalogue de démarches en direct | sites officiels + ecityclic | ✅ en direct |
| **Rendez-vous** | Disponibilité du Govern en direct (lecture seule) | `cita.govern.ad` (Qmatic) | ✅ en direct |
| **Fiscal** | Calendrier (IRPF, IGI, sociétés) + échéances à venir | calendrier légal + impostos.ad | 🔗 calculé + lien officiel |
| **Déchets** | Points de recyclage + ressources officielles | OSM + services officiels | ✅ en direct |
| **Éducation / entreprise** | Systèmes scolaires + créer une SL/SA étape par étape, en direct | liens officiels + e-tramits.ad | entreprise ✅ en direct · éducation 🔗 liens |
| **Télécom / TV** | Andorra Telecom + radios FM + **programme sportif** | API publique `dxp-bff` + OSM | ✅ en direct |
| **Voyage / douane** | Sortir d'Andorre (bus/aéroports) + exigences + franchises | opérateurs + Affaires étrangères + Douane | ✅ en direct / 📘 guide |
| **BOPA** | Recherche + **TEXTE INTÉGRAL** + alertes | openbopa.org + PDF officiel | ✅ en direct |
| **Enchères** | Enchères du **Saig** + appels d'offres, texte intégral | BOPA (Saig) | ✅ en direct |
| **Logement** | Locations/ventes **en direct** de **plusieurs portails** + filtres | BuscoCasa, Nou Aire, … | ✅ en direct |
| **Emploi** | Offres d'emploi **en direct** + hub officiel du Servei d'Ocupació + postes publics (BOPA) | Servei d'Ocupació (officiel) + BuscoFeina.ad | ✅ en direct |
| **Occasion** | Petites annonces d'occasion **en direct** + filtres (prix, paroisse) | Busco.ad (portail privé) | ✅ en direct |
| **Météo officielle** | Stations en direct + prévision officielle | `meteo.ad` | 🟡 inscription IP requise |
| **Actions** | Réserver, payer, signer une démarche | prestataires + certificat | 🔒 couche sûre |

---

## Premiers pas

Quelques fonctions nécessitent une étape de configuration de ta part :

1. **Météo officielle** → l'API `meteo.ad` accorde l'accès **par IP fixe** après un
   formulaire (Open Data). D'ici là le pack l'indique clairement, et la météo
   fonctionne déjà via Open-Meteo sans inscription.
2. **Payer ou signer une démarche** → requiert ton **certificat numérique** et ta
   signature. Tu agis **sur tes propres affaires**, avec confirmation explicite et
   zéro identifiant stocké.

`python -m andorra_cli doctor` te dit exactement ce qu'il reste à configurer.

---

## Comment ça marche

Chaque requête suit le même chemin : une **source officielle** est lue, un **pack**
(parseur pur) la normalise, et `tools.py` la sert à la fois à la **CLI** et à tout
**agent via MCP**. Tout le trafic sortant passe par un gardien commun (allowlist,
*rate-limit*, cache et `robots.txt`).

```mermaid
flowchart LR
    SRC["Sources officielles / vérifiables<br/>RSS · SIG · données ouvertes · portails"]
    GUARD{{"Gardien réseau<br/>allowlist · rate-limit · cache · robots.txt"}}
    PACK["Pack de domaine<br/>(parseur pur)"]
    MODEL["Modèle normalisé"]
    TOOLS["tools.py<br/>(source de vérité)"]
    CLI["CLI · terminal"]
    MCP["Serveur MCP · agent"]

    SRC --> GUARD --> PACK --> MODEL --> TOOLS
    TOOLS --> CLI
    TOOLS --> MCP
```

**Lire** est automatique. **Agir** (payer, réserver, signer) passe par une couche
séparée avec quatre garanties :

```mermaid
flowchart LR
    U["Agent / personne"] --> Q{"Lire ou agir ?"}
    Q -->|Lire| T["tools.py → source en direct"]
    Q -->|"Agir (payer/réserver/signer)"| A["Couche d'actions<br/>scope · dry-run · confirmation humaine · audit"]
    A --> P["Prestataire + ton certificat"]
```

---

## Pour les développeurs

Le flux est toujours le même : **source → pack (parseur pur) → modèle normalisé →
`tools.py` → CLI ou MCP**. Ajouter un domaine = ajouter un `pack`, son test avec un
*fixture*, et l'enregistrer.

- **Cœur en bibliothèque standard uniquement** → portable, auditable, surface
  d'attaque minimale. Les dépendances lourdes sont optionnelles.
- **Atomique et modulaire** : un *pack* par domaine, fonctions pures, injection de
  dépendances (rien n'accède au réseau sans un `client` injectable).
- **100 % de couverture** (`--cov-fail-under=100`, branch) · **allowlist** sortante
  · *rate-limit* · cache · une **barrière `robots.txt`** par portail.

```bash
pip install -e ".[dev]"
pytest                   # 560 tests, 100 % de couverture (branch)
python health_check.py   # banc de santé en direct des sources externes
```

> Ce dépôt contient **uniquement les outils** (le paquet `andorra_cli`). Les
> composants de déploiement (serveur de documents/carte, *pollers* d'alertes via
> cron, ponts de chatbot, l'[Overpass dédié](deploy/overpass/README.md)) sont
> propres à chaque installation et se configurent par variables d'environnement.

Détail complet de l'architecture et de la configuration : **[`SETUP.md`](SETUP.md)**.

---

## Licence

MIT — voir [`LICENSE`](LICENSE). Projet ouvert ; les données appartiennent à leurs
sources respectives et leur citation est demandée (p. ex. busos.ad, agenda.ad, OSM).
