# Piloto de laboratorio del sistema de medida (v0.1)

## 1. Objetivo

Validar en laboratorio la cadena completa de adquisición antes de instalar equipos en la planta piloto:

**Shelly Plug S Gen3 → Wi-Fi/MQTT → Mosquitto → recolector Python → SQLite → CSV.**

El piloto debe demostrar que el sistema obtiene medidas periódicas, las almacena con fecha y carga asociada, conserva los datos tras reiniciar el recolector y reanuda la adquisición tras una interrupción de red. La comparación metrológica con un equipo patrón se realizará en una fase posterior si se dispone de él.

## 2. Alcance

El prototipo trabaja exclusivamente en modo lectura. La única orden MQTT enviada al enchufe es `status_update`, que solicita el estado del componente `switch:0`. No se envían órdenes de conmutación ni se modifican parámetros eléctricos del dispositivo.

SQLite se emplea únicamente en esta validación inicial por no requerir servicios adicionales. El sistema definitivo utiliza **InfluxDB 2.x**, con un bucket por instalación. El mismo broker Mosquitto puede alimentar simultáneamente el recolector SQLite del piloto y el escritor InfluxDB; además, las filas ya registradas se pueden exportar a CSV y migrar a InfluxDB con `software/migrar_sqlite_influx.py`. TimescaleDB queda documentada como alternativa evaluada y descartada por su mayor complejidad de despliegue para este proyecto.

## 3. Material del piloto

| Elemento | Cantidad | Función | Coste estimado |
|---|---:|---|---:|
| Shelly Plug S Gen3, modelo S3PL-00112EU | 1 imprescindible; 2 recomendado | Medida por toma | 20–25 €/ud |
| Ordenador del alumno o Raspberry Pi | 1 | Broker, recolector y almacenamiento | 0 € (existente) |
| Router o punto de acceso Wi-Fi de 2,4 GHz | 1 | Red local del piloto | 0 € (existente) |
| Carga de laboratorio conocida y dentro de los límites del enchufe | 1 | Ensayo con consumo real | 0 € (existente) |
| Medidor eléctrico de referencia | Opcional | Comparación independiente de V, W y Wh | Pendiente |

No es necesario adquirir inicialmente la Raspberry Pi, sensores ambientales, cableado eléctrico ni los 5–8 enchufes previstos para la sala. La segunda unidad Shelly permite ensayar dos cargas simultáneas y comprobar que el recolector separa correctamente los dispositivos, pero la primera validación puede hacerse con una.

La carga puede ser una lámpara, un ventilador o un equipo eléctrico doméstico en buen estado. Su potencia nominal sirve para comprobar el orden de magnitud, no para certificar la exactitud. No se utilizarán cargas que superen 12 A ni 2500 W, ni equipos averiados o con cableado manipulado.

## 4. Datos registrados

El recolector se suscribe a `<device_id>/status/switch:0` y solicita una actualización cada 30 s por defecto. Cada mensaje genera una fila con:

- instante de recepción en UTC;
- identificador del dispositivo y nombre asignado a la carga;
- potencia activa (W), tensión (V) y corriente (A);
- factor de potencia y frecuencia (Hz), cuando el dispositivo los facilite;
- energía activa acumulada (Wh);
- estado de salida y mensaje JSON original.

El periodo de 30 s proporciona margen frente al requisito RF2 de una muestra por minuto. El contador `aenergy.total` se conserva en Wh, tal como lo publica Shelly, y se convierte a kWh al exportar.

## 5. Procedimiento

La instalación y los comandos se detallan en `software/README.md`.

1. Conectar el Shelly a la Wi-Fi local de 2,4 GHz y anotar su `device_id` y dirección IP.
2. Configurar el broker MQTT local con autenticación. No es necesaria la nube para la adquisición.
3. Comprobar desde la interfaz web del Shelly que el componente `switch:0` presenta potencia, tensión, corriente y energía.
4. Iniciar el recolector con un nombre de carga identificativo, por ejemplo `lampara_01`.
5. Realizar los ensayos de la tabla siguiente y exportar el resultado a CSV.
6. Registrar fecha, versión del firmware, carga, duración, incidencias y archivos obtenidos.

## 6. Ensayos y criterios de aceptación

| Ensayo | Procedimiento | Resultado esperado |
|---|---|---|
| P1. Comunicaciones y valores plausibles | 10 min sin carga y 30 min con carga estable | Llegan muestras periódicas; V, A y W son coherentes con la carga; la energía no disminuye durante el ensayo |
| P2. Continuidad temporal | 60 min con carga estable e intervalo configurado de 30 s | Al menos 114 de las 120 muestras previstas (95 %) y resolución efectiva ≤60 s |
| P3. Variación de carga | 10 min apagada, 10 min con una carga y 10 min con otra | Los cambios de potencia quedan visibles en la serie y cada tramo puede identificarse |
| P4. Reinicio del recolector | Detener el proceso, esperar 2 min y volver a iniciarlo sobre la misma base de datos | Las filas anteriores permanecen y la adquisición continúa sin borrar datos |
| P5. Pérdida de Wi-Fi | Interrumpir la Wi-Fi 2 min y restablecerla | El cliente se reconecta y reanuda las muestras; la interrupción queda identificable como un hueco temporal |
| P6. Energía acumulada | Comparar la diferencia del contador Shelly con la integración temporal de potencia durante P2 | Desviación ≤5 % en una carga estable, salvo justificación por huecos o dinámica de la carga |
| P7. Dos dispositivos, si se compra la segunda unidad | Repetir P1 con dos identificadores y cargas distintas | No se mezclan las series y ambas se almacenan de forma concurrente |

## 7. Resultados que alimentan la memoria

- Configuración definitiva de red y MQTT documentada con capturas.
- Base SQLite y CSV del piloto como datos brutos de laboratorio.
- Tabla de disponibilidad, intervalo entre muestras y huecos de comunicación.
- Gráficas de potencia y energía de los ensayos.
- Comparación del consumo integrado con el contador del Shelly.
- Decisiones derivadas para el despliegue con Raspberry Pi y la base de datos definitiva.

## 8. Referencias técnicas

- [Shelly, documentación del componente Switch](https://shelly-api-docs.shelly.cloud/gen2/ComponentsAndServices/Switch/): campos del estado y topics MQTT.
- [Shelly Plug S Gen3, ficha del fabricante](https://www.shelly.com/products/shelly-plug-s-gen3-mtr-white-pack-x5): modelo, medida integrada, MQTT y límites eléctricos.
- [Eclipse Mosquitto, documentación](https://mosquitto.org/documentation/): broker y utilidades de autenticación.
