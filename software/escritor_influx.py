#!/usr/bin/env python3

import json
import logging
import os
import time
from datetime import datetime, timezone

import paho.mqtt.client as mqtt
from influxdb_client import InfluxDBClient, Point, WritePrecision
from influxdb_client.client.exceptions import InfluxDBError
from influxdb_client.client.write_api import SYNCHRONOUS
from influxdb_client.rest import ApiException
from urllib3.exceptions import HTTPError

from colector import Medicion, interpretar_estado


LOGGER = logging.getLogger("escritor-influx")


def variable_obligatoria(nombre: str) -> str:
    valor = os.environ.get(nombre)
    if not valor:
        raise ValueError(f"Falta la variable de entorno {nombre}")
    return valor


class EscritorInflux:
    def __init__(self, url: str, token: str, org: str, bucket: str, instalacion: str):
        self.org = org
        self.bucket = bucket
        self.instalacion = instalacion
        self.cliente = InfluxDBClient(url=url, token=token, org=org)
        if not self.cliente.ping():
            self.cliente.close()
            raise ConnectionError(f"InfluxDB no responde en {url}")
        self.escritura = self.cliente.write_api(write_options=SYNCHRONOUS)

    @classmethod
    def desde_entorno(cls) -> "EscritorInflux":
        bucket = variable_obligatoria("INFLUX_BUCKET")
        return cls(
            url=variable_obligatoria("INFLUX_URL"),
            token=variable_obligatoria("INFLUX_TOKEN"),
            org=variable_obligatoria("INFLUX_ORG"),
            bucket=bucket,
            instalacion=os.environ.get("INFLUX_INSTALLATION", bucket),
        )

    def punto_base(self, measurement: str, dispositivo: str, carga: str) -> Point:
        return (
            Point(measurement)
            .tag("instalacion", self.instalacion)
            .tag("dispositivo", dispositivo)
            .tag("carga", carga)
        )

    def guardar(self, medicion: Medicion) -> None:
        punto = (
            self.punto_base("consumo_electrico", medicion.dispositivo, medicion.carga)
            .field("potencia_w", medicion.potencia_w)
            .field("tension_v", medicion.tension_v)
            .field("corriente_a", medicion.corriente_a)
            .field("energia_total_wh", medicion.energia_total_wh)
            .time(datetime.fromisoformat(medicion.recibida_utc), WritePrecision.MS)
        )
        if medicion.factor_potencia is not None:
            punto.field("factor_potencia", medicion.factor_potencia)
        if medicion.frecuencia_hz is not None:
            punto.field("frecuencia_hz", medicion.frecuencia_hz)
        if medicion.salida_activa is not None:
            punto.field("salida_activa", medicion.salida_activa)
        self.escritura.write(bucket=self.bucket, org=self.org, record=punto)

    def guardar_estado(self, dispositivo: str, carga: str, online: bool) -> None:
        punto = (
            self.punto_base("estado_dispositivo", dispositivo, carga)
            .field("online", online)
            .time(datetime.now(timezone.utc), WritePrecision.MS)
        )
        self.escritura.write(bucket=self.bucket, org=self.org, record=punto)

    def cerrar(self) -> None:
        self.escritura.close()
        self.cliente.close()


def configuracion_mqtt() -> tuple[str, int, str, str, dict[str, str], float]:
    try:
        dispositivos = json.loads(variable_obligatoria("SHELLY_DEVICES"))
    except json.JSONDecodeError as exc:
        raise ValueError("SHELLY_DEVICES debe ser un objeto JSON válido") from exc
    if not isinstance(dispositivos, dict) or not dispositivos:
        raise ValueError("SHELLY_DEVICES debe relacionar device_id y carga")
    if any(
        not isinstance(device_id, str)
        or not device_id
        or "/" in device_id
        or not isinstance(carga, str)
        or not carga
        for device_id, carga in dispositivos.items()
    ):
        raise ValueError("Cada device_id y carga debe ser texto no vacío; no uses '/'")

    puerto = int(os.environ.get("MQTT_PORT", "1883"))
    intervalo = float(os.environ.get("MQTT_SAMPLE_INTERVAL", "30"))
    if not 1 <= puerto <= 65535:
        raise ValueError("MQTT_PORT debe estar entre 1 y 65535")
    if intervalo < 5:
        raise ValueError("MQTT_SAMPLE_INTERVAL debe ser de al menos 5 segundos")
    return (
        os.environ.get("MQTT_HOST", "localhost"),
        puerto,
        os.environ.get("MQTT_USERNAME", "tfg"),
        variable_obligatoria("MQTT_PASSWORD"),
        dispositivos,
        intervalo,
    )


def crear_cliente(
    host: str,
    puerto: int,
    usuario: str,
    password: str,
    dispositivos: dict[str, str],
    escritor: EscritorInflux,
) -> mqtt.Client:
    cliente = mqtt.Client(
        callback_api_version=mqtt.CallbackAPIVersion.VERSION2,
        client_id=f"tfg-influx-{os.getpid()}",
    )
    cliente.username_pw_set(usuario, password)
    cliente.reconnect_delay_set(min_delay=1, max_delay=30)

    def al_conectar(client, userdata, flags, reason_code, properties):
        if reason_code.is_failure:
            LOGGER.error("Conexión MQTT rechazada: %s", reason_code)
            return
        for device_id in dispositivos:
            client.subscribe(f"{device_id}/status/switch:0", qos=0)
            client.subscribe(f"{device_id}/online", qos=0)
            client.publish(f"{device_id}/command/switch:0", "status_update", qos=0)
        LOGGER.info("Suscripciones MQTT preparadas para %d dispositivos", len(dispositivos))

    def al_recibir(client, userdata, mensaje):
        device_id = mensaje.topic.split("/", 1)[0]
        carga = dispositivos.get(device_id)
        if carga is None:
            return
        try:
            if mensaje.topic == f"{device_id}/online":
                online = json.loads(mensaje.payload)
                if not isinstance(online, bool):
                    raise ValueError("El topic online debe contener true o false")
                escritor.guardar_estado(device_id, carga, online)
                LOGGER.info("%s | online=%s", device_id, online)
                return
            medicion = interpretar_estado(mensaje.payload, device_id, carga)
            escritor.guardar(medicion)
            LOGGER.info("%s | %s | %.2f W", device_id, carga, medicion.potencia_w)
        except (ValueError, UnicodeDecodeError, json.JSONDecodeError, InfluxDBError, ApiException, HTTPError) as exc:
            LOGGER.warning("Mensaje descartado: %s", exc)

    cliente.on_connect = al_conectar
    cliente.on_message = al_recibir
    return cliente


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    host, puerto, usuario, password, dispositivos, intervalo = configuracion_mqtt()
    escritor = EscritorInflux.desde_entorno()
    cliente = crear_cliente(host, puerto, usuario, password, dispositivos, escritor)
    try:
        cliente.connect(host, puerto, keepalive=60)
        cliente.loop_start()
        while True:
            time.sleep(intervalo)
            for device_id in dispositivos:
                cliente.publish(f"{device_id}/command/switch:0", "status_update", qos=0)
    except KeyboardInterrupt:
        LOGGER.info("Detención solicitada")
    finally:
        cliente.loop_stop()
        cliente.disconnect()
        escritor.cerrar()
        LOGGER.info("Conexiones cerradas")


if __name__ == "__main__":
    main()
