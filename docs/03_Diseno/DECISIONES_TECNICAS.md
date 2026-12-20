# Decisiones técnicas del sistema

Registro actualizado el **20 de diciembre de 2026**. Las decisiones se aplican al sistema de monitorización energética del TFG y se revisarán si cambian los requisitos verificados de la instalación.

## Decisiones adoptadas

| Fecha | Decisión | Justificación |
|---|---|---|
| 2026-12-04 | **Shelly Plug S Gen3** como sensor por toma | Enchufe Schuko de 230 V, medida integrada, MQTT nativo y API local sin dependencia de nube. Cumple la restricción de no modificar la instalación eléctrica. Límite de 12 A/2500 W y coste estimado de 20–25 €/ud. |
| 2026-12-04 | **Tapo P110 EU** como plan B | Alternativa Schuko con medida y menor coste. Se reserva para problema de presupuesto o disponibilidad, asumiendo que no ofrece MQTT nativo y su integración local depende de protocolo propio y componentes comunitarios. |
| 2026-12-20 | **Mosquitto/MQTT** para comunicaciones | Desacopla sensores, recolectores y almacenamiento mediante publicación/suscripción. Permite que SQLite e InfluxDB reciban los mismos topics y facilita la recuperación y el escalado por dispositivos. Mosquitto es un broker abierto, ligero y compatible con Raspberry Pi. |
| 2026-12-20 | **SQLite exclusivamente para el piloto inicial** | Permite validar la cadena de adquisición con un único proceso Python, sin instalar una base de datos. Las mediciones se exportan a CSV y se migran a InfluxDB conservando sus instantes originales. |
| 2026-12-20 | **InfluxDB 2.x para el despliegue definitivo** | Base orientada a series temporales, integración directa con Grafana mediante Flux y despliegue sencillo en Docker. Su adopción habitual en monitorización IoT se ajusta al patrón de escritura y consulta del proyecto. Se utiliza un bucket por instalación. |
| 2026-12-20 | **Grafana como visualización principal** | Es una herramienta abierta y ampliamente utilizada en monitorización energética e infraestructuras. Permite provisionar datasource y dashboards, consultar InfluxDB y organizar la visualización por instalación, dispositivo y carga. |

La arquitectura definitiva es **Shelly → Wi-Fi/MQTT → Mosquitto → escritor Python → InfluxDB 2 → Grafana**. SQLite permanece como una salida adicional de validación durante el piloto.

## Alternativas evaluadas / vías a explorar

### TimescaleDB

Base de datos temporal construida sobre PostgreSQL. Cumple los requisitos de almacenamiento y consulta y sería preferible si el proyecto necesitara integrar las series temporales con un modelo relacional complejo o con una instalación PostgreSQL existente.

Se descarta para el despliegue actual porque obliga a mantener PostgreSQL y su extensión, con mayor complejidad de instalación y administración que InfluxDB para este caso. La adopción de InfluxDB y Grafana en monitorización IoT ofrece una solución más directa para los requisitos actuales.

### FUXA

[FUXA](https://github.com/frangoteam/fuxa) es una plataforma SCADA/HMI web de código abierto desarrollada por **frangoteam**, con soporte MQTT nativo y edición de sinópticos industriales.

Se descarta como visualización principal por tres motivos:

1. Es menos estándar que Grafana en monitorización energética y de series temporales.
2. Añade superficie de despliegue y mantenimiento: backend Node.js, persistencia y gestión de usuarios propios.
3. Resolvería mediante configuración una parte de la presentación que el TFG plantea como desarrollo software propio, reduciendo ese aporte.

Queda como vía a explorar si el proyecto escala en número de variables medidas o si el tutor o los interesados necesitan un **sinóptico industrial tipo SCADA** con representación gráfica de la instalación, estados de proceso y controles visuales. Su eventual incorporación sería complementaria a InfluxDB y no cambia la decisión actual de usar Grafana como cuadro de mando principal.

### Sonoff S31 y Sonoff POW

- **Sonoff S31:** descartado porque es un enchufe de formato estadounidense NEMA, preparado para 120 V y 15 A, sin una versión Schuko equivalente adecuada para las tomas de la sala.
- **Sonoff POW:** descartado porque es un dispositivo empotrable o de carril DIN, no un enchufe. Su instalación contradice el requisito RNF2 de medir sin modificar la instalación eléctrica existente.

### SQLite como base definitiva

Su funcionamiento sin servidor es útil en el piloto, pero no se adopta como base final porque el sistema necesita consultas temporales y dashboards concurrentes en Grafana con un modelo de series temporales. Se conserva como fuente de validación y como formato desde el que migrar los datos iniciales.
