# Andorra CLI

🌐 [Català](README.md) · **Español** · [English](README.en.md) · [Français](README.fr.md)

**Toda Andorra, en una sola voz.**
Los datos y servicios de Andorra viven dispersos en decenas de webs, PDFs y
portales que no se hablan entre sí. Andorra CLI los unifica tras una única
interfaz limpia para que **puedas preguntarlo con palabras** —desde tu agente
(Claude Desktop o el tuyo propio, por MCP) o desde la terminal— y recibas una
respuesta **real, en vivo y verificable**. Sin inventos.

> Andorra casi no tiene APIs abiertas oficiales. Ese es justo el hueco que llena
> Andorra CLI: normalizar lo que está disperso (RSS, datos abiertos, GIS
> oficiales, *scraping* educado) y servirlo de forma coherente y honesta.

---

## Qué le puedes pedir

Ejemplos reales, tal como los dirías:

🚗 **Movilidad y tráfico**
- «¿Cuántas plazas libres hay **ahora mismo** en el Parc Central?» → contador
  oficial en tiempo real, con tendencia (se llena / se vacía).
- «Enséñame las cámaras de tráfico de la CG-2» · «¿Hay alguna incidencia en las
  carreteras?» · «¿Cuánto se tarda de Encamp a Andorra la Vella ahora?»
- «¿Dónde tengo el bus más cercano y cuándo pasa?» (tiempo real) · «Puntos de
  recarga eléctrica en Escaldes».

🏔️ **Tiempo, nieve y montaña**
- «¿Cuál es la cota de nieve mañana en Ordino?» · «Grosor y nevadas previstas a 5
  días.»
- «Calidad del aire y UV hoy» · «Nivel de polen esta semana.»
- «Refugios y caminos GR» · «Rutas de senderismo por la zona.»

📋 **Gestiones y administración**
- «¿Qué documentos necesito para **renovar la residencia**?» (quién, requisitos,
  pasos, precio, plazo) · «¿Hay **cita previa** libre en el Govern esta semana?»
- «¿Qué dice el **BOPA** de hoy sobre…?» (búsqueda + **texto completo**) ·
  «Calendario fiscal: ¿cuándo vence el IGI?»
- «Contacto y trámites de mi comú» · «Novedades de la **CASS**» · «Médicos
  concertados cerca.»

🏠 **Día a día**
- «Pisos de **alquiler** en Encamp por debajo de 1.200 €» → anuncios **en vivo**
  de varios portales inmobiliarios andorranos.
- «**Farmacia de guardia** esta noche» · «Precio más barato de **gasolina** ahora»
  · «¿Hay algún **corte de luz** en mi zona?»
- «Restaurante italiano en Escaldes» · «Gimnasios abiertos cerca» · «Puntos de
  reciclaje».

🎭 **Ocio y cultura**
- «¿Qué se puede hacer este fin de semana?» (agenda cultural) · «Titulares de la
  prensa de hoy» · «Webcams de las estaciones de esquí».
- «¿Dónde ponen el partido esta noche y en qué canal?» (programación deportiva).

Todo sale de **fuentes oficiales o verificables**, recuperadas **en el momento**.
Si un dato no existe o no se puede confirmar, el sistema te lo dice —nunca se lo
inventa.

---

## Cómo se accede

**Desde la terminal**, sin instalar nada más:

```bash
python -m andorra_cli news --limit 5
python -m andorra_cli places --kind restaurant --query pizza
python -m andorra_cli bopa "llei del joc"
python -m andorra_cli doctor            # qué hay que configurar para cada herramienta
```

**Desde tu agente (MCP)** — Claude Desktop o cualquier cliente MCP:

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

Y ya puedes pedirle cosas como *«búscame un piso de alquiler en Encamp por debajo
de 1.100 €»* o *«¿qué trámites de impuestos hay?»*. El paso a paso de
configuración está en **[`SETUP.md`](SETUP.md)**.

---

## Por qué puedes fiarte

- **No invento nada.** Cada respuesta viene de una fuente real y citada; lo que no
  se puede verificar, se dice claramente.
- **En vivo.** Precios, plazas libres, cita previa o el BOPA se recuperan en cada
  consulta, no de una lista congelada.
- **Legal y buen ciudadano.** Solo contacta con dominios de una lista blanca, con
  un User-Agent honesto, *rate-limit* y caché; y cada lectura de un portal se hace
  **solo si su `robots.txt` lo permite**.
- **Seguro.** Leer es automático; **hacer** una gestión (pagar, reservar, firmar)
  pasa por una capa con confirmación humana y nunca guarda tus credenciales.
- **Abierto y auditable.** Código MIT, núcleo solo con la biblioteca estándar de
  Python y **100% de cobertura de tests**.

---

## Todo lo que cubre

