# Prototipo de adquisición Shelly → MQTT → SQLite

Recolector de laboratorio para el TFG. Solicita el estado de un Shelly Gen2/Gen3 por MQTT, guarda cada medida en SQLite y exporta los datos a CSV. Solo envía `status_update`; no controla el relé.

## Requisitos

- Python 3.10 o posterior.
- Eclipse Mosquitto 2.x.
- Shelly Plug S Gen3 conectado a la misma red local de 2,4 GHz.
- IP del ordenador o Raspberry Pi que ejecutará Mosquitto.

## 1. Preparar Python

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

## 2. Configurar Mosquitto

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

## 3. Configurar el Shelly

1. Conecta el enchufe a la Wi-Fi de 2,4 GHz mediante su interfaz web o la aplicación Shelly.
2. Anota la IP y el `device_id` o *topic prefix*. Por defecto, el identificador tiene una forma similar a `shellyplugsg3-xxxxxxxxxxxx`.
3. En la configuración MQTT, activa MQTT e introduce:
   - servidor: `IP_DEL_ORDENADOR:1883`;
   - usuario: `tfg`;
   - contraseña: la creada con `mosquitto_passwd`;
   - *topic prefix*: conserva el valor por defecto para usarlo como `--device-id`.
4. Comprueba que la interfaz web muestra potencia, tensión, corriente y energía en `switch:0`.

El broker es el ordenador o Raspberry Pi, no el Shelly. Todos los equipos deben poder comunicarse por la red local; el aislamiento de clientes de la Wi-Fi impediría esta comunicación.

## 4. Registrar mediciones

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

## 5. Exportar y comprobar

```bash
python exportar_csv.py --db datos/mediciones.db --salida datos/mediciones.csv
```

Para exportar una sola carga:

```bash
python exportar_csv.py --carga lampara_01 --salida datos/lampara_01.csv
```

El CSV usa punto y coma como separador y UTF-8 con BOM para abrirlo directamente en Excel. Incluye la energía en Wh y kWh, además del JSON original para trazabilidad. La base de datos y los CSV quedan fuera de Git.

## 6. Ensayos

Sigue los ensayos P1–P7 y los criterios de aceptación de `docs/03_Diseno/PILOTO_LABORATORIO_v0.1.md`. Conserva el CSV y anota carga, duración, firmware e incidencias de cada prueba.

## Estructura de la base de datos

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
