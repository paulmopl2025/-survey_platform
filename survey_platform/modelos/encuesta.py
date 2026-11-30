import copy
import uuid

from patrones.encuesta_state import (
    ESTADO_BORRADOR,
    ESTADO_CERRADA,
    ESTADO_PUBLICADA,
    EstadoBorrador,
)
from patrones.seccion_composite import Seccion

PRIVACIDAD_ELIGE = "participante_elige"
PRIVACIDAD_NOMBRE = "nombre_obligatorio"


class Encuesta:
    # Representa una encuesta dentro de la plataforma e implementa Prototype y contexto State

    def __init__(self):
        self.id = uuid.uuid4().hex[:8]
        self.titulo = ""
        self.descripcion = ""
        self.privacidad = PRIVACIDAD_ELIGE
        self._estado = EstadoBorrador()
        self.creador = "Admin"
        self.elementos = []
        self.token = None
        self.reporte = None

    @property
    def estado_actual(self):
        return self._estado

    @property
    def estado(self):
        return self._estado.nombre

    def cambiar_estado(self, nuevo_estado):
        # Patron State actualiza el objeto de estado actual de la encuesta
        self._estado = nuevo_estado

    @property
    def preguntas(self):
        # Obtiene la lista plana de todas las preguntas hoja en orden de recorrido
        lista = []
        for elemento in self.elementos:
            lista.extend(elemento.obtener_preguntas())
        return lista

    @property
    def secciones(self):
        # Lista todas las secciones y subsecciones registradas en la encuesta
        return [s for s, _ in self.obtener_secciones_con_nivel()]

    def obtener_secciones_con_nivel(self):
        # Recorre el arbol de secciones junto con su nivel de anidacion
        resultado = []
        for elemento in self.elementos:
            if isinstance(elemento, Seccion):
                resultado.extend(elemento.obtener_secciones(0))
        return resultado

    def _contiene_seccion(self, seccion):
        return any(s is seccion for s in self.secciones)

    def agregar_seccion(self, seccion, padre=None):
        # Incorpora una seccion principal o subseccion dentro del arbol Composite
        self._estado.verificar_edicion("agregar secciones a")
        if not isinstance(seccion, Seccion):
            raise TypeError("Debe proporcionar una Seccion valida.")
        if padre is not None:
            if not self._contiene_seccion(padre):
                raise ValueError("La sección padre no pertenece a esta encuesta.")
            padre.agregar(seccion)
        else:
            self.elementos.append(seccion)

    def agregar_pregunta(self, pregunta, seccion=None):
        self._estado.verificar_edicion("agregar preguntas a")
        if seccion is not None:
            if not self._contiene_seccion(seccion):
                raise ValueError("La sección no pertenece a esta encuesta.")
            seccion.agregar(pregunta)
        else:
            self.elementos.append(pregunta)

    def renombrar(self, nuevo_titulo):
        # Cambia el titulo de una encuesta mientras el estado actual lo permita
        self._estado.verificar_edicion("cambiar el nombre de")
        if not nuevo_titulo or not nuevo_titulo.strip():
            raise ValueError("La encuesta necesita un título.")
        self.titulo = nuevo_titulo.strip()

    def _operar_pregunta_en(self, elementos, indice_objetivo, contador, nueva_pregunta=None, eliminar=False):
        for pos, elemento in enumerate(elementos):
            if isinstance(elemento, Seccion):
                if self._operar_pregunta_en(
                    elemento.elementos, indice_objetivo, contador, nueva_pregunta, eliminar
                ):
                    return True
            else:
                if contador[0] == indice_objetivo:
                    if eliminar:
                        elementos.pop(pos)
                    else:
                        elementos[pos] = nueva_pregunta
                    return True
                contador[0] += 1
        return False

    def modificar_pregunta(self, indice, nueva_pregunta):
        # Reemplaza una pregunta existente conservando su posicion en el arbol
        self._estado.verificar_edicion("modificar preguntas en")
        if not self._operar_pregunta_en(self.elementos, indice, [0], nueva_pregunta=nueva_pregunta):
            raise ValueError("No se encontró la pregunta indicada.")

    def eliminar_pregunta(self, indice):
        # Elimina una pregunta existente de la encuesta o de su seccion
        self._estado.verificar_edicion("eliminar preguntas en")
        if not self._operar_pregunta_en(self.elementos, indice, [0], eliminar=True):
            raise ValueError("No se encontró la pregunta indicada.")

    def publicar(self, generador_token):
        return self._estado.publicar(self, generador_token)

    def verificar_puede_responder(self):
        return self._estado.verificar_respuesta(self)

    def cerrar(self):
        self._estado.cerrar(self)

    def reabrir(self):
        self._estado.reabrir(self)

    def contar_preguntas(self):
        return sum(elemento.contar() for elemento in self.elementos)

    def mostrar_estructura(self):
        return "\n".join(elemento.mostrar() for elemento in self.elementos)

    def validar_estructura(self):
        # Valida recursivamente todas las secciones y preguntas antes de publicar
        for elemento in self.elementos:
            elemento.validar()
        return True

    def clone(self):
        # Patrón Prototype (RF-04): crea una copia profunda e independiente
        copia = copy.deepcopy(self)
        copia.id = uuid.uuid4().hex[:8]
        copia.titulo = f"{self.titulo} (copia)"
        copia.cambiar_estado(EstadoBorrador())
        copia.token = None
        return copia