Cada herramienta declara su **fuente real** y su **estado**.

| Ámbito | Qué hace | Fuente real | Estado |
|------|--------|-----------|-------|
| **Noticias** | Titulares de la prensa andorrana | bondia, diari, altaveu, el poble, El Periòdic, La Veu Lliure (RSS) | ✅ en vivo |
| **RTVA** | Titulares + **parrilla TV/radio** (qué hacen y a qué hora) | `rtva.ad` | ✅ en vivo |
| **Agenda** | Agenda cultural **multifuente** | agenda.ad + agregador | ✅ en vivo |
| **Lugares (OSM)** | Restaurantes, POI, aparcamientos, merenderos | OpenStreetMap / Overpass | ✅ en vivo |
| **Bus (horarios)** | Paradas, salidas y trazado de línea | GTFS (feed comunitario) | ✅ en vivo |
| **Bus (tiempo real)** | Posiciones, salidas y rutas en directo | FEDA/Mou-te (HAFAS) | ✅ en vivo |
| **Carreteras** | Cámaras, quitanieves, incidencias, tiempo de trayecto | `app.mobilitat.ad` | ✅ en vivo |
| **Aparcamientos** | Ubicación y capacidad + **plazas libres EN TIEMPO REAL** (A. la Vella, con tendencia) | OSM + Comú A. la Vella (SIT) | ✅ en vivo |
| **Carga EV / bici** | Puntos de recarga eléctrica y aparcamiento seguro de bici | Govern · movilidad | ✅ en vivo |
| **Tiempo** | Previsión meteorológica | Open-Meteo (sin registro) | ✅ en vivo |
| **Nieve / montaña** | Cota de nieve, grosor y nevadas a 5 días | Open-Meteo | ✅ en vivo |
| **Aire** | Calidad del aire (AQI) + UV + polen | Open-Meteo / CAMS | ✅ en vivo |
| **Aludes** | Boletín de peligro (escala 1-5) + fuente oficial | meteo.ad/estatneu | 🔗 enlace oficial |
| **Carburantes** | **Precios oficiales** por estación, en vivo (volátiles) | Govern · Oficina de l'Energia | ✅ en vivo |
| **Electricidad** | **Avisos de corte** de FEDA (¿hay un corte ahora?) | FEDA · oficina virtual | ✅ en vivo |
| **Estadística** | Datos abiertos del Govern (GIS) | ArcGIS `sig.govern.ad` | ✅ en vivo |
| **Población / macro** | Población 2003–2025 · PIB (World Bank) | GIS Govern · World Bank | ✅ en vivo |
| **Turismo / patrimonio** | ~395 POIs · ~126 bienes culturales · ~269 árboles · ~182 lagos | GIS del Govern | ✅ en vivo |
| **Direcciones / terreno** | Geocoder de direcciones e inverso · edificabilidad · riesgo geológico · espacios protegidos | Registro INSPIRE · IDE Andorra | ✅ en vivo |
| **Farmacias** | **De guardia** (día/noche + Pas de la Casa) | PDF mensual oficial → JSON | ✅ en vivo |
| **Páginas amarillas** | Empresas (OSM) + consulta oficial | OSM + paginesgrogues.ad | ✅ en vivo |
| **Compra** | Gimnasios, tiendas y supermercados | OpenStreetMap | ✅ en vivo |
| **Salud** | Urgencias 116/112 + centros sanitarios en vivo | Govern/SAAS + OSM | ✅ en vivo |
| **CASS** | Novedades + médicos concertados + hub de gestiones | `cass.ad` | ✅ en vivo |
| **Trámites / gestiones** | Catálogo + **ficha del trámite** (requisitos, precio, plazo) en vivo | Seu Electrònica `e-tramits.ad` | ✅ en vivo |
| **Comuns** | Contacto de los 7 comuns + catálogo de trámites en vivo | webs oficiales + ecityclic | ✅ en vivo |
| **Cita previa** | Disponibilidad del Govern en vivo (solo lectura) | `cita.govern.ad` (Qmatic) | ✅ en vivo |
| **Fiscal** | Calendario (IRPF, IGI, sociedades) + próximos plazos | calendario legal + impostos.ad | 🔗 calculado + enlace oficial |
| **Residuos** | Puntos de reciclaje + recursos oficiales | OSM + servicios oficiales | ✅ en vivo |
| **Educación / empresa** | Sistemas escolares + crear SL/SA paso a paso en vivo | enlaces oficiales + e-tramits.ad | empresa ✅ en vivo · educación 🔗 enlaces |
| **Telecom / TV** | Andorra Telecom + radios FM + **programación deportiva** | API pública `dxp-bff` + OSM | ✅ en vivo |
| **Viajar / aduana** | Salir de Andorra (buses/aeropuertos) + requisitos + franquicias | operadores + Asuntos Exteriores + Aduana | ✅ en vivo / 📘 guía |
| **BOPA** | Búsqueda + **TEXTO COMPLETO** + alertas | openbopa.org + PDF oficial | ✅ en vivo |
| **Subastas** | Subastas del **Saig** + concursos, con texto completo | BOPA (Saig) | ✅ en vivo |
| **Vivienda** | Alquileres/ventas **en vivo** de **varios portales** + filtros | BuscoCasa, Nou Aire, … | ✅ en vivo |
| **Empleo** | Ofertas de empleo **en vivo** + hub oficial del Servei d'Ocupació + plazas públicas (BOPA) | Servei d'Ocupació (oficial) + BuscoFeina.ad | ✅ en vivo |
| **Segunda mano** | Anuncios de segunda mano **en vivo** + filtros (precio, parroquia) | Busco.ad (portal privado) | ✅ en vivo |
| **Meteo oficial** | Estaciones en vivo + previsión oficial | `meteo.ad` | 🟡 hay que registrar la IP |
| **Acciones** | Reservar, pagar, firmar un trámite | proveedores + certificado | 🔒 capa segura |

