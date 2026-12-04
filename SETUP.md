# Configuració pas a pas

L'objectiu: deixar **totes** les eines a punt. La majoria funcionen sense tocar
res — llegeixen fonts oficials *en viu*. Aquesta guia cobreix els pocs passos que
depenen de cada instal·lació.

> En qualsevol moment, `python -m andorra_cli doctor` et diu què et queda:
> `[ok]` fet · `[TODO]` acció recomanada · `[opcional]` millora.

---

## 0. Instal·lació

```bash
git clone https://github.com/niltefa/andorra-cli
cd andorra-cli
python -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"      # CLI + tests
```

La **CLI** ja funciona:

```bash
python -m andorra_cli news --limit 5
python -m andorra_cli doctor
```

---

## 1. Servidor MCP (per fer servir les eines amb un agent)

Només cal si vols exposar les eines a Claude Desktop o al teu propi agent.

```bash
pip install -e ".[mcp]"          # instal·la el SDK d'MCP
python -m andorra_cli.server     # servidor stdio
```

Configuració per a **Claude Desktop** (`docs/claude_desktop_config.example.json`):

```json
{
  "mcpServers": {
    "andorra": {
      "command": "python",
      "args": ["-m", "andorra_cli.server"]
    }
  }
}
```

A partir d'aquí pots demanar a l'agent *"quines notícies hi ha?"*, *"subhastes del
Saig"*, *"pisos de lloguer a Encamp per menys de 1.200 €"* o *"què necessito per
viatjar a l'estranger"*.

---

## 2. Directori de dades local (alertes + farmàcies)

Algunes eines guarden estat local (criteris d'alerta del BOPA, el *seen-set*
anti-spam i el JSON de farmàcies de guàrdia). Per defecte és `./data`; pots
canviar-lo amb una variable d'entorn:

```bash
export ANDORRA_CLI_DATA=/ruta/a/les/dades
mkdir -p "$ANDORRA_CLI_DATA"
```

---

## 3. Eines que depenen d'un procés fora del nucli (opcionals)

El *core* és només llibreria estàndard i no programa res pel seu compte.
L'agenda rendeix més si l'alimentes des de fora (tu decideixes com: cron,
systemd timer…):

| Eina | Variable / ruta | Com alimentar-la |
|------|-----------------|------------------|
| **Agenda multi-font** (`events_upcoming`) | `ANDORRA_AGENDA_CACHE` → un fitxer JSON | Un renderitzador *headless* de la teva elecció que escrigui els esdeveniments. Sense això, l'agenda **encara funciona** amb l'RSS oficial. |

No inventa mai dades: si falta la font enriquida, cau a la font oficial bàsica.

La **farmàcia de guàrdia** (`farmacia_guardia`) ja no necessita cap procés extern:
llegeix el PDF mensual oficial la primera vegada que es consulta cada mes i el desa
com a JSON a `<ANDORRA_CLI_DATA>/farma/`. Si govern.ad no respon o el PDF no es pot
llegir, **encara retorna** l'enllaç al PDF oficial.

---

## 4. meteo.ad oficial (opcional)

El temps **ja funciona sense configurar res** (font Open-Meteo, sense registre).
L'API nacional `meteo.ad` és una millora opcional i concedeix accés **per IP
fixa**:

1. Demana accés Open Data per a la IP del teu servidor a `meteo.ad`.
2. Quan t'activin la IP, el pack `meteo` passa a usar-la automàticament.

---

## 5. URLs de documents/mapa allotjats (opcional)

Només si allotges el web app de documents vius / mapa interactiu. Si no, les
eines retornen rutes relatives.

```bash
export ANDORRA_CLI_DOCS_URL=https://els-teus-docs.example
export ANDORRA_CLI_MAP_URL=https://el-teu-mapa.example
```

---

## 6. Accions transaccionals (fer la gestió, no només llegir-la)

La **lectura i la cerca** són automàtiques. **Fer** una gestió (reservar una cita,
pagar, presentar un tràmit) passa per la capa segura `core/actions.py` —*scope*,
*dry-run*, confirmació humana i auditoria— i necessita la teva autenticació:

- **Reservar una cita prèvia**: només cal nom i dades de contacte, així que
  **és automatitzable**; cal connectar l'endpoint de reserva del portal oficial
  (es captura una sola vegada). Crea cites reals, per tant sempre amb confirmació
  i possibilitat d'anul·lar.
- **Pagar o presentar tràmits signats**: per llei requereixen el teu **certificat
  digital** i la teva signatura. No es poden automatitzar *sense tu*; l'eina
  prepara i et porta al pas exacte de signatura/pagament.

---

## 7. Overpass OSM propi (opcional, recomanat per a velocitat)

Les eines de `places` (cerca de restaurants/POI, `aparcaments`, `salut_centres`,
`gimnasos`, punts de reciclatge...) consulten Overpass. **Ja funcionen sense
configurar res** contra els miralls Overpass públics, que de vegades són lents
(10–90 s) o donen `502`.

Com que totes aquestes consultes només toquen **Andorra**, pots aixecar un
Overpass dedicat carregat només amb l'extracte d'Andorra: respon en **menys de 2
segons**. Quan l'actives, les eines l'usen automàticament i **cauen als miralls
públics** si mai no respon (cap punt únic de fallada nou).

```bash
export ANDORRA_OVERPASS_URL=http://127.0.0.1:12345/api/interpreter
```

Muntatge complet (contenidor Docker, refresc mensual i watchdog d'auto-reparació)
a **[`deploy/overpass/`](deploy/overpass/README.md)**.

---

## Resum ràpid

```bash
python -m andorra_cli doctor
```

- Tot `[ok]` o `[opcional]` → ja pots fer servir totes les eines de lectura.
- Els `[TODO]` són passos d'un sol cop (SDK d'MCP, directori de dades).
- Les accions transaccionals són l'únic que depèn de la teva autenticació.
