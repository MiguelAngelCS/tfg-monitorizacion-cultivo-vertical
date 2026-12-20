#!/usr/bin/env python3

import argparse
import sqlite3
from pathlib import Path

from colector import Medicion
from escritor_influx import EscritorInflux


def main() -> None:
    parser = argparse.ArgumentParser(description="Migra las mediciones del piloto SQLite a InfluxDB 2.")
    parser.add_argument("--db", type=Path, default=Path("datos/mediciones.db"))
    parser.add_argument("--carga", help="Migra únicamente la carga indicada")
    args = parser.parse_args()

    consulta = """
        SELECT recibida_utc, dispositivo, carga, potencia_w, tension_v,
               corriente_a, factor_potencia, frecuencia_hz, energia_total_wh,
               salida_activa, mensaje_json
        FROM mediciones
    """
    parametros: tuple[str, ...] = ()
    if args.carga:
        consulta += " WHERE carga = ?"
        parametros = (args.carga,)
    consulta += " ORDER BY recibida_utc, dispositivo"

    escritor = EscritorInflux.desde_entorno()
    filas = 0
    try:
        with sqlite3.connect(args.db) as conexion:
            cursor = conexion.execute(consulta, parametros)
            for fila in cursor:
                medicion = Medicion(
                    recibida_utc=fila[0],
                    dispositivo=fila[1],
                    carga=fila[2],
                    potencia_w=fila[3],
                    tension_v=fila[4],
                    corriente_a=fila[5],
                    factor_potencia=fila[6],
                    frecuencia_hz=fila[7],
                    energia_total_wh=fila[8],
                    salida_activa=None if fila[9] is None else bool(fila[9]),
                    mensaje_json=fila[10],
                )
                escritor.guardar(medicion)
                filas += 1
    finally:
        escritor.cerrar()
    print(f"{filas} mediciones migradas a InfluxDB")


if __name__ == "__main__":
    main()