---

## Primeros pasos

Algunas funciones requieren un paso de configuración tuyo:

1. **Meteo oficial** → la API de `meteo.ad` concede acceso **por IP fija** tras un
   formulario (Open Data). Hasta entonces, el pack lo indica claramente y el tiempo
   ya funciona vía Open-Meteo sin registro.
2. **Pagar o firmar un trámite** → requiere tu **certificado digital** y tu firma.
   Actúas **sobre tus propios asuntos**, con confirmación explícita y cero
   credenciales guardadas.

`python -m andorra_cli doctor` te dice exactamente qué queda por configurar.

---

## Cómo funciona

Cada consulta sigue el mismo camino: se lee una **fuente oficial**, un **pack**
(parser puro) la normaliza, y `tools.py` la sirve tanto a la **CLI** como a
cualquier **agente por MCP**. Toda salida de red pasa por un guardián común
(allowlist, *rate-limit*, caché y `robots.txt`).

```mermaid
flowchart LR
    SRC["Fuentes oficiales / verificables<br/>RSS · GIS · datos abiertos · portales"]
    GUARD{{"Guardián de red<br/>allowlist · rate-limit · caché · robots.txt"}}
    PACK["Pack de dominio<br/>(parser puro)"]
    MODEL["Modelo normalizado"]
    TOOLS["tools.py<br/>(fuente de verdad)"]
    CLI["CLI · terminal"]
    MCP["Servidor MCP · agente"]

    SRC --> GUARD --> PACK --> MODEL --> TOOLS
    TOOLS --> CLI
    TOOLS --> MCP
```

**Leer** es automático. **Actuar** (pagar, reservar, firmar) pasa por una capa
separada con cuatro garantías:

```mermaid
flowchart LR
    U["Agente / persona"] --> Q{"¿Leer o actuar?"}
    Q -->|Leer| T["tools.py → fuente en vivo"]
    Q -->|"Actuar (pagar/reservar/firmar)"| A["Capa de acciones<br/>scope · dry-run · confirmación humana · auditoría"]
    A --> P["Proveedor + tu certificado"]
```

---

## Para desarrolladores

El flujo es siempre el mismo: **fuente → pack (parser puro) → modelo normalizado →
`tools.py` → CLI o MCP**. Añadir un dominio nuevo = añadir un `pack`, su test con
un *fixture* y registrarlo.

- **Núcleo solo con la biblioteca estándar** → portátil, auditable, mínima
  superficie de ataque. Las dependencias pesadas son opcionales.
- **Atómico y modular**: un *pack* por dominio, funciones puras, inyección de
  dependencias (nada hace red sin un `client` inyectable).
- **100% de cobertura** (`--cov-fail-under=100`, branch) · **allowlist** de salida
  · *rate-limit* · caché · **gate de `robots.txt`** por portal.

```bash
pip install -e ".[dev]"
pytest                   # 560 tests, 100% de cobertura (branch)
python health_check.py   # arnés de salud en vivo de las fuentes externas
```

> Este repositorio contiene **solo las herramientas** (el paquete `andorra_cli`).
> Los componentes de despliegue (servidor de documentos/mapa, *pollers* de alertas
> vía cron, puentes de chatbot, el [Overpass dedicado](deploy/overpass/README.md))
> son específicos de cada instalación y se configuran con variables de entorno.

Detalle completo de la arquitectura y la configuración: **[`SETUP.md`](SETUP.md)**.

---

## Licencia

MIT — ver [`LICENSE`](LICENSE). Proyecto abierto; los datos pertenecen a sus
fuentes respectivas y se pide citarlas (p. ej. busos.ad, agenda.ad, OSM).
