from modelos.encuesta import (
    ESTADO_BORRADOR,
    ESTADO_CERRADA,
    ESTADO_PUBLICADA,
    PRIVACIDAD_ELIGE,
    PRIVACIDAD_NOMBRE,
)
from patrones.analisis_strategy import EstrategiaEstadistica, EstrategiaPorParticipante
from patrones.encuesta_builder import EncuestaBuilder
from patrones.encuesta_proxy import EncuestaProxy
from patrones.exportador_adapter import ExportadorCSV, ExportadorJSON
from patrones.pregunta_creator import (
    CreadorEscala,
    CreadorOpcionMultiple,
    CreadorSeleccionUnica,
    CreadorTextoLibre,
)
from patrones.pregunta_decorator import ConAyuda, ConValidacion, Obligatoria
from patrones.seccion_composite import Seccion
from servicios.plataforma import Plataforma


class MenuConsola:
    # Gestiona la interfaz de usuario en consola bajo el paradigma orientado a objetos

    def __init__(self, plataforma):
        self.plataforma = plataforma
        # Usuario que está usando la consola; el Proxy lo compara con el creador de la encuesta
        self.usuario_actual = "Admin"
        self.tipos_de_pregunta = {
            "1": ("Selección única", CreadorSeleccionUnica(), True),
            "2": ("Opción múltiple", CreadorOpcionMultiple(), True),
            "3": ("Escala 1-5", CreadorEscala(), False),
            "4": ("Texto libre", CreadorTextoLibre(), False),
        }
        # Estrategias de analisis disponibles para el patron Strategy
        self.estrategias = {
            "1": EstrategiaEstadistica,
            "2": EstrategiaPorParticipante,
        }
        # Mapeo de exportadores disponibles para el patron Adapter
        self.exportadores = {
            "1": ("CSV", ExportadorCSV),
            "2": ("JSON", ExportadorJSON),
        }
        self.opciones = [
            ("Crear encuesta", self.crear_encuesta),
            ("Agregar preguntas", self.agregar_preguntas),
            ("Duplicar encuesta", self.duplicar_encuesta),
            ("Publicar encuesta", self.publicar_encuesta),
            ("Responder encuesta", self.responder_encuesta),
            ("Analizar resultados", self.analizar_resultados),
            ("Cambiar usuario", self.cambiar_usuario),
            ("Cerrar / Reabrir encuesta", self.gestionar_cierre_encuesta),
        ]

    #Ayuda para pedir datos

    def pedir_obligatorio(self, mensaje):
        while True:
            texto = input(mensaje).strip()
            if texto:
                return texto
            print("  Este dato es obligatorio.")

    def pedir_privacidad(self):
        print("Privacidad de las respuestas:")
        print("  1. El participante elige si responde anónimo o con nombre")
        print("  2. El nombre es obligatorio")
        while True:
            opcion = input("Elige (1-2): ").strip()
            if opcion == "1":
                return PRIVACIDAD_ELIGE
            if opcion == "2":
                return PRIVACIDAD_NOMBRE
            print("  Opción no válida.")

    def elegir_encuesta(self, estado=None):
        candidatas = [
            e for e in self.plataforma.encuestas if estado is None or e.estado == estado
        ]
        if not candidatas:
            detalle = " en estado {}".format(estado) if estado else ""
            print("No hay encuestas{} para esta opción.".format(detalle))
            return None
        for i, e in enumerate(candidatas, 1):
            print("  {}. {} [{}] - {} sección(es), {} pregunta(s) - creador: {}".format(
                i, e.titulo, e.estado, len(e.secciones), e.contar_preguntas(), e.creador))
        entrada = input("Elige una encuesta (Enter para cancelar): ").strip()
        if not entrada:
            return None
        if entrada.isdigit() and 1 <= int(entrada) <= len(candidatas):
            return candidatas[int(entrada) - 1]
        print("Opción no válida.")
        return None

    def obtener_proxy(self, encuesta):
        # Patrón Proxy: todas las operaciones protegidas pasan por EncuestaProxy
        proxy = EncuestaProxy(encuesta, self.plataforma, self.usuario_actual)
        if proxy.tiene_acceso():
            print("[Proxy] Acceso permitido: '{}' es el creador de la encuesta.".format(proxy.usuario))
        return proxy

    #Opciones del menú

    def crear_encuesta(self):
        builder = EncuestaBuilder(creador=self.usuario_actual)
        while True:
            try:
                builder.set_titulo(input("Título: "))
                break
            except ValueError as error:
                print("  Error: {}".format(error))
        builder.set_descripcion(input("Descripción (opcional): "))
        builder.set_privacidad(self.pedir_privacidad())
        encuesta = self.plataforma.registrar(builder.build())
        print("[Builder] Encuesta '{}' construida paso a paso. ID: {} | Estado: {}".format(
            encuesta.titulo, encuesta.id, encuesta.estado))

    def _elegir_seccion(self, encuesta, mensaje, permitir_enter=False):
        # Muestra las secciones disponibles y retorna la elegida por el usuario
        secciones = encuesta.obtener_secciones_con_nivel()
        if not secciones:
            return None
        for i, (seccion, nivel) in enumerate(secciones, 1):
            sangria = "  " * nivel
            print("  {}. {}{} ({} pregunta(s))".format(
                i, sangria, seccion.titulo, seccion.contar_directas()))
        entrada = input(mensaje).strip()
        if not entrada:
            return None if permitir_enter else False
        if entrada.isdigit() and 1 <= int(entrada) <= len(secciones):
            return secciones[int(entrada) - 1][0]
        print("  Opción no válida.")
        return False

    def _crear_seccion(self, encuesta, proxy):
        # Permite crear una seccion principal o una subseccion mediante Composite
        padre = None
        if encuesta.secciones:
            print("\nSecciones existentes (elige un número para crear una subsección dentro):")
            seleccion = self._elegir_seccion(
                encuesta,
                "¿Dentro de qué sección va? (número para subsección, o Enter para crear una nueva sección): ",
                permitir_enter=True,
            )
            if seleccion is False:
                return
            padre = seleccion
        titulo = input("Nombre de la sección: ")
        try:
            seccion = Seccion(titulo)
            proxy.agregar_seccion(seccion, padre)
        except PermissionError as error:
            print("[Proxy] Acceso denegado: {}".format(error))
            return False
        except ValueError as error:
            print("  Error: {}".format(error))
            return True
        if padre is not None:
            print("[Composite] Subsección '{}' agregada dentro de '{}'.".format(
                seccion.titulo, padre.titulo))
        else:
            print("[Composite] Sección '{}' agregada como sección principal.".format(
                seccion.titulo))
        return True

    def _aplicar_decoradores(self, pregunta):
        # Envuelve la pregunta con los decoradores configurados por el creador
        aplicados = []
        while True:
            resp = input("¿Es obligatoria? (s/n): ").strip().lower()
            if resp in ("s", "si", "sí"):
                pregunta = Obligatoria(pregunta)
                aplicados.append("Obligatoria")
                break
            if resp in ("n", "no"):
                break
            print("  Responde 's' o 'n'.")

        ayuda = input("Texto de ayuda (Enter para omitir): ").strip()
        if ayuda:
            pregunta = ConAyuda(pregunta, ayuda)
            aplicados.append("ConAyuda")

        if pregunta.tipo == "Texto libre":
            while True:
                minimo = input("Mínimo de caracteres (número o Enter para omitir): ").strip()
                if not minimo:
                    break
                if minimo.isdigit() and int(minimo) > 0:
                    pregunta = ConValidacion(pregunta, min_caracteres=int(minimo))
                    aplicados.append("ConValidacion")
                    break
                print("  Escribe un número entero mayor a 0.")
        elif pregunta.tipo == "Opción múltiple":
            total_ops = len(pregunta.opciones)
            while True:
                minimo = input("Mínimo de opciones a elegir (1-{}, Enter para omitir): ".format(total_ops)).strip()
                if not minimo:
                    break
                if minimo.isdigit() and 1 <= int(minimo) <= total_ops:
                    pregunta = ConValidacion(pregunta, min_opciones=int(minimo))
                    aplicados.append("ConValidacion")
                    break
                print("  Escribe un número entre 1 y {}.".format(total_ops))

        if aplicados:
            print("[Decorator] Comportamientos aplicados: {}.".format(", ".join(aplicados)))
        else:
            print("[Decorator] Pregunta configurada como opcional sin decoradores.")
        return pregunta

    def _agregar_preguntas_en(self, encuesta, proxy, seccion=None):
        # Solicita los datos de cada pregunta y la registra en la seccion o encuesta
        while True:
            print("\nTipo de pregunta (Enter para volver):")
            for clave, (nombre, _, _) in self.tipos_de_pregunta.items():
                print("  {}. {}".format(clave, nombre))
            clave = input("Elige: ").strip()
            if not clave:
                return True
            if clave not in self.tipos_de_pregunta:
                print("  Opción no válida.")
                continue
            nombre, creador, lleva_opciones = self.tipos_de_pregunta[clave]
            enunciado = input("Enunciado: ")
            opciones = None
            if lleva_opciones:
                opciones = input("Opciones separadas por coma (mínimo 2): ").split(",")
            try:
                pregunta = creador.crear_pregunta(enunciado, opciones)
            except ValueError as error:
                print("  Error: {}".format(error))
                continue
            print("[Factory Method] {} creó una pregunta de tipo '{}'.".format(
                type(creador).__name__, pregunta.tipo))
            pregunta = self._aplicar_decoradores(pregunta)
            try:
                proxy.agregar_pregunta(pregunta, seccion)
            except PermissionError as error:
                print("[Proxy] Acceso denegado: {}".format(error))
                return False
            except ValueError as error:
                print("  Error: {}".format(error))
                continue
            if seccion is not None:
                print("[Composite] Pregunta agregada a la sección '{}' (ahora tiene {} pregunta(s)).".format(
                    seccion.titulo, seccion.contar_directas()))
            else:
                print("  La encuesta ya tiene {} pregunta(s).".format(encuesta.contar_preguntas()))

    def agregar_preguntas(self):
        encuesta = self.elegir_encuesta(ESTADO_BORRADOR)
        if encuesta is None:
            return
        proxy = self.obtener_proxy(encuesta)
        try:
            # Se valida antes de pedir las preguntas para no hacer escribir al usuario en vano
            proxy.verificar_acceso("modificar")
        except PermissionError as error:
            print("[Proxy] Acceso denegado: {}".format(error))
            return
        while True:
            print("\nEstructura actual de '{}' ({} pregunta(s)):".format(
                encuesta.titulo, encuesta.contar_preguntas()))
            if encuesta.elementos:
                print(encuesta.mostrar_estructura())
            else:
                print("  (Sin secciones ni preguntas todavía)")
            print("\n¿Qué deseas hacer? (Enter para terminar):")
            print("  1. Crear sección")
            print("  2. Agregar pregunta a una sección")
            print("  3. Agregar pregunta sin sección")
            accion = input("Elige: ").strip()
            if not accion:
                return
            if accion == "1":
                if self._crear_seccion(encuesta, proxy) is False:
                    return
            elif accion == "2":
                if not encuesta.secciones:
                    print("  Primero crea una sección.")
                    continue
                print("\nSecciones disponibles:")
                seccion = self._elegir_seccion(
                    encuesta,
                    "Elige una sección (Enter para cancelar): ",
                    permitir_enter=True,
                )
                if seccion is False or seccion is None:
                    continue
                if self._agregar_preguntas_en(encuesta, proxy, seccion) is False:
                    return
            elif accion == "3":
                if self._agregar_preguntas_en(encuesta, proxy, None) is False:
                    return
            else:
                print("  Opción no válida.")

    def duplicar_encuesta(self):
        original = self.elegir_encuesta()
        if original is None:
            return
        if not original.estado_actual.permite_duplicar_externo and original.creador != self.usuario_actual:
            try:
                self.obtener_proxy(original).verificar_acceso("duplicar en borrador")
            except PermissionError as error:
                print("[Proxy] Acceso denegado: {}".format(error))
                return
        copia = self.plataforma.duplicar(original)
        copia.creador = self.usuario_actual
        print("[Prototype] Copia creada: '{}' | ID {} (original: {}) | Creador: {} | Estado: {}".format(
            copia.titulo, copia.id, original.id, copia.creador, copia.estado))

    def publicar_encuesta(self):
        encuesta = self.elegir_encuesta(ESTADO_BORRADOR)
        if encuesta is None:
            return
        try:
            token = self.obtener_proxy(encuesta).publicar()
        except PermissionError as error:
            print("[Proxy] Acceso denegado: {}".format(error))
            return
        except ValueError as error:
            print("  Error: {}".format(error))
            return
        print("[Singleton] Encuesta publicada. Token de acceso (enlace) único: {}".format(token))

    def _responder_elementos(self, elementos, valores, numero=1, nivel=0):
        # Recorre recursivamente las secciones y preguntas al responder la encuesta
        sangria = "  " * nivel
        for elemento in elementos:
            if isinstance(elemento, Seccion):
                etiqueta = "Subsección" if nivel > 0 else "Sección"
                print("\n{}{}: {} ({} pregunta(s)):".format(
                    sangria, etiqueta, elemento.titulo, elemento.contar_directas()))
                numero = self._responder_elementos(
                    elemento.elementos, valores, numero, nivel + 1)
            else:
                print("\nP{}. {}".format(numero, elemento.describir()))
                if elemento.tipo == "Selección única":
                    print("  (escribe el número de una sola opción)")
                elif elemento.tipo == "Opción múltiple":
                    print("  (escribe el número de la opción; si son varias, sepáralas con coma)")
                if not getattr(elemento, "es_obligatoria", False):
                    print("  (opcional, presiona Enter para omitir)")
                print()
                while True:
                    try:
                        valores.append(elemento.validar_respuesta(input("Tu respuesta: ")))
                        break
                    except ValueError as error:
                        print("  {}".format(error))
                numero += 1
        return numero

    def responder_encuesta(self):
        token = input("Token de la encuesta (el enlace que recibiste): ").strip()
        encuesta = self.plataforma.buscar_por_token(token)
        if encuesta is None:
            print("  No existe una encuesta publicada con ese token.")
            return
        try:
            encuesta.verificar_puede_responder()
        except ValueError as error:
            print("  [State] {}".format(error))
            return

        print("\n{}\n{}".format(encuesta.titulo, encuesta.descripcion))
        valores = []
        self._responder_elementos(encuesta.elementos, valores)
        print()

        nombre = None
        anonimo = False
        if encuesta.privacidad == PRIVACIDAD_NOMBRE:
            nombre = self.pedir_obligatorio("Tu nombre (obligatorio en esta encuesta): ")
        else:
            anonimo = input("¿Responder de forma anónima? (s/n): ").strip().lower().startswith("s")
            if not anonimo:
                nombre = self.pedir_obligatorio("Tu nombre: ")
        try:
            self.plataforma.responder(encuesta, valores, nombre, anonimo)
        except ValueError as error:
            print("  Error: {}".format(error))
            return
        print("Respuesta registrada. ¡Gracias por participar!")

    def analizar_resultados(self):
        candidatas = [e for e in self.plataforma.encuestas if e.estado_actual.permite_analizar]
        if not candidatas:
            print("  No hay encuestas publicadas o cerradas.")
            return
        for i, e in enumerate(candidatas, 1):
            print("  {}. {} [{}] ({} secc., {} preg., creador: {})".format(
                i, e.titulo, e.estado, len(e.secciones), e.contar_preguntas(), e.creador))
        entrada = input("Elige una encuesta (Enter para cancelar): ").strip()
        if not entrada or not entrada.isdigit() or not 1 <= int(entrada) <= len(candidatas):
            if entrada:
                print("Opción no válida.")
            return
        encuesta = candidatas[int(entrada) - 1]
        estrategia = self.elegir_estrategia()
        if estrategia is None:
            return
        proxy = self.obtener_proxy(encuesta)
        try:
            reporte = proxy.analizar(estrategia)
        except PermissionError as error:
            print("[Proxy] Acceso denegado: {}".format(error))
            return
        print("\n[Strategy] {} aplicada sobre '{}'.".format(
            type(estrategia).__name__, encuesta.titulo))
        print(reporte)
        self._exportar_resultados(encuesta, proxy, estrategia)

    def gestionar_cierre_encuesta(self):
        # Patron State permite cerrar una encuesta publicada o reabrir una cerrada
        candidatas = [e for e in self.plataforma.encuestas if e.estado in (ESTADO_PUBLICADA, ESTADO_CERRADA)]
        if not candidatas:
            print("  No hay encuestas publicadas o cerradas.")
            return
        for i, e in enumerate(candidatas, 1):
            accion = "Cerrar" if e.estado == ESTADO_PUBLICADA else "Reabrir"
            print("  {}. {} [{}] -> {} (creador: {})".format(
                i, e.titulo, e.estado, accion, e.creador))
        entrada = input("Elige una encuesta (Enter para cancelar): ").strip()
        if not entrada or not entrada.isdigit() or not 1 <= int(entrada) <= len(candidatas):
            if entrada:
                print("Opción no válida.")
            return
        encuesta = candidatas[int(entrada) - 1]
        proxy = self.obtener_proxy(encuesta)
        try:
            if encuesta.estado == ESTADO_PUBLICADA:
                proxy.cerrar()
                print("[State] Transición aplicada: EstadoPublicada -> EstadoCerrada.")
            else:
                proxy.reabrir()
                print("[State] Transición aplicada: EstadoCerrada -> EstadoPublicada.")
        except PermissionError as error:
            print("[Proxy] Acceso denegado: {}".format(error))
        except ValueError as error:
            print("[State] {}".format(error))

    def elegir_estrategia(self):
        # Patron Strategy: el usuario elige en tiempo de ejecucion como analizar los resultados
        while True:
            print("Elige estrategia de análisis (Enter para volver al menú):")
            for clave, clase in self.estrategias.items():
                print("  {}. {}".format(clave, clase.nombre))
            opcion = input("Elige: ").strip()
            if not opcion:
                return None
            if opcion in self.estrategias:
                return self.estrategias[opcion]()
            print("  Opción no válida.")

    def _exportar_resultados(self, encuesta, proxy, estrategia=None):
        # Ofrece exportar el reporte en formato CSV o JSON mediante Adapter
        from modelos.reporte import ReporteGeneral

        while True:
            print("\n¿Deseas exportar este reporte? (Enter para volver al menú)")
            for clave, (nombre, _) in self.exportadores.items():
                print("  {}. Exportar a {}".format(clave, nombre))
            opcion = input("Elige: ").strip()
            if not opcion:
                return
            if opcion not in self.exportadores:
                print("  Opción no válida.")
                continue
            nombre, clase_exportador = self.exportadores[opcion]
            reporte = ReporteGeneral(estrategia) if estrategia is not None else encuesta.reporte
            exportador = clase_exportador(reporte)
            try:
                contenido = proxy.exportar_reporte(exportador)
            except PermissionError as error:
                print("[Proxy] Acceso denegado: {}".format(error))
                return
            print("\n[Adapter] {} generó la salida en formato {}:".format(
                type(exportador).__name__, nombre))
            print(contenido)

    def cambiar_usuario(self):
        nuevo = input("Nombre del usuario (Enter para volver al menú): ").strip()
        if not nuevo:
            return
        self.usuario_actual = nuevo
        print("Ahora estás usando la plataforma como '{}'.".format(self.usuario_actual))

    def ejecutar(self):
        while True:
            print("\nPLATAFORMA DE ENCUESTAS (usuario: {})".format(self.usuario_actual))
            for i, (nombre, _) in enumerate(self.opciones, 1):
                print("{}. {}".format(i, nombre))
            print("{}. Salir".format(len(self.opciones) + 1))
            try:
                opcion = input("Elige una opción: ").strip()
                if opcion == str(len(self.opciones) + 1):
                    break
                if opcion.isdigit() and 1 <= int(opcion) <= len(self.opciones):
                    print()
                    self.opciones[int(opcion) - 1][1]()
                else:
                    print("Opción no válida.")
            except (EOFError, KeyboardInterrupt):
                print()
                break
        print("¡Hasta luego!")


if __name__ == "__main__":
    plataforma = Plataforma()
    menu = MenuConsola(plataforma)
    menu.ejecutar()