# Software de adquisición Shelly → MQTT → almacenamiento

El sistema tiene dos fases que comparten el mismo broker Mosquitto y el formato de mensajes Shelly:

| Fase | Almacenamiento | Uso |
|---|---|---|
| Piloto inicial | SQLite y CSV | Validación local sin servicios adicionales |
| Despliegue definitivo | InfluxDB 2.x y Grafana | Monitorización continua por instalación |

Los recolectores solicitan el estado mediante `status_update`; no controlan el relé. El prototipo SQLite se conserva sin cambios funcionales y puede ejecutarse en paralelo con `escritor_influx.py`.

## Fase 1 — Piloto local con SQLite

### Requisitos

- Python 3.10 o posterior.
- Eclipse Mosquitto 2.x.
- Shelly Plug S Gen3 conectado a la misma red local de 2,4 GHz.
- IP del ordenador o Raspberry Pi que ejecutará Mosquitto.

### 1. Preparar Python

Desde esta carpeta:

**Windows (PowerShell)**

```powershell
py -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

**Raspberry Pi OS / Linux**

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

### 2. Configurar Mosquitto

Instala Mosquitto desde [mosquitto.org/download](https://mosquitto.org/download/). En Raspberry Pi OS también puede instalarse con los paquetes `mosquitto` y `mosquitto-clients`.

Entra en `mosquitto/` y crea el usuario `tfg`; la utilidad pedirá la contraseña:

```bash
cd mosquitto
mosquitto_passwd -c passwd tfg
```

El fichero `passwd` contiene el hash de la contraseña y está excluido de Git. Arranca el broker en ese mismo directorio:

```bash
mosquitto -c lab.conf -v
```

`lab.conf` abre el puerto 1883, exige autenticación y mantiene los mensajes en memoria. Las mediciones sí quedan persistentes en SQLite. Deja este proceso abierto durante los ensayos y permite el acceso al puerto 1883 únicamente en la red local del laboratorio.

### 3. Configurar el Shelly

1. Conecta el enchufe a la Wi-Fi de 2,4 GHz mediante su interfaz web o la aplicación Shelly.
2. Anota la IP y el `device_id` o *topic prefix*. Por defecto, el identificador tiene una forma similar a `shellyplugsg3-xxxxxxxxxxxx`.
3. En la configuración MQTT, activa MQTT e introduce:
   - servidor: `IP_DEL_ORDENADOR:1883`;
   - usuario: `tfg`;
   - contraseña: la creada con `mosquitto_passwd`;
   - *topic prefix*: conserva el valor por defecto para usarlo como `--device-id`.
4. Comprueba que la interfaz web muestra potencia, tensión, corriente y energía en `switch:0`.

El broker es el ordenador o Raspberry Pi, no el Shelly. Todos los equipos deben poder comunicarse por la red local; el aislamiento de clientes de la Wi-Fi impediría esta comunicación.

### 4. Registrar mediciones

Abre otro terminal en `software/`, activa el entorno virtual y define la contraseña MQTT.

**Windows (PowerShell)**

```powershell
$env:MQTT_PASSWORD = Read-Host "Contraseña MQTT"
python colector.py --broker 192.168.1.20 --usuario tfg --device-id shellyplugsg3-xxxxxxxxxxxx --carga lampara_01
```

**Raspberry Pi OS / Linux**

```bash
read -rsp "Contraseña MQTT: " MQTT_PASSWORD; echo; export MQTT_PASSWORD
python colector.py --broker 192.168.1.20 --usuario tfg --device-id shellyplugsg3-xxxxxxxxxxxx --carga lampara_01
```

Sustituye la IP, el identificador y la carga por los valores reales. Por defecto se solicita una muestra cada 30 s y se crea `datos/mediciones.db`. Para otro intervalo o ubicación:

```bash
python colector.py --broker 192.168.1.20 --device-id shellyplugsg3-xxxxxxxxxxxx --carga ventilador_01 --intervalo 60 --db datos/mediciones.db
```

Para dos Shelly, ejecuta un recolector por dispositivo en terminales separados, con distinto `--device-id` y `--carga`. Ambos pueden escribir en la misma base de datos.

Cada línea del registro muestra fecha UTC, potencia, tensión, corriente y energía acumulada. Detén el proceso con `Ctrl+C`.

### 5. Exportar y comprobar

```bash
python exportar_csv.py --db datos/mediciones.db --salida datos/mediciones.csv
```

Para exportar una sola carga:

```bash
python exportar_csv.py --carga lampara_01 --salida datos/lampara_01.csv
```

El CSV usa punto y coma como separador y UTF-8 con BOM para abrirlo directamente en Excel. Incluye la energía en Wh y kWh, además del JSON original para trazabilidad. La base de datos y los CSV quedan fuera de Git.

### 6. Ensayos

Sigue los ensayos P1–P7 y los criterios de aceptación de `docs/03_Diseno/PILOTO_LABORATORIO_v0.1.md`. Conserva el CSV y anota carga, duración, firmware e incidencias de cada prueba.

## Fase 2 — Docker + InfluxDB 2 + Grafana

### 1. Configurar la instalación

Desde `software/`, copia `.env.example` como `.env` y sustituye todas las contraseñas, el token y los identificadores de ejemplo. `.env` está excluido de Git.

| Variable | Función |
|---|---|
| `MQTT_USERNAME`, `MQTT_PASSWORD` | Autenticación de Shelly y recolectores en Mosquitto |
| `MQTT_SAMPLE_INTERVAL` | Segundos entre solicitudes; mínimo 5 |
| `SHELLY_DEVICES` | Objeto JSON `{"device_id":"nombre_de_carga"}` con todos los enchufes |
| `INFLUX_URL` | URL de la API de InfluxDB 2 |
| `INFLUX_TOKEN` | Token con escritura y lectura del bucket |
| `INFLUX_ORG` | Organización de InfluxDB |
| `INFLUX_BUCKET` | Bucket de esta instalación, por ejemplo `planta_uca` |
| `INFLUX_INSTALLATION` | Etiqueta legible de la instalación |
| `INFLUX_ADMIN_USERNAME`, `INFLUX_ADMIN_PASSWORD` | Alta inicial de InfluxDB en ARM64 |
| `GRAFANA_ADMIN_USER`, `GRAFANA_ADMIN_PASSWORD` | Acceso inicial a Grafana |

Crea el fichero de contraseñas de Mosquitto con el mismo usuario y contraseña definidos en `.env`:

```bash
docker compose run --rm --entrypoint mosquitto_passwd mosquitto -c /mosquitto/config/passwd tfg
```

Si cambias `MQTT_USERNAME`, sustituye `tfg` al final del comando. El fichero `mosquitto/passwd` queda en un volumen montado y excluido de Git.

### 2. Arrancar en Raspberry Pi OS ARM64

La variante ARM64 ejecuta los cuatro servicios en la Raspberry Pi: Mosquitto, InfluxDB 2, Grafana y recolector.

```bash
docker compose -f docker-compose.yml -f docker-compose.arm64.yml up -d --build
```

InfluxDB se inicializa con la organización, bucket y token de `.env`. Los datos y configuraciones se conservan en volúmenes Docker.

### 3. Arrancar en Raspberry Pi OS armhf de 32 bits

InfluxDB 2 no publica una imagen `arm/v7`; su documentación exige un sistema de 64 bits para ejecutarlo en Raspberry Pi. En armhf, `docker-compose.yml` ejecuta Mosquitto, Grafana y recolector, mientras InfluxDB 2 se aloja en otro equipo de 64 bits.

Edita `.env` y apunta a ese servidor, con un token válido para el bucket:

```text
INFLUX_URL=http://IP_DEL_SERVIDOR_INFLUX:8086
```

Después arranca:

```bash
docker compose up -d --build
```

Las imágenes de Mosquitto, Grafana y Python seleccionan automáticamente la variante ARM disponible. La imagen de Mosquitto `arm/v6` puede ejecutarse en procesadores ARMv7 compatibles. La arquitectura de InfluxDB se comprobó contra los manifiestos de Docker Hub y la [documentación oficial de instalación](https://docs.influxdata.com/influxdb/v2/install/).

### 4. Comprobar y visualizar

```bash
docker compose ps
docker compose logs -f recolector
```

En ARM64 con InfluxDB local, usa los dos ficheros Compose también en los comandos de administración. Abre `http://IP_DE_LA_RASPBERRY:3000` e introduce las credenciales de Grafana. El datasource Flux y el dashboard **Monitorización energética del cultivo vertical** se cargan por provisioning.

