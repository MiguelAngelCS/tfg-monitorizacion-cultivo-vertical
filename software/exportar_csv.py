#!/usr/bin/env python3

import argparse
import csv
import sqlite3
from pathlib import Path


def main() -> None:
    parser = argparse.ArgumentParser(description="Exporta las mediciones SQLite a CSV.")
    parser.add_argument("--db", type=Path, default=Path("datos/mediciones.db"))
    parser.add_argument("--salida", type=Path, default=Path("datos/mediciones.csv"))
    parser.add_argument("--carga", help="Exporta únicamente la carga indicada")
    args = parser.parse_args()

    consulta = """
        SELECT recibida_utc, dispositivo, carga, potencia_w, tension_v,
               corriente_a, factor_potencia, frecuencia_hz, energia_total_wh,
               energia_total_wh / 1000.0 AS energia_total_kwh,
               salida_activa, mensaje_json
        FROM mediciones
    """
    parametros: tuple[str, ...] = ()
    if args.carga:
        consulta += " WHERE carga = ?"
        parametros = (args.carga,)
    consulta += " ORDER BY recibida_utc, dispositivo"

    with sqlite3.connect(args.db) as conexion:
        cursor = conexion.execute(consulta, parametros)
        args.salida.parent.mkdir(parents=True, exist_ok=True)
        filas = 0
        with args.salida.open("w", encoding="utf-8-sig", newline="") as fichero:
            escritor = csv.writer(fichero, delimiter=";")
            escritor.writerow([columna[0] for columna in cursor.description])
            for fila in cursor:
                escritor.writerow(fila)
                filas += 1
        print(f"{filas} mediciones exportadas a {args.salida}")


if __name__ == "__main__":
    main()
