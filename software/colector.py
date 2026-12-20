#!/usr/bin/env python3

import argparse
import json
import logging
import math
import os
import sqlite3
import threading
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

import paho.mqtt.client as mqtt


LOGGER = logging.getLogger("colector")


@dataclass(frozen=True)
class Medicion:
    recibida_utc: str
    dispositivo: str
    carga: str
    potencia_w: float
    tension_v: float
    corriente_a: float
    factor_potencia: float | None
    frecuencia_hz: float | None
    energia_total_wh: float
    salida_activa: bool | None
    mensaje_json: str


class AlmacenSQLite:
    def __init__(self, ruta: Path):
        ruta.parent.mkdir(parents=True, exist_ok=True)
        self.conexion = sqlite3.connect(ruta, timeout=10, check_same_thread=False)
        self.bloqueo = threading.Lock()
        with self.conexion:
            self.conexion.execute("PRAGMA journal_mode=WAL")
            self.conexion.execute("PRAGMA busy_timeout=5000")
            self.conexion.execute(
                """
                CREATE TABLE IF NOT EXISTS mediciones (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    recibida_utc TEXT NOT NULL,
                    dispositivo TEXT NOT NULL,
                    carga TEXT NOT NULL,
                    potencia_w REAL NOT NULL,
                    tension_v REAL NOT NULL,
                    corriente_a REAL NOT NULL,
                    factor_potencia REAL,
                    frecuencia_hz REAL,
                    energia_total_wh REAL NOT NULL,
                    salida_activa INTEGER,
                    mensaje_json TEXT NOT NULL
                )
                """
            )
            self.conexion.execute(
                """
                CREATE INDEX IF NOT EXISTS idx_mediciones_dispositivo_fecha
                ON mediciones (dispositivo, recibida_utc)
                """
            )

    def guardar(self, medicion: Medicion) -> None:
        with self.bloqueo, self.conexion:
            self.conexion.execute(
                """
                INSERT INTO mediciones (
                    recibida_utc, dispositivo, carga, potencia_w, tension_v,
                    corriente_a, factor_potencia, frecuencia_hz,
                    energia_total_wh, salida_activa, mensaje_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    medicion.recibida_utc,
                    medicion.dispositivo,
                    medicion.carga,
                    medicion.potencia_w,
                    medicion.tension_v,
                    medicion.corriente_a,
                    medicion.factor_potencia,
                    medicion.frecuencia_hz,
                    medicion.energia_total_wh,
                    medicion.salida_activa,
                    medicion.mensaje_json,
                ),
            )

    def cerrar(self) -> None:
        with self.bloqueo:
            self.conexion.close()


def numero(datos: dict, clave: str, obligatorio: bool = True) -> float | None:
    valor = datos.get(clave)
    if valor is None and not obligatorio:
        return None
    if isinstance(valor, bool) or not isinstance(valor, (int, float)):
        raise ValueError(f"El campo {clave!r} no es numérico o está ausente")
    valor = float(valor)
    if not math.isfinite(valor):
        raise ValueError(f"El campo {clave!r} no es finito")
    return valor


def interpretar_estado(payload: bytes, dispositivo: str, carga: str) -> Medicion:
    try:
        datos = json.loads(payload)
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError("El mensaje no contiene JSON válido") from exc
    if not isinstance(datos, dict):
        raise ValueError("El estado debe ser un objeto JSON")

    energia = datos.get("aenergy")
    if not isinstance(energia, dict):
        raise ValueError("Falta el contador 'aenergy'")
    energia_total = numero(energia, "total")
    salida = datos.get("output")
    if salida is not None and not isinstance(salida, bool):
        raise ValueError("El campo 'output' debe ser booleano")

    return Medicion(
        recibida_utc=datetime.now(timezone.utc).isoformat(timespec="milliseconds"),
        dispositivo=dispositivo,
        carga=carga,
        potencia_w=numero(datos, "apower"),
        tension_v=numero(datos, "voltage"),
        corriente_a=numero(datos, "current"),
        factor_potencia=numero(datos, "pf", obligatorio=False),
        frecuencia_hz=numero(datos, "freq", obligatorio=False),
        energia_total_wh=energia_total,
        salida_activa=salida,
        mensaje_json=json.dumps(datos, ensure_ascii=False, separators=(",", ":")),
    )


def crear_cliente(args: argparse.Namespace, almacen: AlmacenSQLite) -> mqtt.Client:
    cliente = mqtt.Client(
        callback_api_version=mqtt.CallbackAPIVersion.VERSION2,
        client_id=f"tfg-colector-{args.device_id}-{os.getpid()}",
    )
    cliente.username_pw_set(args.usuario, os.environ["MQTT_PASSWORD"])
    cliente.reconnect_delay_set(min_delay=1, max_delay=30)
    topic_estado = f"{args.device_id}/status/switch:0"
    topic_orden = f"{args.device_id}/command/switch:0"

    def al_conectar(client, userdata, flags, reason_code, properties):
        if reason_code.is_failure:
            LOGGER.error("Conexión MQTT rechazada: %s", reason_code)
            return
        LOGGER.info("Conectado al broker; suscripción a %s", topic_estado)
        client.subscribe(topic_estado, qos=0)
        client.publish(topic_orden, "status_update", qos=0)

    def al_recibir(client, userdata, mensaje):
        try:
            medicion = interpretar_estado(mensaje.payload, args.device_id, args.carga)
            almacen.guardar(medicion)
        except (ValueError, sqlite3.Error) as exc:
            LOGGER.warning("Mensaje descartado: %s", exc)
            return
        LOGGER.info(
            "%s | %.2f W | %.1f V | %.3f A | %.3f Wh",
            medicion.recibida_utc,
            medicion.potencia_w,
            medicion.tension_v,
            medicion.corriente_a,
            medicion.energia_total_wh,
        )

    cliente.on_connect = al_conectar
    cliente.on_message = al_recibir
    cliente.user_data_set({"topic_orden": topic_orden})
    return cliente


def argumentos() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Registra en SQLite las medidas MQTT de un Shelly Gen2/Gen3."
    )
    parser.add_argument("--broker", required=True, help="IP o nombre del broker Mosquitto")
    parser.add_argument("--puerto", type=int, default=1883)
    parser.add_argument("--usuario", default=os.environ.get("MQTT_USERNAME", "tfg"))
    parser.add_argument("--device-id", required=True, help="Topic prefix del Shelly")
    parser.add_argument("--carga", required=True, help="Nombre asignado a la carga")
    parser.add_argument("--db", type=Path, default=Path("datos/mediciones.db"))
    parser.add_argument("--intervalo", type=float, default=30, help="Segundos entre solicitudes")
    args = parser.parse_args()
    if args.intervalo < 5:
        parser.error("--intervalo debe ser de al menos 5 segundos")
    if not 1 <= args.puerto <= 65535:
        parser.error("--puerto debe estar entre 1 y 65535")
    if not os.environ.get("MQTT_PASSWORD"):
        parser.error("Define la contraseña MQTT en la variable de entorno MQTT_PASSWORD")
    return args


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    args = argumentos()
    almacen = AlmacenSQLite(args.db)
    cliente = crear_cliente(args, almacen)
    topic_orden = f"{args.device_id}/command/switch:0"
    try:
        cliente.connect(args.broker, args.puerto, keepalive=60)
        cliente.loop_start()
        while True:
            time.sleep(args.intervalo)
            cliente.publish(topic_orden, "status_update", qos=0)
    except KeyboardInterrupt:
        LOGGER.info("Detención solicitada")
    finally:
        cliente.loop_stop()
        cliente.disconnect()
        almacen.cerrar()
        LOGGER.info("Base de datos cerrada")


if __name__ == "__main__":
    main()