El dashboard incluye potencia instantánea por dispositivo, energía en kWh durante el periodo seleccionado y estado MQTT online/offline. El selector **Instalación (bucket)** permite cambiar de bucket sin editar los paneles.

### 5. Ejecutar SQLite e InfluxDB a la vez

El contenedor `recolector` ya escribe en InfluxDB. Para conservar simultáneamente el piloto SQLite, ejecuta `colector.py` como en la fase 1 y apunta `--broker` a la IP de la Raspberry Pi o del ordenador que aloja Mosquitto. Ambos procesos pueden suscribirse a los mismos topics.

### 6. Migrar el piloto SQLite a InfluxDB

Define `INFLUX_URL`, `INFLUX_TOKEN`, `INFLUX_ORG`, `INFLUX_BUCKET` e `INFLUX_INSTALLATION` en el entorno del terminal y ejecuta:

```bash
python migrar_sqlite_influx.py --db datos/mediciones.db
```

Para migrar una sola carga:

```bash
python migrar_sqlite_influx.py --db datos/mediciones.db --carga lampara_01
```

La migración conserva los instantes UTC originales. InfluxDB identifica cada punto por medición, etiquetas y tiempo, por lo que repetir la misma migración no crea una serie temporal duplicada. El CSV de `exportar_csv.py` sigue disponible como copia portable.

## Estructura de la base de datos SQLite

La tabla `mediciones` contiene:

| Campo | Unidad o formato |
|---|---|
| `recibida_utc` | ISO 8601, UTC |
| `dispositivo` | `device_id` del Shelly |
| `carga` | Nombre asignado en el ensayo |
| `potencia_w` | W |
| `tension_v` | V |
| `corriente_a` | A |
| `factor_potencia` | Valor entre 0 y 1, si lo publica el equipo |
| `frecuencia_hz` | Hz, si lo publica el equipo |
| `energia_total_wh` | Wh acumulados por el Shelly |
| `salida_activa` | 0/1 |
| `mensaje_json` | Mensaje original |

El formato MQTT procede de la [documentación oficial del componente Switch](https://shelly-api-docs.shelly.cloud/gen2/ComponentsAndServices/Switch/).
