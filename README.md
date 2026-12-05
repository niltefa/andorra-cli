# Andorra CLI

🌐 **Català** · [Español](README.es.md) · [English](README.en.md) · [Français](README.fr.md)

**Tot Andorra, en una sola veu.**
Les dades i els serveis d'Andorra viuen escampats en desenes de webs, PDFs i
portals que no parlen entre ells. Andorra CLI els unifica darrere d'una sola
interfície neta perquè **ho puguis preguntar amb paraules** —des del teu agent
(Claude Desktop o el teu propi, per MCP) o des del terminal— i rebre una resposta
**real, en viu i verificable**. Sense invents.

> Andorra gairebé no té APIs obertes oficials. Aquest és exactament el buit que
> omple Andorra CLI: normalitzar el que està dispers (RSS, dades obertes, GIS
> oficials, *scraping* educat) i servir-ho de manera coherent i honesta.

---

## Què li pots demanar

Exemples reals, tal com els diries:

🚗 **Mobilitat i trànsit**
- «Quantes places lliures hi ha **ara mateix** al Parc Central?» → comptador
  oficial en temps real, amb tendència (s'omple / es buida).
- «Ensenya'm les càmeres de trànsit de la CG-2» · «Hi ha cap incidència a les
  carreteres?» · «Quant es triga d'Encamp a Andorra la Vella ara?»
- «On tinc el bus més proper i quan passa?» (temps real) · «Punts de càrrega
  elèctrica a Escaldes».

🏔️ **Temps, neu i muntanya**
- «Quina és la cota de neu demà a Ordino?» · «Gruix i nevades previstes a 5 dies.»
- «Qualitat de l'aire i UV avui» · «Nivell de pol·len aquesta setmana.»
- «Refugis i camins GR» · «Rutes de senderisme per la zona.»

📋 **Gestions i administració**
- «Quins documents necessito per **renovar la residència**?» (qui, requisits,
  passos, preu, termini) · «Hi ha **cita prèvia** lliure al Govern aquesta setmana?»
- «Què diu el **BOPA** d'avui sobre…?» (cerca + **text complet**) · «Calendari
  fiscal: quan vence l'IGI?»
- «Contacte i tràmits del meu comú» · «Novetats de la **CASS**» · «Metges
  convencionats a prop.»

🏠 **Dia a dia**
- «Pisos de **lloguer** a Encamp per sota de 1.200 €» → anuncis **en viu** de
  diversos portals immobiliaris andorrans.
- «**Farmàcia de guàrdia** aquesta nit» · «Preu més barat de **gasolina** ara» ·
  «Hi ha cap **tall de llum** a la meva zona?»
- «Restaurant italià a Escaldes» · «Gimnasos oberts a prop» · «Punts de
  reciclatge».

🎭 **Oci i cultura**
- «Què es pot fer aquest cap de setmana?» (agenda cultural) · «Titulars de la
  premsa d'avui» · «Webcams de les estacions d'esquí».
- «On fan el partit aquesta nit i a quin canal?» (programació esportiva de TV).

Tot surt de **fonts oficials o verificables**, recuperades **en el moment**. Si
una dada no existeix o no es pot confirmar, el sistema t'ho diu —mai se la inventa.

---

## Com s'hi accedeix

**Des del terminal**, sense instal·lar res més:

```bash
python -m andorra_cli news --limit 5
python -m andorra_cli places --kind restaurant --query pizza
python -m andorra_cli bopa "llei del joc"
python -m andorra_cli doctor            # què cal configurar per a cada eina
```

**Des del teu agent (MCP)** — Claude Desktop o qualsevol client MCP:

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

I ja pots demanar-li coses com *«busca'm un pis de lloguer a Encamp per sota de
1.100 €»* o *«quins tràmits d'impostos hi ha?»*. El pas a pas de configuració és a
**[`SETUP.md`](SETUP.md)**.

---

## Per què t'hi pots refiar

- **No invento res.** Cada resposta ve d'una font real i citada; el que no es pot
  verificar, es diu clarament.
- **En viu.** Preus, places lliures, cita prèvia o el BOPA es recuperen a cada
  consulta, no d'una llista congelada.
- **Legal i bon ciutadà.** Només contacta amb dominis d'una llista blanca, amb un
  User-Agent honest, *rate-limit* i cache; i cada lectura d'un portal es fa
  **només si el seu `robots.txt` ho permet**.
- **Segur.** Llegir és automàtic; **fer** una gestió (pagar, reservar, signar)
  passa per una capa amb confirmació humana i mai desa les teves credencials.
- **Obert i auditable.** Codi MIT, nucli només amb la llibreria estàndard de
  Python i **100% de cobertura de tests**.

---

## Tot el que cobreix

Cada eina declara la seva **font real** i el seu **estat**.

| Àmbit | Què fa | Font real | Estat |
|------|--------|-----------|-------|
| **Notícies** | Titulars de la premsa andorrana | bondia, diari, altaveu, el poble, El Periòdic, La Veu Lliure (RSS) | ✅ en viu |
| **RTVA** | Titulars + **graella TV/ràdio** (què fan i a quina hora) | `rtva.ad` | ✅ en viu |
| **Agenda** | Agenda cultural **multi-font** | agenda.ad + agregador | ✅ en viu |
| **Llocs (OSM)** | Restaurants, POI, aparcaments, berenadors | OpenStreetMap / Overpass | ✅ en viu |
| **Bus (horaris)** | Parades, sortides i traçat de línia | GTFS (feed comunitari) | ✅ en viu |
| **Bus (temps real)** | Posicions, sortides i rutes en directe | FEDA/Mou-te (HAFAS) | ✅ en viu |
| **Carreteres** | Càmeres, llevaneu, incidències, temps de trajecte | `app.mobilitat.ad` | ✅ en viu |
| **Aparcaments** | Ubicació i capacitat + **places lliures EN TEMPS REAL** (A. la Vella, amb tendència) | OSM + Comú A. la Vella (SIT) | ✅ en viu |
| **Càrrega EV / bici** | Punts de càrrega elèctrica i aparcament segur de bici | Govern · mobilitat | ✅ en viu |
| **Temps** | Previsió meteorològica | Open-Meteo (sense registre) | ✅ en viu |
| **Neu / muntanya** | Cota de neu, gruix i nevades a 5 dies | Open-Meteo | ✅ en viu |
| **Aire** | Qualitat de l'aire (AQI) + UV + pol·len | Open-Meteo / CAMS | ✅ en viu |
| **Allaus** | Butlletí de perill (escala 1-5) + font oficial | meteo.ad/estatneu | 🔗 enllaç oficial |
| **Carburants** | **Preus oficials** per estació, en viu (volàtils) | Govern · Oficina de l'Energia | ✅ en viu |
| **Electricitat** | **Avisos de tall** de FEDA (hi ha un tall ara?) | FEDA · oficina virtual | ✅ en viu |
| **Estadística** | Dades obertes del Govern (GIS) | ArcGIS `sig.govern.ad` | ✅ en viu |
| **Població / macro** | Població 2003–2025 · PIB (World Bank) | GIS Govern · World Bank | ✅ en viu |
| **Turisme / patrimoni** | ~395 POIs · ~126 béns culturals · ~269 arbres · ~182 estanys | GIS del Govern | ✅ en viu |
| **Adreces / terreny** | Geocoder d'adreces i invers · edificabilitat · risc geològic · espais protegits | Registre INSPIRE · IDE Andorra | ✅ en viu |
| **Farmàcies** | **De guàrdia** (dia/nit + Pas de la Casa) | PDF mensual oficial → JSON | ✅ en viu |
| **Pàgines grogues** | Empreses (OSM) + consulta oficial | OSM + paginesgrogues.ad | ✅ en viu |
| **Compra** | Gimnasos, botigues i supermercats | OpenStreetMap | ✅ en viu |
| **Salut** | Urgències 116/112 + centres sanitaris en viu | Govern/SAAS + OSM | ✅ en viu |
| **CASS** | Novetats + metges convencionats + hub de gestions | `cass.ad` | ✅ en viu |
| **Tràmits / gestions** | Catàleg + **fitxa del tràmit** (requisits, preu, termini) en viu | Seu Electrònica `e-tramits.ad` | ✅ en viu |
| **Comuns** | Contacte dels 7 comuns + catàleg de tràmits en viu | webs oficials + ecityclic | ✅ en viu |
| **Cita prèvia** | Disponibilitat del Govern en viu (només lectura) | `cita.govern.ad` (Qmatic) | ✅ en viu |
| **Fiscal** | Calendari (IRPF, IGI, societats) + propers terminis | calendari legal + impostos.ad | 🔗 calculat + enllaç oficial |
| **Residus** | Punts de reciclatge + recursos oficials | OSM + serveis oficials | ✅ en viu |
| **Educació / empresa** | Sistemes escolars + crear SL/SA pas a pas en viu | enllaços oficials + e-tramits.ad | empresa ✅ en viu · educació 🔗 enllaços |
| **Telecom / TV** | Andorra Telecom + ràdios FM + **programació esportiva** | API pública `dxp-bff` + OSM | ✅ en viu |
| **Viatjar / duana** | Sortir d'Andorra (busos/aeroports) + requisits + franquícies | operadors + Afers Exteriors + Duana | ✅ en viu / 📘 guia |
| **BOPA** | Cerca + **TEXT COMPLET** + alertes | openbopa.org + PDF oficial | ✅ en viu |
| **Subhastes** | Subhastes del **Saig** + concursos, amb text complet | BOPA (Saig) | ✅ en viu |
| **Habitatge** | Lloguers/vendes **en viu** de **diversos portals** + filtres | BuscoCasa, Nou Aire, … | ✅ en viu |
| **Feina** | Ofertes de feina **en viu** + hub oficial del Servei d'Ocupació + places públiques (BOPA) | Servei d'Ocupació (oficial) + BuscoFeina.ad | ✅ en viu |
| **Segona mà** | Anuncis de segona mà **en viu** + filtres (preu, parròquia) | Busco.ad (portal privat) | ✅ en viu |
| **Meteo oficial** | Estacions en viu + previsió oficial | `meteo.ad` | 🟡 cal registrar la IP |
| **Accions** | Reservar, pagar, signar un tràmit | proveïdors + certificat | 🔒 capa segura |

---

## Primers passos

Algunes funcions requereixen un pas de configuració teu:

1. **Meteo oficial** → l'API de `meteo.ad` concedeix accés **per IP fixa** després
   d'un formulari (Open Data). Fins llavors, el pack ho indica clarament i el temps
   ja funciona via Open-Meteo sense registre.
2. **Pagar o signar un tràmit** → requereix el teu **certificat digital** i la teva
   signatura. Actues **sobre els teus propis assumptes**, amb confirmació explícita
   i zero credencials desades.

`python -m andorra_cli doctor` et diu exactament què queda per configurar.

---

## Com funciona

Cada consulta segueix el mateix camí: una **font oficial** es llegeix, un **pack**
(parser pur) la normalitza, i `tools.py` la serveix tant a la **CLI** com a
qualsevol **agent per MCP**. Tota sortida de xarxa passa per un guardià comú
(allowlist, *rate-limit*, cache i `robots.txt`).

```mermaid
flowchart LR
    SRC["Fonts oficials / verificables<br/>RSS · GIS · dades obertes · portals"]
    GUARD{{"Guardià de xarxa<br/>allowlist · rate-limit · cache · robots.txt"}}
    PACK["Pack de domini<br/>(parser pur)"]
    MODEL["Model normalitzat"]
    TOOLS["tools.py<br/>(font de veritat)"]
    CLI["CLI · terminal"]
    MCP["Servidor MCP · agent"]

    SRC --> GUARD --> PACK --> MODEL --> TOOLS
    TOOLS --> CLI
    TOOLS --> MCP
```

**Llegir** és automàtic. **Actuar** (pagar, reservar, signar) passa per una capa
separada amb quatre garanties:

```mermaid
flowchart LR
    U["Agent / persona"] --> Q{"Llegir o actuar?"}
    Q -->|Llegir| T["tools.py → font en viu"]
    Q -->|"Actuar (pagar/reservar/signar)"| A["Capa d'accions<br/>scope · dry-run · confirmació humana · auditoria"]
    A --> P["Proveïdor + el teu certificat"]
```

---

## Per a desenvolupadors

El flux és sempre el mateix: **font → pack (parser pur) → model normalitzat →
`tools.py` → CLI o MCP**. Afegir un domini nou = afegir un `pack`, el seu test amb
un *fixture* i registrar-lo.

- **Nucli només amb la llibreria estàndard** → portàtil, auditable, mínima
  superfície d'atac. Les dependències pesades són opcionals.
- **Atòmic i modular**: un *pack* per domini, funcions pures, injecció de
  dependències (res fa xarxa sense un `client` injectable).
- **100% de cobertura** (`--cov-fail-under=100`, branch) · **allowlist** de sortida
  · *rate-limit* · cache · **gate de `robots.txt`** per a cada portal.

```bash
pip install -e ".[dev]"
pytest                   # 560 tests, 100% de cobertura (branch)
python health_check.py   # arnès de salut en viu de les fonts externes
```

> Aquest repositori conté **només les eines** (el paquet `andorra_cli`). Els
> components de desplegament (servidor de documents/mapa, *pollers* d'alertes via
> cron, ponts de xatbot, l'[Overpass dedicat](deploy/overpass/README.md)) són
> específics de cada instal·lació i es configuren amb variables d'entorn.

Detall complet de l'arquitectura i la configuració: **[`SETUP.md`](SETUP.md)**.

---

## Llicència

MIT — vegeu [`LICENSE`](LICENSE). Projecte obert; les dades pertanyen a les seves
fonts respectives i se'n demana citació (p. ex. busos.ad, agenda.ad, OSM).
