import os
import sys

RUTA_BASE = os.path.dirname(os.path.abspath(__file__))
if RUTA_BASE not in sys.path:
    sys.path.insert(0, RUTA_BASE)

from modelos.encuesta import (
    ESTADO_BORRADOR,
    ESTADO_PUBLICADA,
    PRIVACIDAD_ELIGE,
    PRIVACIDAD_NOMBRE,
)
from modelos.reporte import ReporteGeneral
from patrones.analisis_strategy import ESTRATEGIAS_ANALISIS, EstrategiaEstadistica
from patrones.encuesta_builder import EncuestaBuilder
from patrones.encuesta_proxy import EncuestaProxy
from patrones.exportador_adapter import ExportadorCSV, ExportadorJSON
from patrones.pregunta_creator import (
    CreadorEscala,
    CreadorOpcionMultiple,
    CreadorSeleccionUnica,
    CreadorTextoLibre,
)
from patrones.pregunta_decorator import (
    ConAyuda,
    ConValidacion,
    Obligatoria,
    PreguntaDecorator,
)
from patrones.seccion_composite import Seccion
from servicios.plataforma import Plataforma


class ApiEncuestas:
    # Puente entre la interfaz grafica pywebview y la logica de Survey Platform

    def __init__(self, plataforma=None):
        self._plataforma = plataforma or Plataforma()
        self._usuario_actual = "Admin"
        self._historial = []
        self._creadores = {
            "seleccion_unica": CreadorSeleccionUnica(),
            "opcion_multiple": CreadorOpcionMultiple(),
            "escala": CreadorEscala(),
            "texto_libre": CreadorTextoLibre(),
        }
        self._exportadores = {
            "csv": ("CSV", ExportadorCSV),
            "json": ("JSON", ExportadorJSON),
        }

    def _registrar_evento(self, patron, mensaje, tipo="info"):
        self._historial.insert(0, {
            "patron": patron,
            "mensaje": mensaje,
            "tipo": tipo,
        })
        if len(self._historial) > 35:
            self._historial = self._historial[:35]

    def _buscar_encuesta(self, encuesta_id):
        for encuesta in self._plataforma.encuestas:
            if encuesta.id == encuesta_id:
                return encuesta
        return None

    def _obtener_proxy(self, encuesta, registrar_exito=True):
        proxy = EncuestaProxy(encuesta, self._plataforma, self._usuario_actual)
        if registrar_exito and proxy.tiene_acceso():
            self._registrar_evento(
                "Proxy",
                "Acceso permitido: '{}' es el creador de '{}'.".format(
                    proxy.usuario, encuesta.titulo
                ),
                "ok",
            )
        return proxy

    def _clave_tipo_pregunta(self, etiqueta_tipo):
        if etiqueta_tipo == "Selección única":
            return "seleccion_unica"
        if etiqueta_tipo == "Opción múltiple":
            return "opcion_multiple"
        if etiqueta_tipo.startswith("Escala"):
            return "escala"
        return "texto_libre"

    def _extraer_decoradores(self, pregunta):
        ayuda = None
        min_caracteres = None
        min_opciones = None
        actual = pregunta
        while isinstance(actual, PreguntaDecorator):
            if isinstance(actual, ConAyuda) and ayuda is None:
                ayuda = actual.ayuda
            elif isinstance(actual, ConValidacion):
                if actual.min_caracteres is not None and min_caracteres is None:
                    min_caracteres = actual.min_caracteres
                if actual.min_opciones is not None and min_opciones is None:
                    min_opciones = actual.min_opciones
            actual = actual._pregunta
        return ayuda, min_caracteres, min_opciones

    def _serializar_elementos(self, elementos, contador_pregunta):
        nodos = []
        for elemento in elementos:
            if isinstance(elemento, Seccion):
                hijos = self._serializar_elementos(elemento.elementos, contador_pregunta)
                nodos.append({
                    "clase": "seccion",
                    "titulo": elemento.titulo,
                    "directas": elemento.contar_directas(),
                    "total": elemento.contar(),
                    "elementos": hijos,
                })
            else:
                indice = contador_pregunta[0]
                contador_pregunta[0] += 1
                base = getattr(elemento, "pregunta_base", elemento)
                ayuda, min_caracteres, min_opciones = self._extraer_decoradores(elemento)
                nodos.append({
                    "clase": "pregunta",
                    "indice": indice,
                    "numero": indice + 1,
                    "tipo": elemento.tipo,
                    "tipo_clave": self._clave_tipo_pregunta(elemento.tipo),
                    "enunciado": elemento.enunciado,
                    "opciones": list(getattr(base, "opciones", [])),
                    "es_obligatoria": bool(getattr(elemento, "es_obligatoria", False)),
                    "ayuda": ayuda,
                    "min_caracteres": min_caracteres,
                    "min_opciones": min_opciones,
                    "descripcion": elemento.describir(),
                })
        return nodos

    def _serializar_encuesta(self, encuesta, incluir_privado=None):
        es_creador = encuesta.creador == self._usuario_actual
        mostrar_contenido = es_creador if incluir_privado is None else bool(incluir_privado)

        secciones = []
        if mostrar_contenido:
            for idx, (seccion, nivel) in enumerate(encuesta.obtener_secciones_con_nivel()):
                secciones.append({
                    "indice": idx,
                    "titulo": seccion.titulo,
                    "nivel": nivel,
                    "directas": seccion.contar_directas(),
                    "total": seccion.contar(),
                })

        etiqueta_privacidad = (
            "Nombre obligatorio"
            if encuesta.privacidad == PRIVACIDAD_NOMBRE
            else "El participante elige"
        )
        puede_duplicar = es_creador or encuesta.estado_actual.permite_duplicar_externo

        return {
            "id": encuesta.id,
            "titulo": encuesta.titulo,
            "descripcion": encuesta.descripcion if mostrar_contenido else "",
            "privacidad": encuesta.privacidad,
            "privacidad_etiqueta": etiqueta_privacidad,
            "estado": encuesta.estado,
            "permite_analizar": encuesta.estado_actual.permite_analizar,
            "permite_responder": encuesta.estado_actual.permite_responder,
            "creador": encuesta.creador,
            "token": encuesta.token if (es_creador or encuesta.estado_actual.permite_responder) else None,
            "total_preguntas": encuesta.contar_preguntas(),
            "total_secciones": len(encuesta.secciones),
            "total_respuestas": len(self._plataforma.respuestas_de(encuesta)),
            "es_creador": es_creador,
            "puede_duplicar": puede_duplicar,
            "secciones": secciones,
            "arbol": self._serializar_elementos(encuesta.elementos, [0]) if mostrar_contenido else [],
        }

    def _construir_pregunta_decorada(
        self,
        tipo_clave,
        enunciado,
        opciones=None,
        obligatoria=False,
        ayuda="",
        min_caracteres=None,
        min_opciones=None,
    ):
        if tipo_clave not in self._creadores:
            raise ValueError("Tipo de pregunta no válido.")

        creador = self._creadores[tipo_clave]
        if tipo_clave in ("seleccion_unica", "opcion_multiple"):
            lista_opciones = [o.strip() for o in (opciones or []) if o and o.strip()]
            pregunta = creador.crear_pregunta(enunciado or "", lista_opciones)
        else:
            pregunta = creador.crear_pregunta(enunciado or "")

        decoradores_usados = []
        if obligatoria:
            pregunta = Obligatoria(pregunta)
            decoradores_usados.append("Obligatoria")

        ayuda_limpia = (ayuda or "").strip()
        if ayuda_limpia:
            pregunta = ConAyuda(pregunta, ayuda_limpia)
            decoradores_usados.append("ConAyuda")

        if tipo_clave == "texto_libre" and min_caracteres not in (None, ""):
            valor_min = int(min_caracteres)
            pregunta = ConValidacion(pregunta, min_caracteres=valor_min)
            decoradores_usados.append("ConValidacion")
        elif tipo_clave == "opcion_multiple" and min_opciones not in (None, ""):
            valor_min = int(min_opciones)
            total_opciones = len(pregunta.pregunta_base.opciones)
            if valor_min > total_opciones:
                raise ValueError(
                    "El mínimo no puede superar el total de opciones ({}).".format(
                        total_opciones
                    )
                )
            pregunta = ConValidacion(pregunta, min_opciones=valor_min)
            decoradores_usados.append("ConValidacion")

        return pregunta, creador, decoradores_usados

    def _estado_actual(self):
        return {
            "usuario_actual": self._usuario_actual,
            "encuestas": [
                self._serializar_encuesta(encuesta)
                for encuesta in self._plataforma.encuestas
            ],
            "historial": list(self._historial),
        }

    def obtener_estado(self):
        return self._estado_actual()

    def cambiar_usuario(self, nombre):
        limpio = (nombre or "").strip()
        if not limpio:
            return {
                "ok": False,
                "mensaje": "Escribe un nombre de usuario válido.",
                "estado": self._estado_actual(),
            }
        self._usuario_actual = limpio
        self._registrar_evento(
            "Sesión",
            "Usuario activo cambiado a '{}'.".format(self._usuario_actual),
            "info",
        )
        return {
            "ok": True,
            "mensaje": "Ahora estás usando la plataforma como '{}'.".format(self._usuario_actual),
            "estado": self._estado_actual(),
        }

    def inspeccionar_encuesta(self, encuesta_id):
        encuesta = self._buscar_encuesta(encuesta_id)
        if encuesta is None:
            return {
                "ok": False,
                "mensaje": "No se encontró la encuesta seleccionada.",
                "estado": self._estado_actual(),
            }
        proxy = self._obtener_proxy(encuesta, registrar_exito=False)
        try:
            proxy.verificar_acceso("ver el contenido de")
        except PermissionError as error:
            self._registrar_evento("Proxy", "Acceso denegado: {}".format(error), "error")
            return {
                "ok": False,
                "bloqueado_proxy": True,
                "mensaje": "[Proxy] Acceso denegado: {}".format(error),
                "estado": self._estado_actual(),
            }
        self._registrar_evento(
            "Proxy",
            "Acceso permitido: '{}' abrió '{}'.".format(proxy.usuario, encuesta.titulo),
            "ok",
        )
        return {
            "ok": True,
            "estado": self._estado_actual(),
        }

    def crear_encuesta(self, titulo, descripcion, privacidad):
        try:
            builder = EncuestaBuilder(creador=self._usuario_actual)
            builder.set_titulo(titulo or "")
            builder.set_descripcion(descripcion or "")
            codigo_priv = (
                PRIVACIDAD_NOMBRE
                if privacidad == PRIVACIDAD_NOMBRE
                else PRIVACIDAD_ELIGE
            )
            builder.set_privacidad(codigo_priv)
            encuesta = self._plataforma.registrar(builder.build())
        except ValueError as error:
            return {
                "ok": False,
                "mensaje": str(error),
                "estado": self._estado_actual(),
            }

        mensaje = "Encuesta '{}' creada paso a paso. ID: {} | Creador: {}".format(
            encuesta.titulo, encuesta.id, encuesta.creador
        )
        self._registrar_evento("Builder", mensaje, "ok")
        return {
            "ok": True,
            "mensaje": "[Builder] {}".format(mensaje),
            "encuesta_id": encuesta.id,
            "estado": self._estado_actual(),
        }

    def renombrar_encuesta(self, encuesta_id, nuevo_titulo):
        encuesta = self._buscar_encuesta(encuesta_id)
        if encuesta is None:
            return {
                "ok": False,
                "mensaje": "No se encontró la encuesta seleccionada.",
                "estado": self._estado_actual(),
            }
        proxy = self._obtener_proxy(encuesta)
        anterior = encuesta.titulo
        try:
            proxy.renombrar(nuevo_titulo or "")
        except PermissionError as error:
            self._registrar_evento("Proxy", "Acceso denegado: {}".format(error), "error")
            return {
                "ok": False,
                "mensaje": "[Proxy] Acceso denegado: {}".format(error),
                "estado": self._estado_actual(),
            }
        except ValueError as error:
            return {
                "ok": False,
                "mensaje": str(error),
                "estado": self._estado_actual(),
            }
        mensaje = "Encuesta '{}' renombrada a '{}'.".format(anterior, encuesta.titulo)
        self._registrar_evento("Encuesta", mensaje, "ok")
        return {
            "ok": True,
            "mensaje": mensaje,
            "estado": self._estado_actual(),
        }

    def crear_seccion(self, encuesta_id, titulo, padre_indice=None):
        encuesta = self._buscar_encuesta(encuesta_id)
        if encuesta is None:
            return {
                "ok": False,
                "mensaje": "No se encontró la encuesta seleccionada.",
                "estado": self._estado_actual(),
            }

        proxy = self._obtener_proxy(encuesta)
        padre = None
        if padre_indice is not None and str(padre_indice).strip() != "":
            secciones = encuesta.secciones
            idx = int(padre_indice)
            if 0 <= idx < len(secciones):
                padre = secciones[idx]

        try:
            seccion = Seccion(titulo or "")
            proxy.agregar_seccion(seccion, padre)
        except PermissionError as error:
            self._registrar_evento("Proxy", "Acceso denegado: {}".format(error), "error")
            return {
                "ok": False,
                "mensaje": "[Proxy] Acceso denegado: {}".format(error),
                "estado": self._estado_actual(),
            }
        except (ValueError, TypeError) as error:
            return {
                "ok": False,
                "mensaje": str(error),
                "estado": self._estado_actual(),
            }

        nuevo_indice = None
        for idx, item in enumerate(encuesta.secciones):
            if item is seccion:
                nuevo_indice = idx
                break

        if padre is not None:
            mensaje = "Subsección '{}' agregada dentro de '{}'.".format(
                seccion.titulo, padre.titulo
            )
        else:
            mensaje = "Sección '{}' agregada como sección principal.".format(seccion.titulo)
        self._registrar_evento("Composite", mensaje, "ok")
        return {
            "ok": True,
            "mensaje": "[Composite] {}".format(mensaje),
            "seccion_indice": nuevo_indice,
            "estado": self._estado_actual(),
        }

    def agregar_pregunta(
        self,
        encuesta_id,
        tipo_clave,
        enunciado,
        opciones=None,
        seccion_indice=None,
        obligatoria=False,
        ayuda="",
        min_caracteres=None,
        min_opciones=None,
    ):
        encuesta = self._buscar_encuesta(encuesta_id)
        if encuesta is None:
            return {
                "ok": False,
                "mensaje": "No se encontró la encuesta seleccionada.",
                "estado": self._estado_actual(),
            }

        proxy = self._obtener_proxy(encuesta)
        try:
            proxy.verificar_acceso("modificar")
            pregunta, creador, decoradores_usados = self._construir_pregunta_decorada(
                tipo_clave,
                enunciado,
                opciones,
                obligatoria,
                ayuda,
                min_caracteres,
                min_opciones,
            )
            seccion = None
            if seccion_indice is not None and str(seccion_indice).strip() != "":
                secciones = encuesta.secciones
                idx = int(seccion_indice)
                if 0 <= idx < len(secciones):
                    seccion = secciones[idx]
            proxy.agregar_pregunta(pregunta, seccion)
        except PermissionError as error:
            self._registrar_evento("Proxy", "Acceso denegado: {}".format(error), "error")
            return {
                "ok": False,
                "mensaje": "[Proxy] Acceso denegado: {}".format(error),
                "estado": self._estado_actual(),
            }
        except ValueError as error:
            return {
                "ok": False,
                "mensaje": str(error),
                "estado": self._estado_actual(),
            }

        self._registrar_evento(
            "Factory Method",
            "{} creó pregunta de tipo {}.".format(type(creador).__name__, pregunta.tipo),
            "ok",
        )
        if decoradores_usados:
            self._registrar_evento(
                "Decorator",
                "Pregunta envuelta con: {}.".format(", ".join(decoradores_usados)),
                "ok",
            )
        if seccion is not None:
            self._registrar_evento(
                "Composite",
                "Pregunta agregada a la sección '{}'.".format(seccion.titulo),
                "ok",
            )

        resumen = "[Factory Method] Pregunta agregada a '{}'.".format(encuesta.titulo)
        if decoradores_usados:
            resumen += " [Decorator: {}]".format(", ".join(decoradores_usados))
        return {
            "ok": True,
            "mensaje": resumen,
            "estado": self._estado_actual(),
        }

    def modificar_pregunta(
        self,
        encuesta_id,
        pregunta_indice,
        tipo_clave,
        enunciado,
        opciones=None,
        obligatoria=False,
        ayuda="",
        min_caracteres=None,
        min_opciones=None,
    ):
        encuesta = self._buscar_encuesta(encuesta_id)
        if encuesta is None:
            return {
                "ok": False,
                "mensaje": "No se encontró la encuesta seleccionada.",
                "estado": self._estado_actual(),
            }
        proxy = self._obtener_proxy(encuesta)
        try:
            proxy.verificar_acceso("modificar")
            nueva_pregunta, creador, decoradores_usados = self._construir_pregunta_decorada(
                tipo_clave,
                enunciado,
                opciones,
                obligatoria,
                ayuda,
                min_caracteres,
                min_opciones,
            )
            proxy.modificar_pregunta(int(pregunta_indice), nueva_pregunta)
        except PermissionError as error:
            self._registrar_evento("Proxy", "Acceso denegado: {}".format(error), "error")
            return {
                "ok": False,
                "mensaje": "[Proxy] Acceso denegado: {}".format(error),
                "estado": self._estado_actual(),
            }
        except ValueError as error:
            return {
                "ok": False,
                "mensaje": str(error),
                "estado": self._estado_actual(),
            }

        self._registrar_evento(
            "Factory Method",
            "{} actualizó la pregunta P{} ({}).".format(
                type(creador).__name__, int(pregunta_indice) + 1, nueva_pregunta.tipo
            ),
            "ok",
        )
        if decoradores_usados:
            self._registrar_evento(
                "Decorator",
                "P{} envuelta con: {}.".format(
                    int(pregunta_indice) + 1, ", ".join(decoradores_usados)
                ),
                "ok",
            )
        return {
            "ok": True,
            "mensaje": "Pregunta P{} actualizada correctamente.".format(int(pregunta_indice) + 1),
            "estado": self._estado_actual(),
        }

    def eliminar_pregunta(self, encuesta_id, pregunta_indice):
        encuesta = self._buscar_encuesta(encuesta_id)
        if encuesta is None:
            return {
                "ok": False,
                "mensaje": "No se encontró la encuesta seleccionada.",
                "estado": self._estado_actual(),
            }
        proxy = self._obtener_proxy(encuesta)
        try:
            proxy.eliminar_pregunta(int(pregunta_indice))
        except PermissionError as error:
            self._registrar_evento("Proxy", "Acceso denegado: {}".format(error), "error")
            return {
                "ok": False,
                "mensaje": "[Proxy] Acceso denegado: {}".format(error),
                "estado": self._estado_actual(),
            }
        except ValueError as error:
            return {
                "ok": False,
                "mensaje": str(error),
                "estado": self._estado_actual(),
            }
        mensaje = "Pregunta P{} eliminada de '{}'.".format(
            int(pregunta_indice) + 1, encuesta.titulo
        )
        self._registrar_evento("Composite", mensaje, "ok")
        return {
            "ok": True,
            "mensaje": mensaje,
            "estado": self._estado_actual(),
        }

    def duplicar_encuesta(self, encuesta_id):
        original = self._buscar_encuesta(encuesta_id)
        if original is None:
            return {
                "ok": False,
                "mensaje": "No se encontró la encuesta seleccionada.",
                "estado": self._estado_actual(),
            }
        if original.estado == ESTADO_BORRADOR and original.creador != self._usuario_actual:
            proxy = self._obtener_proxy(original, registrar_exito=False)
            try:
                proxy.verificar_acceso("duplicar en borrador")
            except PermissionError as error:
                self._registrar_evento("Proxy", "Acceso denegado: {}".format(error), "error")
                return {
                    "ok": False,
                    "mensaje": "[Proxy] Acceso denegado: {}".format(error),
                    "estado": self._estado_actual(),
                }

        copia = self._plataforma.duplicar(original)
        copia.creador = self._usuario_actual
        mensaje = "Copia creada: '{}' | ID {} | Creador: {} | Estado: {}".format(
            copia.titulo, copia.id, copia.creador, copia.estado
        )
        self._registrar_evento("Prototype", mensaje, "ok")
        return {
            "ok": True,
            "mensaje": "[Prototype] {}".format(mensaje),
            "encuesta_id": copia.id,
            "estado": self._estado_actual(),
        }

    def publicar_encuesta(self, encuesta_id):
        encuesta = self._buscar_encuesta(encuesta_id)
        if encuesta is None:
            return {
                "ok": False,
                "mensaje": "No se encontró la encuesta seleccionada.",
                "estado": self._estado_actual(),
            }
        try:
            token = self._obtener_proxy(encuesta).publicar()
        except PermissionError as error:
            self._registrar_evento("Proxy", "Acceso denegado: {}".format(error), "error")
            return {
                "ok": False,
                "mensaje": "[Proxy] Acceso denegado: {}".format(error),
                "estado": self._estado_actual(),
            }
        except ValueError as error:
            return {
                "ok": False,
                "mensaje": str(error),
                "estado": self._estado_actual(),
            }

        mensaje = "Encuesta '{}' publicada. Token único: {}".format(encuesta.titulo, token)
        self._registrar_evento(
            "State",
            "Transición en '{}': EstadoBorrador -> EstadoPublicada.".format(encuesta.titulo),
            "ok",
        )
        self._registrar_evento("Singleton", mensaje, "ok")
        return {
            "ok": True,
            "mensaje": "[State + Singleton] {}".format(mensaje),
            "token": token,
            "estado": self._estado_actual(),
        }

    def cerrar_encuesta(self, encuesta_id):
        encuesta = self._buscar_encuesta(encuesta_id)
        if encuesta is None:
            return {
                "ok": False,
                "mensaje": "No se encontró la encuesta seleccionada.",
                "estado": self._estado_actual(),
            }
        try:
            self._obtener_proxy(encuesta).cerrar()
        except PermissionError as error:
            self._registrar_evento("Proxy", "Acceso denegado: {}".format(error), "error")
            return {
                "ok": False,
                "mensaje": "[Proxy] Acceso denegado: {}".format(error),
                "estado": self._estado_actual(),
            }
        except ValueError as error:
            return {
                "ok": False,
                "mensaje": "[State] {}".format(error),
                "estado": self._estado_actual(),
            }

        mensaje = "Transición en '{}': EstadoPublicada -> EstadoCerrada.".format(encuesta.titulo)
        self._registrar_evento("State", mensaje, "ok")
        return {
            "ok": True,
            "mensaje": "[State] Encuesta '{}' cerrada. Ya no recibe más respuestas.".format(encuesta.titulo),
            "estado": self._estado_actual(),
        }

    def reabrir_encuesta(self, encuesta_id):
        encuesta = self._buscar_encuesta(encuesta_id)
        if encuesta is None:
            return {
                "ok": False,
                "mensaje": "No se encontró la encuesta seleccionada.",
                "estado": self._estado_actual(),
            }
        try:
            self._obtener_proxy(encuesta).reabrir()
        except PermissionError as error:
            self._registrar_evento("Proxy", "Acceso denegado: {}".format(error), "error")
            return {
                "ok": False,
                "mensaje": "[Proxy] Acceso denegado: {}".format(error),
                "estado": self._estado_actual(),
            }
        except ValueError as error:
            return {
                "ok": False,
                "mensaje": "[State] {}".format(error),
                "estado": self._estado_actual(),
            }

        mensaje = "Transición en '{}': EstadoCerrada -> EstadoPublicada.".format(encuesta.titulo)
        self._registrar_evento("State", mensaje, "ok")
        return {
            "ok": True,
            "mensaje": "[State] Encuesta '{}' reabierta. Vuelve a recibir respuestas con su token.".format(encuesta.titulo),
            "estado": self._estado_actual(),
        }

    def buscar_por_token(self, token):
        encuesta = self._plataforma.buscar_por_token(token or "")
        if encuesta is None:
            return {
                "ok": False,
                "mensaje": "No existe una encuesta publicada con ese token.",
            }
        try:
            encuesta.verificar_puede_responder()
        except ValueError as error:
            self._registrar_evento(
                "State",
                "{} bloqueó responder '{}': {}".format(
                    type(encuesta.estado_actual).__name__, encuesta.titulo, error
                ),
                "error",
            )
            return {
                "ok": False,
                "mensaje": "[State] {}".format(error),
                "estado": self._estado_actual(),
            }
        return {
            "ok": True,
            "encuesta": self._serializar_encuesta(encuesta, incluir_privado=True),
        }

    def enviar_respuesta(self, token, entradas, nombre="", anonimo=False):
        encuesta = self._plataforma.buscar_por_token(token or "")
        if encuesta is None:
            return {
                "ok": False,
                "mensaje": "No existe una encuesta publicada con ese token.",
                "estado": self._estado_actual(),
            }
        try:
            encuesta.verificar_puede_responder()
        except ValueError as error:
            self._registrar_evento("State", str(error), "error")
            return {
                "ok": False,
                "mensaje": "[State] {}".format(error),
                "estado": self._estado_actual(),
            }

        preguntas = encuesta.preguntas
        if not isinstance(entradas, list) or len(entradas) != len(preguntas):
            return {
                "ok": False,
                "mensaje": "Faltan respuestas por completar.",
                "estado": self._estado_actual(),
            }

        valores = []
        for idx, (pregunta, entrada) in enumerate(zip(preguntas, entradas)):
            texto_entrada = "" if entrada is None else str(entrada)
            try:
                valores.append(pregunta.validar_respuesta(texto_entrada))
            except ValueError as error:
                return {
                    "ok": False,
                    "mensaje": "P{}: {}".format(idx + 1, error),
                    "indice_error": idx,
                    "estado": self._estado_actual(),
                }

        try:
            self._plataforma.responder(encuesta, valores, nombre, bool(anonimo))
        except ValueError as error:
            return {
                "ok": False,
                "mensaje": str(error),
                "estado": self._estado_actual(),
            }

        mensaje = "Respuesta registrada en '{}'.".format(encuesta.titulo)
        self._registrar_evento("Respuesta", mensaje, "ok")
        return {
            "ok": True,
            "mensaje": "Respuesta registrada. ¡Gracias por participar!",
            "estado": self._estado_actual(),
        }

    def analizar_encuesta(self, encuesta_id, estrategia="estadistica"):
        encuesta = self._buscar_encuesta(encuesta_id)
        if encuesta is None:
            return {
                "ok": False,
                "mensaje": "No se encontró la encuesta seleccionada.",
                "estado": self._estado_actual(),
            }
        # Patron Strategy: se instancia la estrategia elegida en el selector de Resultados
        clase_estrategia = ESTRATEGIAS_ANALISIS.get(estrategia, EstrategiaEstadistica)
        estrategia_obj = clase_estrategia()
        proxy = self._obtener_proxy(encuesta)
        try:
            texto_reporte = proxy.analizar(estrategia_obj)
        except PermissionError as error:
            self._registrar_evento("Proxy", "Acceso denegado: {}".format(error), "error")
            return {
                "ok": False,
                "mensaje": "[Proxy] Acceso denegado: {}".format(error),
                "estado": self._estado_actual(),
            }

        reporte = encuesta.reporte or ReporteGeneral(estrategia_obj)
        reporte.estrategia = estrategia_obj
        datos = reporte.construir_datos(encuesta, self._plataforma.respuestas_de(encuesta))
        self._registrar_evento(
            "Strategy",
            "{} aplicada sobre '{}'.".format(type(estrategia_obj).__name__, encuesta.titulo),
            "ok",
        )
        return {
            "ok": True,
            "datos": datos,
            "texto_reporte": texto_reporte,
            "estado": self._estado_actual(),
        }

    def exportar_reporte(self, encuesta_id, formato, estrategia="estadistica"):
        encuesta = self._buscar_encuesta(encuesta_id)
        if encuesta is None:
            return {
                "ok": False,
                "mensaje": "No se encontró la encuesta seleccionada.",
                "estado": self._estado_actual(),
            }
        clave = (formato or "").strip().lower()
        if clave not in self._exportadores:
            return {
                "ok": False,
                "mensaje": "Opción no válida.",
                "estado": self._estado_actual(),
            }

        clase_estrategia = ESTRATEGIAS_ANALISIS.get(estrategia, EstrategiaEstadistica)
        estrategia_obj = clase_estrategia()
        reporte = ReporteGeneral(estrategia_obj)
        nombre_formato, clase_exportador = self._exportadores[clave]
        exportador = clase_exportador(reporte)
        try:
            contenido = self._obtener_proxy(encuesta).exportar_reporte(exportador)
        except PermissionError as error:
            self._registrar_evento("Proxy", "Acceso denegado: {}".format(error), "error")
            return {
                "ok": False,
                "mensaje": "[Proxy] Acceso denegado: {}".format(error),
                "estado": self._estado_actual(),
            }

        mensaje = "{} generó la salida {} ({}).".format(
            type(exportador).__name__, nombre_formato, estrategia_obj.nombre
        )
        self._registrar_evento("Adapter", mensaje, "ok")
        return {
            "ok": True,
            "clave": clave,
            "formato": nombre_formato,
            "estrategia": estrategia_obj.clave,
            "estrategia_nombre": estrategia_obj.nombre,
            "contenido": contenido,
            "mensaje": "[Adapter] {}".format(mensaje),
            "estado": self._estado_actual(),
        }


def iniciar_interfaz():
    import webview

    api = ApiEncuestas()
    ruta_html = os.path.join(RUTA_BASE, "ui", "index.html")
    webview.create_window(
        "Aero Survey",
        url=ruta_html,
        js_api=api,
        width=1220,
        height=780,
        min_size=(960, 640),
    )
    webview.start()


if __name__ == "__main__":
    iniciar_interfaz()
