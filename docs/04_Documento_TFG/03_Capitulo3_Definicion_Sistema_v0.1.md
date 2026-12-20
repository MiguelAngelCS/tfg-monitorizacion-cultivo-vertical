# Capítulo 3 — Definición del sistema (v0.1 provisional)

> Borrador provisional (noviembre 2026). Todo lo marcado como **[hipótesis]** depende
> del levantamiento de datos en sala (pendiente de confirmar) y quedará
> fijado en la v1.0 cuando se realice.

## 3.1 Requisitos

**Funcionales:**

- RF1. Medición de potencia activa, energía acumulada y factor de potencia de
  cada carga accesible por toma de corriente.
- RF2. Adquisición continua con resolución temporal de 1 min o mejor (la
  literatura de referencia trabaja con paso horario [3], así que 1 min sobra con
  margen).
- RF3. Almacenamiento permanente en base de datos temporal con retención
  indefinida.
- RF4. Visualización en cuadros de mando: potencia instantánea por carga,
  energía diaria/semanal/mensual, históricos.
- RF5. Registro de variables ambientales auxiliares (temperatura/humedad
  interior si se instalan; temperatura/irradiancia exterior vía API meteorológica).
- RF6. Recuperación automática ante cortes de red y de alimentación
  (comportamiento validado en la literatura [8]).

**No funcionales:**

- RNF1. Bajo coste: presupuesto total inferior a 200 €.
- RNF2. Sin modificación de la instalación eléctrica existente (solo enchufes).
- RNF3. Software íntegramente de código abierto y publicado en repositorio público.
- RNF4. Desplegable y mantenible por personal no especializado (manual de
  usuario como entregable).
- RNF5. **[hipótesis]** Conectividad: la sala dispone de Wi-Fi; si la red
  universitaria impide el tráfico local MQTT, el broker se configura en modo
  aislado con la Raspberry Pi como punto de acceso dedicado.

## 3.2 Arquitectura provisional

El sistema sigue la arquitectura por capas validada en la literatura [8][12]:

1. **Capa de medida.** Smart plugs con medida integrada (tipo Shelly Plug S
   Gen3, 12 A Schuko) entre cada carga y su toma. **[hipótesis]** número de unidades:
   5–8 según inventario definitivo de la sala. Como ampliación opcional, pinzas
   amperimétricas no invasivas (tipo SCT-013) para la línea general [8].
2. **Capa de comunicaciones.** Los smart plugs publican sus medidas por MQTT
   (vía firmware de fabricante o Tasmota) sobre la red Wi-Fi local. Elección
   justificada por el menor consumo frente a HTTP [8] y por el desacoplo
   publish/subscribe.
3. **Capa de concentración y almacenamiento.** Raspberry Pi (reutilizando la
   instalada en la sala **[hipótesis a confirmar: modelo y disponibilidad]**)
   alojando el broker Mosquitto, el recolector de datos desarrollado en Python y
   **InfluxDB 2.x** como base de datos temporal definitiva. Se utiliza un bucket
   por instalación para separar los datos del laboratorio y de la planta piloto.
   SQLite queda limitado a la validación inicial del piloto y sus registros se
   pueden exportar y migrar a InfluxDB.
4. **Capa de visualización.** Grafana sobre la misma Raspberry Pi (o acceso web
   remoto según permita la red universitaria), con cuadros de mando por carga y
   agregados.
5. **Canal ambiental.** Servicio en el datalogger que consulta periódicamente
   una API meteorológica abierta (AEMET OpenData u Open-Meteo) para temperatura e
   irradiancia exterior, y —si se aprueba— sensores interiores de
   temperatura/humedad conectados a la Raspberry Pi.

## 3.3 Justificación de decisiones tecnológicas

- **Medida comercial frente a desarrollo propio (DIY).** La alternativa DIY
  (ESP32 + PZEM-004T, precisión >99 % [7]) ofrece control total pero exige
  fabricación, calibración y mantenimiento de cada nodo. Los smart plugs
  comerciales con API local y medida integrada reducen el riesgo de despliegue
  y mantienen el presupuesto; la precisión de la medida por enchufe está
  validada en la literatura [7]. La comparativa de modelos se cerró en
  noviembre de 2026 ([comparativa de sensores](../03_Diseno/COMPARATIVA_SENSORES_v0.1.md)):
  se selecciona el **Shelly Plug S Gen3** (MQTT nativo, API local sin nube,
  12 A/2500 W, ~20–25 €/ud), con el Tapo P110 EU como plan B si el presupuesto
  aprieta; Sonoff queda descartado (S31 en formato US de 120 V sin versión
  Schuko y POW no es enchufe, contrario a RNF2).
- **MQTT frente a HTTP.** Justificado experimentalmente por el ahorro energético
  y el desacoplo (sección 2.3) [8].
- **InfluxDB 2.x como base de datos definitiva.** Se selecciona por su despliegue
  sencillo junto a Grafana y por su adopción habitual en monitorización IoT y
  series temporales. TimescaleDB se evalúa como alternativa y se descarta para
  este proyecto porque supone mantener PostgreSQL y su extensión, una mayor
  complejidad de despliegue que no aporta una ventaja necesaria para los
  requisitos actuales. SQLite se reserva para el piloto inicial, con exportación
  CSV y migración de las mediciones a InfluxDB para la fase definitiva.
- **Raspberry Pi como concentrador.** Validada como hub central en sistemas
  equivalentes [8]; reutiliza hardware ya instalado (coste cero).

## 3.4 Variables y resolución temporal

| Variable | Origen | Resolución |
|---|---|---|
| Potencia activa (W) | Smart plug | 1 min |
| Energía acumulada (kWh) | Smart plug | 1 min |
| Factor de potencia | Smart plug | 1 min |
| Temperatura/humedad interior | Sensor SHT31 (opcional) | 5 min |
| Temperatura/irradiancia exterior | API meteorológica | 1 h |

## 3.5 Presupuesto preliminar **[hipótesis]**

| Partida | Estimación |
|---|---|
| 5–8 smart plugs con medida (Shelly Plug S Gen3, 20–25 €/ud) | 100–200 € |
| Sensores interiores temp/humedad (2 ud) | ~10 € |
| Material de red/cableado | ~10 € |
| Raspberry Pi | 0 € (reutilizada) |
| Software | 0 € (open source) |
| **Total** | **~120–220 €** (límite: 200 €; el extremo alto se cubre con el plan B Tapo P110 o reduciendo unidades) |

## 3.6 Decisiones pendientes de confirmar

1. Inventario definitivo de cargas, marcas y potencias (número de smart plugs).
2. Modelo y estado de la Raspberry Pi instalada; posibilidad de usarla como datalogger.
3. Cobertura Wi-Fi, política de red de la universidad y posibilidad de acceso remoto.
4. Número y tipo de tomas disponibles; posibilidad de medida no invasiva en línea general.
5. Existencia o no de climatización en la sala (no consta en el inventario actual).
