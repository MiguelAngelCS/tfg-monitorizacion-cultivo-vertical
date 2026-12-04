# Comparativa de smart plugs con medida para la planta piloto (v0.1 — 2026-11-16)

> Cierre de la decisión pendiente del Cap. 3 (comparativa de sensores por tomas).
> Criterio de selección: enchufe Schuko (230 V), medición de potencia/energía,
> integración limpia con el stack MQTT + Raspberry Pi sin depender de nube, y
> presupuesto. Todas las cifras proceden de datasheets oficiales (Shelly: PDFs
> locales en el repo de trabajo; Tapo/Sonoff: datasheets del fabricante).

## Candidatos evaluados

| Modelo | Schuko 230 V | Medidas | MQTT nativo | Nube obligatoria | Imax / Pmax | Precio aprox. |
|---|---|---|---|---|---|---|
| **Shelly Plug S Gen3** | Sí (tipo F/E) | V, A, W, kWh | **Sí** (broker propio, documentado) | No (API local + webhooks + scripts) | 12 A / 2500 W (resistivo) | ~20-25 € |
| Tapo P110 (EU) | Sí | V, A, W, kWh (FP en app) | No (protocolo local propio; integración HA comunitaria) | Solo para el alta inicial | 16 A / 3680 W | ~15-20 € |
| Nous A1T (Tasmota) | Sí | V, A, W, kWh, FP | **Sí** (Tasmota publica directo) | No | 16 A / 3680 W | ~13-16 € |
| Sonoff S31 | **No** (NEMA 120 V, 15 A) | V, A, W | No (eWeLink; requiere flasheo) | Alta inicial en app | — | — |
| Sonoff POW (R2/R3) | No es enchufe (empotrable/DIN) | V, A, W, kWh, PF | Sí (vía ESPHome/Tasmota) | No | 15-25 A | ~15-20 € |

## Análisis

**Shelly Plug S Gen3 — seleccionado.** Es el único candidato de marca consolidada
que cumple todo sin modificaciones: MQTT nativo contra broker propio (documentado
en su API oficial, que además expone webhooks, websocket saliente y scripts
embebidos), API local REST completa, y funcionamiento 100 % local tras el alta.
Limitación: 12 A máx. de conmutación (2500 W resistivos). Las cargas previstas de
la sala (iluminación LED de germinación/crecimiento, bomba de riego con fuente,
futura segunda bomba) están típicamente en el rango de decenas a unos pocos
cientos de vatios, muy por debajo del límite; cualquier carga >2500 W quedaría
fuera de la medida por enchufe y se trataría con la opción de pinzas CT (objetivo
opcional 6). El dato de medida (V, A, W, kWh) cubre los requisitos RF1-RF3 del
Cap. 3.

**Tapo P110 (EU).** Atractivo por precio y por 16 A, pero no habla MQTT de
fábrica: el acceso local pasa por un protocolo propio con integración
comunitaria (usable, pero dependencia de mantenimiento ajeno) y el alta inicial
requiere la app Tapo. Correcto como plan B si el presupuesto aprieta.

**Nous A1T (Tasmota pre-instalado).** Interesante técnicamente (MQTT nativo,
16 A, mide factor de potencia, barato), pero marca minorista con soporte y
homogeneidad de hardware menos garantizados. Se descarta por riesgo de
despliegue en una instalación que debe quedar operativa a largo plazo sin
mantenimiento experto; se menciona como alternativa documentada.

**Sonoff S31.** Descartado: es enchufe americano (120 V/15 A, formato NEMA),
no existe versión Schuko con medida equivalente de Sonoff. **Sonoff POW** mide
bien pero no es enchufe (va empotrado o en carril DIN), lo que contradice la
restricción del proyecto de no tocar la instalación.

## Decisión y presupuesto

- **Sensor elegido: Shelly Plug S Gen3**, cantidad 5-8 según inventario final
  de cargas (pendiente de confirmar). Coste estimado: 100-200 €, dentro del
  presupuesto del proyecto (<200 €), adquisición a cargo de la UCA según lo
  acordado con el tutor.
- **Laboratorio del alumno:** 2 unidades para validación metrológica en
  Barcelona (compra particular del alumno, fuera del presupuesto del TFG).

## Fuentes

- Shelly Plug S Gen3 y Plug S MTR Gen3 — datasheets oficiales (PDF locales,
  `docs/02_Analisis_EstadoArte/fuentes/Shelly/` del repo de trabajo). MTR Gen3:
  220-230 V, conmutación máx. 12 A, 2500 W resistivos, voltímetro/amperímetro/
  contadores de potencia y energía integrados, componente MQTT en API oficial.
- Tapo P110 — datasheet TP-Link: 100-240 V versión EU 16 A / 3680 W, medición
  de energía en tiempo real e histórico (versión UK: 13 A / 2990 W).
- Sonoff S31 — manual y ficha Sonoff: 120 V AC, 15 A máx., formato US Type.
- Nous A1T — especificación Tasmota (dispositivo soportado, medición CSE7766).
