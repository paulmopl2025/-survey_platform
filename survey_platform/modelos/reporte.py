from abc import ABC

from patrones.analisis_strategy import EstrategiaEstadistica


class ReporteAnalitico(ABC):
    # Clase base y contexto del patron Strategy para generar analisis de resultados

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

        lineas.extend(self._estrategia.formatear(encuesta, respuestas))
        return "\n".join(lineas)

    def construir_datos(self, encuesta, respuestas):
        # Construye datos para la interfaz y mantiene compatibilidad con los exportadores Adapter
        total = len(respuestas)
        base_estadistica = EstrategiaEstadistica().calcular(encuesta, respuestas)
        resultado_activo = (
            base_estadistica
            if isinstance(self._estrategia, EstrategiaEstadistica)
            else self._estrategia.calcular(encuesta, respuestas)
        )
        return {
            "encuesta_id": encuesta.id,
            "titulo": encuesta.titulo,
            "reporte": self.titulo,
            "estrategia": self._estrategia.clave,
            "estrategia_nombre": self._estrategia.nombre,
            "total_participantes": total,
            "preguntas": base_estadistica["preguntas"],
            "resultado_estrategia": resultado_activo,
        }


class ReporteGeneral(ReporteAnalitico):
    # Reporte estandar de resultados de una encuesta

    titulo = "Reporte de resultados"
