import statistics
from abc import ABC, abstractmethod
from collections import Counter

from modelos.pregunta import PreguntaConOpciones, PreguntaEscala


def generar_barras(conteos, total):
    # Dibuja barras de texto con cantidad y porcentaje para cada etiqueta
    ancho = max(len(etiqueta) for etiqueta, _ in conteos)
    lineas = []
    for etiqueta, cantidad in conteos:
        porcentaje = cantidad * 100.0 / total
        barra = "#" * int(round(porcentaje / 5))
        lineas.append("  {:<{w}} | {:<20} {} ({:.1f}%)".format(
            etiqueta, barra, cantidad, porcentaje, w=ancho))
    return lineas


def contar_opciones(pregunta, valores):
    # Cuenta la frecuencia de cada opcion configurada en la pregunta
    elegidas = []
    for v in valores:
        if v is None:
            continue
        elegidas.extend(v if isinstance(v, list) else [v])
    conteo = Counter(elegidas)
    return [(o, conteo.get(o, 0)) for o in pregunta.opciones]


def calcular_resumen_escala(valores):
    # Calcula media, mediana y moda sobre respuestas numericas validas
    conteo = Counter(valores)
    mayor = max(conteo.values())
    return {
        "media": round(statistics.mean(valores), 2),
        "mediana": statistics.median(valores),
        "moda": sorted(v for v, c in conteo.items() if c == mayor),
    }


def _formatear_valor_individual(valor):
    if valor is None:
        return "Omitida"
    if isinstance(valor, list):
        return ", ".join(str(item) for item in valor)
    return str(valor)


class EstrategiaAnalisis(ABC):
    # Patron Strategy interfaz comun para analizar resultados de una encuesta

    clave = ""
    nombre = ""

    @abstractmethod
    def calcular(self, encuesta, respuestas):
        # Devuelve un diccionario estructurado para la interfaz grafica
        pass

    @abstractmethod
    def formatear(self, encuesta, respuestas):
        # Devuelve las lineas de texto para mostrar el reporte en consola
        pass


class EstrategiaEstadistica(EstrategiaAnalisis):
    # Estrategia de resumen estadistico completo sin nombres de participantes

    clave = "estadistica"
    nombre = "Resumen estadístico"

    def calcular(self, encuesta, respuestas):
        total = len(respuestas)
        preguntas_datos = []
        if total == 0:
            return {"tipo": self.clave, "preguntas": preguntas_datos}

        for i, pregunta in enumerate(encuesta.preguntas):
            valores = [r.valores[i] for r in respuestas]
            base = getattr(pregunta, "pregunta_base", pregunta)
            entrada = {
                "numero": i + 1,
                "enunciado": pregunta.enunciado,
                "tipo": pregunta.tipo,
            }
            if isinstance(base, PreguntaConOpciones):
                entrada["analisis"] = "opciones"
                entrada["opciones"] = [
                    {
                        "opcion": opcion,
                        "cantidad": cantidad,
                        "porcentaje": round(cantidad * 100.0 / total, 1),
                    }
                    for opcion, cantidad in contar_opciones(base, valores)
                ]
            elif isinstance(base, PreguntaEscala):
                entrada["analisis"] = "escala"
                validos = [v for v in valores if v is not None]
                if validos:
                    conteo = Counter(validos)
                    entrada["estadisticas"] = calcular_resumen_escala(validos)
                    entrada["frecuencias"] = [
                        {
                            "valor": n,
                            "cantidad": conteo.get(n, 0),
                            "porcentaje": round(conteo.get(n, 0) * 100.0 / total, 1),
                        }
                        for n in range(PreguntaEscala.MINIMO, PreguntaEscala.MAXIMO + 1)
                    ]
                else:
                    entrada["estadisticas"] = {"media": None, "mediana": None, "moda": []}
                    entrada["frecuencias"] = []
            else:
                entrada["analisis"] = "texto"
                entrada["respuestas"] = [v for v in valores if v is not None]
            preguntas_datos.append(entrada)

        return {"tipo": self.clave, "preguntas": preguntas_datos}

    def formatear(self, encuesta, respuestas):
        datos = self.calcular(encuesta, respuestas)
        total = len(respuestas)
        lineas = []
        for p in datos["preguntas"]:
            lineas.append("")
            lineas.append("P{}. {} [{}]".format(p["numero"], p["enunciado"], p["tipo"]))
            if p["analisis"] == "opciones":
                conteos = [(o["opcion"], o["cantidad"]) for o in p["opciones"]]
                lineas.extend(generar_barras(conteos, total))
            elif p["analisis"] == "escala":
                est = p["estadisticas"]
                if est["media"] is None:
                    lineas.append("  Sin respuestas registradas.")
                else:
                    conteos = [(str(f["valor"]), f["cantidad"]) for f in p["frecuencias"]]
                    lineas.extend(generar_barras(conteos, total))
                    lineas.append("  Media:   {:g}".format(est["media"]))
                    lineas.append("  Mediana: {:g}".format(est["mediana"]))
                    lineas.append("  Moda:    {}".format(", ".join(str(m) for m in est["moda"])))
            else:
                if not p["respuestas"]:
                    lineas.append("  Sin respuestas registradas.")
                else:
                    lineas.extend("  * {}".format(v) for v in p["respuestas"])
        return lineas


class EstrategiaPorParticipante(EstrategiaAnalisis):
    # Estrategia que detalla las respuestas individuales de cada participante

    clave = "por_participante"
    nombre = "Resultados por participante"

    def calcular(self, encuesta, respuestas):
        participantes = []
        preguntas = encuesta.preguntas
        for idx, respuesta in enumerate(respuestas, 1):
            es_anonimo = not bool(respuesta.participante)
            nombre = "Persona anónima" if es_anonimo else respuesta.participante
            fecha = respuesta.fecha_hora.strftime("%Y-%m-%d %H:%M:%S")
            detalle = []
            for num, (pregunta, valor) in enumerate(zip(preguntas, respuesta.valores), 1):
                detalle.append({
                    "numero": num,
                    "enunciado": pregunta.enunciado,
                    "tipo": pregunta.tipo,
                    "omitida": valor is None,
                    "texto": _formatear_valor_individual(valor),
                })
            participantes.append({
                "numero": idx,
                "participante": nombre,
                "es_anonimo": es_anonimo,
                "fecha_hora": fecha,
                "respuestas": detalle,
            })
        return {"tipo": self.clave, "participantes": participantes}

    def formatear(self, encuesta, respuestas):
        datos = self.calcular(encuesta, respuestas)
        lineas = []
        for item in datos["participantes"]:
            lineas.append("")
            lineas.append("Participante #{}: {} ({})".format(
                item["numero"], item["participante"], item["fecha_hora"]))
            for resp in item["respuestas"]:
                lineas.append("  P{}. {} [{}]: {}".format(
                    resp["numero"], resp["enunciado"], resp["tipo"], resp["texto"]))
        return lineas


# Catalogo de estrategias de analisis disponibles
ESTRATEGIAS_ANALISIS = {
    EstrategiaEstadistica.clave: EstrategiaEstadistica,
    EstrategiaPorParticipante.clave: EstrategiaPorParticipante,
}
