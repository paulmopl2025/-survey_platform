from abc import ABC, abstractmethod

ESTADO_BORRADOR = "Borrador"
ESTADO_PUBLICADA = "Publicada"
ESTADO_CERRADA = "Cerrada"


class EstadoEncuesta(ABC):
    # Patron State interfaz base para controlar el comportamiento segun la etapa de la encuesta

    nombre = ""
    permite_modificar = False
    permite_responder = False
    permite_analizar = False
    permite_duplicar_externo = False

    @abstractmethod
    def verificar_edicion(self, accion="modificar"):
        pass

    @abstractmethod
    def publicar(self, encuesta, generador_token):
        pass

    @abstractmethod
    def verificar_respuesta(self, encuesta):
        pass

    @abstractmethod
    def cerrar(self, encuesta):
        pass

    @abstractmethod
    def reabrir(self, encuesta):
        pass


class EstadoBorrador(EstadoEncuesta):
    # Estado inicial: permite editar estructura y publicar la encuesta

    nombre = ESTADO_BORRADOR
    permite_modificar = True

    def verificar_edicion(self, accion="modificar"):
        return True

    def publicar(self, encuesta, generador_token):
        if not encuesta.titulo.strip():
            raise ValueError("No se puede publicar una encuesta sin título.")
        if not encuesta.preguntas:
            raise ValueError("No se puede publicar: agrega al menos una pregunta.")
        encuesta.validar_estructura()
        encuesta.token = generador_token.generar_token()
        encuesta.cambiar_estado(EstadoPublicada())
        return encuesta.token

    def verificar_respuesta(self, encuesta):
        raise ValueError("La encuesta no está publicada.")

    def cerrar(self, encuesta):
        raise ValueError("No se puede cerrar una encuesta que aún está en Borrador.")

    def reabrir(self, encuesta):
        raise ValueError("La encuesta está en Borrador; publícala primero.")


class EstadoPublicada(EstadoEncuesta):
    # Estado activo: bloquea ediciones, acepta respuestas y permite cerrar o analizar

    nombre = ESTADO_PUBLICADA
    permite_responder = True
    permite_analizar = True
    permite_duplicar_externo = True

    def verificar_edicion(self, accion="modificar"):
        raise ValueError("Solo se puede {} una encuesta en Borrador.".format(accion))

    def publicar(self, encuesta, generador_token):
        raise ValueError("La encuesta ya está publicada.")

    def verificar_respuesta(self, encuesta):
        return True

    def cerrar(self, encuesta):
        encuesta.cambiar_estado(EstadoCerrada())

    def reabrir(self, encuesta):
        raise ValueError("La encuesta ya está publicada y abierta.")


class EstadoCerrada(EstadoEncuesta):
    # Estado cerrado: detiene nuevas respuestas pero conserva analisis y permite reabrir

    nombre = ESTADO_CERRADA
    permite_analizar = True
    permite_duplicar_externo = True

    def verificar_edicion(self, accion="modificar"):
        raise ValueError("La encuesta está cerrada y no se puede {}.".format(accion))

    def publicar(self, encuesta, generador_token):
        raise ValueError("La encuesta está cerrada; reábrela para recibir respuestas nuevamente.")

    def verificar_respuesta(self, encuesta):
        raise ValueError("Esta encuesta ya fue cerrada y no recibe más respuestas.")

    def cerrar(self, encuesta):
        raise ValueError("La encuesta ya está cerrada.")

    def reabrir(self, encuesta):
        encuesta.cambiar_estado(EstadoPublicada())
