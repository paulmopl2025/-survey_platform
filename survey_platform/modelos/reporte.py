from abc import ABC
from collections import Counter

from modelos.pregunta import PreguntaConOpciones, PreguntaEscala
from patrones.analisis_strategy import (
    EstrategiaEstadistica,
    generar_barras,
)


class ReporteAnalitico(ABC):
    # Clase base para generar el análisis de resultados de una encuesta (RF-07).
    # Contexto del patron Strategy: delega el analisis de las preguntas de escala
    # en la estrategia elegida, que se puede cambiar en tiempo de ejecucion.

    titulo = "Reporte"

    def __init__(self, estrategia=None):
        self._estrategia = estrategia or EstrategiaEstadistica()

    @property
    def estrategia(self):
        return self._estrategia

    @estrategia.setter
    def estrategia(self, nueva_estrategia):
        self._estrategia = nueva_estrategia

    def generar(self, encuesta, respuestas):
        total = len(respuestas)
        lineas = [
            "Reporte: {} ({})".format(encuesta.titulo, self.titulo),
            "Estrategia de análisis: {}".format(self._estrategia.nombre),
            "Total de participantes: {}".format(total),
        ]
        if total == 0:
            lineas.append("Aún no hay respuestas para analizar.")
            return "\n".join(lineas)

        for i, pregunta in enumerate(encuesta.preguntas):
            valores = [r.valores[i] for r in respuestas]
            lineas.append("")
            lineas.append("P{}. {} [{}]".format(i + 1, pregunta.enunciado, pregunta.tipo))
            lineas.extend(self._analizar_pregunta(pregunta, valores, total))
        return "\n".join(lineas)

    def construir_datos(self, encuesta, respuestas):
        # Construye la estructura de datos del reporte para los adaptadores de exportacion
        total = len(respuestas)
        datos = {
            "encuesta_id": encuesta.id,
            "titulo": encuesta.titulo,
            "reporte": self.titulo,
            "estrategia": self._estrategia.clave,
            "total_participantes": total,
            "preguntas": [],
        }
        if total == 0:
            return datos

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
                    for opcion, cantidad in self._contar_opciones(base, valores)
                ]
            elif isinstance(base, PreguntaEscala):
                entrada["analisis"] = "escala"
                validos = [v for v in valores if v is not None]
                if validos:
                    # "estadisticas" se mantiene siempre para que los exportadores (Adapter) no cambien
                    entrada["estadisticas"] = self._resumen_estadistico(validos)
                    entrada["resultado_estrategia"] = self._estrategia.calcular(validos, total)
                else:
                    entrada["estadisticas"] = {"media": None, "mediana": None, "moda": []}
                    entrada["resultado_estrategia"] = None
            else:
                entrada["analisis"] = "texto"
                entrada["respuestas"] = [v for v in valores if v is not None]
            datos["preguntas"].append(entrada)
        return datos

    def _contar_opciones(self, pregunta, valores):
        # Cuenta la frecuencia de cada opcion configurada en la pregunta
        elegidas = []
        for v in valores:
            if v is None:
                continue
            elegidas.extend(v if isinstance(v, list) else [v])
        conteo = Counter(elegidas)
        return [(o, conteo.get(o, 0)) for o in pregunta.opciones]

    def _analizar_pregunta(self, pregunta, valores, total):
        base = getattr(pregunta, "pregunta_base", pregunta)
        if isinstance(base, PreguntaConOpciones):
            return self._generar_barras(self._contar_opciones(base, valores), total)
        if isinstance(base, PreguntaEscala):
            validos = [v for v in valores if v is not None]
            if not validos:
                return ["  Sin respuestas registradas."]
            return self._analizar_escala(validos, total)
        validos = [v for v in valores if v is not None]
        if not validos:
            return ["  Sin respuestas registradas."]
        return ["  * {}".format(v) for v in validos]

    def _generar_barras(self, conteos, total):
        return generar_barras(conteos, total)

    def _resumen_estadistico(self, valores):
        # Media, mediana y moda para los exportadores (Adapter), sin importar la estrategia elegida
        resumen = EstrategiaEstadistica().calcular(valores, len(valores))
        resumen.pop("tipo")
        return resumen

    def _analizar_escala(self, valores, total):
        # Strategy: el reporte no calcula nada por su cuenta, delega en la estrategia actual
        return self._estrategia.analizar(valores, total)


class ReporteGeneral(ReporteAnalitico):
    # Reporte estándar que adapta el cálculo según el tipo de pregunta

    titulo = "Reporte de resultados"
