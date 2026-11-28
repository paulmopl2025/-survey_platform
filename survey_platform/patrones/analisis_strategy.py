import statistics
from abc import ABC, abstractmethod
from collections import Counter

from modelos.pregunta import PreguntaEscala


def generar_barras(conteos, total):
    # Dibuja barras de texto (#) con cantidad y porcentaje para cada etiqueta
    ancho = max(len(etiqueta) for etiqueta, _ in conteos)
    lineas = []
    for etiqueta, cantidad in conteos:
        porcentaje = cantidad * 100.0 / total
        barra = "#" * int(round(porcentaje / 5))
        lineas.append("  {:<{w}} | {:<20} {} ({:.1f}%)".format(
            etiqueta, barra, cantidad, porcentaje, w=ancho))
    return lineas


class EstrategiaAnalisis(ABC):
    # Patron Strategy: interfaz comun para los algoritmos de analisis de preguntas de escala (RF-07).
    # El reporte no sabe como se calcula el resultado, solo delega en la estrategia elegida.

    clave = ""
    nombre = ""

    @abstractmethod
    def calcular(self, valores, total):
        # Devuelve un diccionario con el resultado (lo usa la interfaz grafica)
        pass

    @abstractmethod
    def formatear(self, resultado):
        # Convierte el resultado en lineas de texto (lo usa la consola)
        pass

    def analizar(self, valores, total):
        return self.formatear(self.calcular(valores, total))


class EstrategiaEstadistica(EstrategiaAnalisis):
    # Estrategia concreta: resumen con media, mediana y moda

    clave = "estadistica"
    nombre = "Resumen estadístico (Media, Mediana, Moda)"

    def calcular(self, valores, total):
        conteo = Counter(valores)
        mayor = max(conteo.values())
        return {
            "tipo": self.clave,
            "media": round(statistics.mean(valores), 2),
            "mediana": statistics.median(valores),
            "moda": sorted(v for v, c in conteo.items() if c == mayor),
        }

    def formatear(self, resultado):
        return [
            "  Media:   {:g}".format(resultado["media"]),
            "  Mediana: {:g}".format(resultado["mediana"]),
            "  Moda:    {}".format(", ".join(str(m) for m in resultado["moda"])),
        ]


class EstrategiaDistribucion(EstrategiaAnalisis):
    # Estrategia concreta: frecuencia de cada puntuacion de la escala (1 a 5)

    clave = "distribucion"
    nombre = "Distribución por puntuación (1 a 5)"

    def calcular(self, valores, total):
        conteo = Counter(valores)
        return {
            "tipo": self.clave,
            "frecuencias": [
                {
                    "valor": n,
                    "cantidad": conteo.get(n, 0),
                    "porcentaje": round(conteo.get(n, 0) * 100.0 / total, 1),
                }
                for n in range(PreguntaEscala.MINIMO, PreguntaEscala.MAXIMO + 1)
            ],
            "total": total,
        }

    def formatear(self, resultado):
        conteos = [(str(f["valor"]), f["cantidad"]) for f in resultado["frecuencias"]]
        return generar_barras(conteos, resultado["total"])


# Catalogo de estrategias disponibles; para agregar una nueva solo se crea la clase y se registra aqui
ESTRATEGIAS_ANALISIS = {
    EstrategiaEstadistica.clave: EstrategiaEstadistica,
    EstrategiaDistribucion.clave: EstrategiaDistribucion,
}
