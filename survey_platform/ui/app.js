// Estado del cliente sincronizado con ApiEncuestas en Python
let estadoApp = {
    usuario_actual: "Admin",
    encuestas: [],
    historial: [],
};

let vistaActual = "crear";
let privacidadCrear = "participante_elige";
let encuestaSeleccionadaId = null;
let mensajeProxyDetalle = "";
let modoRenombrar = false;
let preguntaEditandoIndice = null;

// Conserva los campos escritos en Agregar pregunta aunque se cree una seccion antes
const borradoresPregunta = {};

// Estado de respuesta activa
let encuestaRespondiendo = null;
let respuestasSeleccionadas = {};
let responderAnonimo = false;

// Estado de zoom interno y paneles de exportacion
let nivelZoom = 100;
let encuestaResultadosActiva = null;
let ordenExportaciones = [];
let datosExportaciones = {};

// Paletas Frutiger Aero para los munecos de usuario y de escala 1 a 5
const PALETA_ADMIN = { luz: "#b8fbff", medio: "#14b8ff", profundo: "#005c9e", borde: "#003a66" };
const PALETA_LUIS_ROJO = { luz: "#ffc2c8", medio: "#f22e42", profundo: "#990014", borde: "#5e000b" };
const PALETAS_USUARIOS = [
    { luz: "#dcff85", medio: "#6ed100", profundo: "#2a7800", borde: "#184d00" },
    { luz: "#ffe596", medio: "#ff9900", profundo: "#ad4f00", borde: "#6b2e00" },
    { luz: "#a6ffea", medio: "#00c49a", profundo: "#006b52", borde: "#004233" },
    { luz: "#e2c4ff", medio: "#9b4dff", profundo: "#4d1299", borde: "#2d065e" },
    { luz: "#ffb8e6", medio: "#eb38a6", profundo: "#8f0058", borde: "#570035" },
    { luz: "#fff59e", medio: "#ebc000", profundo: "#946f00", borde: "#5c4400" },
];
const coloresAsignadosUsuario = {};

const ESCALA_WII_NIVELES = [
    { valor: 1, etiqueta: "Nada satisfecho", paleta: PALETA_LUIS_ROJO },
    { valor: 2, etiqueta: "Poco satisfecho", paleta: { luz: "#ffe29e", medio: "#ff9419", profundo: "#ad4c00", borde: "#692c00" } },
    { valor: 3, etiqueta: "Neutral", paleta: { luz: "#fff7ad", medio: "#ebd000", profundo: "#967900", borde: "#5c4900" } },
    { valor: 4, etiqueta: "Satisfecho", paleta: { luz: "#dcff85", medio: "#74d600", profundo: "#2e7d00", borde: "#1a4d00" } },
    { valor: 5, etiqueta: "Muy satisfecho", paleta: PALETA_ADMIN },
];

const INFO_VISTAS = {
    crear: ["Nueva encuesta", "Construcción paso a paso en estado Borrador"],
    encuestas: ["Encuestas registradas", "Gestiona secciones, preguntas, duplicación y publicación"],
    responder: ["Responder encuesta", "Participa ingresando el enlace único (token)"],
    resultados: ["Resultados y exportación", "Análisis protegido por creador y exportación CSV / JSON"],
};

function escaparHtml(texto) {
    if (texto === null || texto === undefined) {
        return "";
    }
    return String(texto)
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;")
        .replace(/"/g, "&quot;")
        .replace(/'/g, "&#39;");
}

// Genera el muneco 3D glossy estilo Frutiger Aero con identificador unico de gradiente
let contadorSvgId = 0;
function crearSvgMunecoAero(paleta, ancho = 42, alto = 44) {
    contadorSvgId += 1;
    const gid = `pawnGrad_${contadorSvgId}`;
    return `
        <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 68" width="${ancho}" height="${alto}">
            <defs>
                <radialGradient id="${gid}" cx="35%" cy="26%" r="72%">
                    <stop offset="0%" stop-color="${paleta.luz}"/>
                    <stop offset="45%" stop-color="${paleta.medio}"/>
                    <stop offset="85%" stop-color="${paleta.profundo}"/>
                    <stop offset="100%" stop-color="${paleta.borde}"/>
                </radialGradient>
            </defs>
            <path d="M10 56 C10 37 20 28 32 28 C44 28 54 37 54 56 C54 62 44 65 32 65 C20 65 10 62 10 56 Z"
                  fill="url(#${gid})" stroke="${paleta.borde}" stroke-width="2.2"/>
            <ellipse cx="26" cy="41" rx="10.5" ry="7.5" transform="rotate(-18 26 41)"
                     fill="#ffffff" fill-opacity="0.55"/>
            <circle cx="32" cy="16.5" r="13.5" fill="url(#${gid})" stroke="${paleta.borde}" stroke-width="2.2"/>
            <ellipse cx="28" cy="11.5" rx="7.2" ry="4.5" transform="rotate(-22 28 11.5)"
                     fill="#ffffff" fill-opacity="0.8"/>
        </svg>
    `;
}

function obtenerPaletaUsuario(nombre) {
    const clave = (nombre || "").trim().toLowerCase();
    if (!clave || clave === "admin") {
        return PALETA_ADMIN;
    }
    if (clave === "luis") {
        return PALETA_LUIS_ROJO;
    }
    if (!coloresAsignadosUsuario[clave]) {
        const indiceAzar = Math.floor(Math.random() * PALETAS_USUARIOS.length);
        coloresAsignadosUsuario[clave] = PALETAS_USUARIOS[indiceAzar];
    }
    return coloresAsignadosUsuario[clave];
}

function actualizarAvatarUsuario() {
    const slot = document.getElementById("usuario-avatar-svg");
    if (!slot) {
        return;
    }
    const paleta = obtenerPaletaUsuario(estadoApp.usuario_actual);
    slot.innerHTML = crearSvgMunecoAero(paleta, 44, 46);
}

function mostrarAlerta(idElemento, mensaje, tipo) {
    const el = document.getElementById(idElemento);
    if (!el) {
        return;
    }
    if (!mensaje) {
        el.className = el.classList.contains("compact-alert") ? "aero-alert compact-alert" : "aero-alert";
        el.textContent = "";
        return;
    }
    const base = el.classList.contains("compact-alert") ? "aero-alert compact-alert" : "aero-alert";
    el.className = `${base} visible ${tipo}`;
    el.textContent = mensaje;
}

async function copiarTextoPortapapeles(texto) {
    if (!texto) {
        return false;
    }
    try {
        if (navigator.clipboard && navigator.clipboard.writeText) {
            await navigator.clipboard.writeText(texto);
            return true;
        }
    } catch (_) {
        // Continua con respaldo compatible con WebView2
    }
    const area = document.createElement("textarea");
    area.value = texto;
    area.style.position = "fixed";
    area.style.left = "-9999px";
    document.body.appendChild(area);
    area.focus();
    area.select();
    let copiado = false;
    try {
        copiado = document.execCommand("copy");
    } catch (_) {
        copiado = false;
    }
    document.body.removeChild(area);
    return copiado;
}

// Control de zoom exclusivo del contenido interno sin achicar el marco
function ajustarZoom(delta) {
    nivelZoom = Math.max(70, Math.min(130, nivelZoom + delta));
    aplicarZoom();
}

function restablecerZoom() {
    nivelZoom = 100;
    aplicarZoom();
}

function aplicarZoom() {
    const contenedor = document.getElementById("contenido-zoom");
    const etiqueta = document.getElementById("zoom-valor");
    if (contenedor) {
        contenedor.style.zoom = `${nivelZoom}%`;
    }
    if (etiqueta) {
        etiqueta.textContent = `${nivelZoom}%`;
    }
}

document.addEventListener("keydown", (ev) => {
    if (ev.ctrlKey && (ev.key === "+" || ev.key === "=")) {
        ev.preventDefault();
        ajustarZoom(10);
    } else if (ev.ctrlKey && ev.key === "-") {
        ev.preventDefault();
        ajustarZoom(-10);
    } else if (ev.ctrlKey && ev.key === "0") {
        ev.preventDefault();
        restablecerZoom();
    } else if (ev.key === "Enter" && document.activeElement && document.activeElement.id === "input-nuevo-usuario") {
        cambiarUsuario();
    }
});

function cambiarVista(vista) {
    vistaActual = vista;
    document.querySelectorAll(".view-section").forEach((s) => s.classList.remove("active"));
    document.querySelectorAll(".nav-btn").forEach((b) => b.classList.remove("active"));
    const seccion = document.getElementById(`vista-${vista}`);
    const boton = document.querySelector(`.nav-btn[data-vista="${vista}"]`);
    if (seccion) {
        seccion.classList.add("active");
    }
    if (boton) {
        boton.classList.add("active");
    }
    const meta = INFO_VISTAS[vista] || INFO_VISTAS.crear;
    document.getElementById("topbar-titulo").textContent = meta[0];
    document.getElementById("topbar-subtitulo").textContent = meta[1];

    if (vista === "encuestas") {
        renderizarListaEncuestas();
        renderizarDetalleEncuesta();
    } else if (vista === "responder") {
        renderizarTokensRapidos();
    } else if (vista === "resultados") {
        renderizarSelectorResultados();
    }
}

function alternarDock() {
    const feed = document.getElementById("pattern-feed");
    const btn = document.getElementById("btn-toggle-dock");
    const colapsado = feed.classList.toggle("collapsed");
    btn.textContent = colapsado ? "Mostrar" : "Ocultar";
}

function guardarBorradorPreguntaActual() {
    if (!encuestaSeleccionadaId) {
        return;
    }
    const elTipo = document.getElementById("preg-tipo");
    const elEnunciado = document.getElementById("preg-enunciado");
    if (!elTipo || !elEnunciado) {
        return;
    }
    borradoresPregunta[encuestaSeleccionadaId] = {
        tipo: elTipo.value,
        seccion: document.getElementById("preg-seccion") ? document.getElementById("preg-seccion").value : "",
        enunciado: elEnunciado.value,
        opciones: document.getElementById("preg-opciones") ? document.getElementById("preg-opciones").value : "",
        ayuda: document.getElementById("preg-ayuda") ? document.getElementById("preg-ayuda").value : "",
        obligatoria: Boolean(document.getElementById("preg-obligatoria-pill")?.classList.contains("selected")),
        minChars: document.getElementById("preg-min-chars") ? document.getElementById("preg-min-chars").value : "",
        minOps: document.getElementById("preg-min-ops") ? document.getElementById("preg-min-ops").value : "",
    };
}

function limpiarBorradorPregunta(encuestaId) {
    delete borradoresPregunta[encuestaId];
}

function limpiarPanelesResultados() {
    encuestaResultadosActiva = null;
    ordenExportaciones = [];
    datosExportaciones = {};
    const panel = document.getElementById("panel-resultados-visual");
    const barraInf = document.getElementById("barra-exportar-inferior");
    const stage = document.getElementById("contenedor-exportaciones");
    if (panel) {
        panel.innerHTML = "";
    }
    if (barraInf) {
        barraInf.classList.add("hidden");
    }
    if (stage) {
        stage.innerHTML = "";
        stage.className = "exports-stage hidden";
    }
    mostrarAlerta("alerta-resultados", "", "");
}

function aplicarEstado(nuevoEstado, preservarDetalle = true) {
    if (preservarDetalle) {
        guardarBorradorPreguntaActual();
    }
    estadoApp = nuevoEstado;
    document.getElementById("usuario-actual-badge").textContent = estadoApp.usuario_actual;
    document.getElementById("badge-encuestas").textContent = estadoApp.encuestas.length;
    actualizarAvatarUsuario();
    renderizarDock();
    renderizarListaEncuestas();
    if (vistaActual === "encuestas") {
        renderizarDetalleEncuesta();
    }
    renderizarTokensRapidos();
    renderizarSelectorResultados();
}

function renderizarDock() {
    const feed = document.getElementById("pattern-feed");
    if (!estadoApp.historial || estadoApp.historial.length === 0) {
        feed.innerHTML = '<div class="dock-empty">Cada acción ejecutada mostrará aquí el patrón creacional o estructural aplicado.</div>';
        return;
    }
    feed.innerHTML = estadoApp.historial
        .map((item) => `
            <div class="dock-item">
                <span class="dock-tag ${escaparHtml(item.tipo)}">${escaparHtml(item.patron)}</span>
                <span>${escaparHtml(item.mensaje)}</span>
            </div>
        `)
        .join("");
}

async function inicializarApp() {
    actualizarAvatarUsuario();
    if (!window.pywebview || !window.pywebview.api) {
        return;
    }
    const estado = await window.pywebview.api.obtener_estado();
    aplicarEstado(estado, false);
}

window.addEventListener("pywebviewready", inicializarApp);
document.addEventListener("DOMContentLoaded", actualizarAvatarUsuario);

// Cambiar de usuario limpia resultados abiertos y lleva siempre a Nueva encuesta
async function cambiarUsuario() {
    const input = document.getElementById("input-nuevo-usuario");
    const nombre = input.value.trim();
    if (!nombre) {
        mostrarAlerta("alerta-usuario", "Escribe un nombre.", "error");
        return;
    }
    const res = await window.pywebview.api.cambiar_usuario(nombre);
    if (!res.ok) {
        mostrarAlerta("alerta-usuario", res.mensaje, "error");
        return;
    }
    input.value = "";
    mostrarAlerta("alerta-usuario", "", "");
    encuestaSeleccionadaId = null;
    mensajeProxyDetalle = "";
    modoRenombrar = false;
    preguntaEditandoIndice = null;
    limpiarPanelesResultados();
    aplicarEstado(res.estado, false);
    cambiarVista("crear");
    mostrarAlerta("alerta-crear", res.mensaje, "ok");
}

function seleccionarPrivacidadCrear(valor) {
    privacidadCrear = valor;
    document.querySelectorAll('[data-radio-group="crear-privacidad"]').forEach((el) => {
        el.classList.toggle("selected", el.getAttribute("data-value") === valor);
    });
}

function limpiarFormularioCrear() {
    document.getElementById("crear-titulo").value = "";
    document.getElementById("crear-descripcion").value = "";
    seleccionarPrivacidadCrear("participante_elige");
    mostrarAlerta("alerta-crear", "", "");
}

async function crearEncuesta() {
    const titulo = document.getElementById("crear-titulo").value;
    const descripcion = document.getElementById("crear-descripcion").value;
    const res = await window.pywebview.api.crear_encuesta(titulo, descripcion, privacidadCrear);
    aplicarEstado(res.estado, false);
    if (!res.ok) {
        mostrarAlerta("alerta-crear", res.mensaje, "error");
        return;
    }
    encuestaSeleccionadaId = res.encuesta_id;
    mensajeProxyDetalle = "";
    limpiarFormularioCrear();
    mostrarAlerta("alerta-crear", res.mensaje, "ok");
}

function clasePillEstado(estado) {
    if (estado === "Publicada") {
        return "publicada";
    }
    if (estado === "Cerrada") {
        return "cerrada";
    }
    return "borrador";
}

function renderizarListaEncuestas() {
    const contenedor = document.getElementById("lista-encuestas");
    if (!contenedor) {
        return;
    }
    if (!estadoApp.encuestas.length) {
        contenedor.innerHTML = '<div class="empty-state">Todavía no hay encuestas registradas.</div>';
        return;
    }
    contenedor.innerHTML = estadoApp.encuestas
        .map((enc) => {
            const seleccionada = enc.id === encuestaSeleccionadaId ? "selected" : "";
            const claseEstado = clasePillEstado(enc.estado);
            return `
                <div class="survey-item ${seleccionada}" onclick="seleccionarEncuesta('${escaparHtml(enc.id)}')">
                    <div class="survey-item-title">${escaparHtml(enc.titulo)}</div>
                    <div class="survey-item-meta">
                        <span class="pill ${claseEstado}">${escaparHtml(enc.estado)}</span>
                        <span>${enc.total_preguntas} preg.</span>
                        <span>Creador: <strong>${escaparHtml(enc.creador)}</strong></span>
                    </div>
                </div>
            `;
        })
        .join("");
}

async function seleccionarEncuesta(id) {
    guardarBorradorPreguntaActual();
    encuestaSeleccionadaId = id;
    modoRenombrar = false;
    preguntaEditandoIndice = null;
    mensajeProxyDetalle = "";

    const res = await window.pywebview.api.inspeccionar_encuesta(id);
    if (!res.ok && res.bloqueado_proxy) {
        mensajeProxyDetalle = res.mensaje;
    }
    aplicarEstado(res.estado, true);
}

function renderizarEditorPreguntaEnLinea(encId, nodo) {
    const muestraOpciones = nodo.tipo_clave === "seleccion_unica" || nodo.tipo_clave === "opcion_multiple";
    const muestraChars = nodo.tipo_clave === "texto_libre";
    const muestraOps = nodo.tipo_clave === "opcion_multiple";
    return `
        <div class="inline-edit-box" id="editor-inline-${nodo.indice}">
            <div class="two-col">
                <div class="field-group">
                    <label>Tipo de pregunta</label>
                    <select id="edit-tipo-${nodo.indice}" class="aero-input compact" onchange="actualizarCamposEdicion(${nodo.indice})">
                        <option value="seleccion_unica" ${nodo.tipo_clave === "seleccion_unica" ? "selected" : ""}>Selección única</option>
                        <option value="opcion_multiple" ${nodo.tipo_clave === "opcion_multiple" ? "selected" : ""}>Opción múltiple</option>
                        <option value="escala" ${nodo.tipo_clave === "escala" ? "selected" : ""}>Escala 1 a 5</option>
                        <option value="texto_libre" ${nodo.tipo_clave === "texto_libre" ? "selected" : ""}>Texto libre</option>
                    </select>
                </div>
                <div class="field-group">
                    <label>Texto de ayuda (opcional)</label>
                    <input type="text" id="edit-ayuda-${nodo.indice}" class="aero-input compact" value="${escaparHtml(nodo.ayuda || "")}">
                </div>
            </div>
            <div class="field-group">
                <label>Enunciado *</label>
                <input type="text" id="edit-enunciado-${nodo.indice}" class="aero-input compact" value="${escaparHtml(nodo.enunciado)}">
            </div>
            <div class="field-group ${muestraOpciones ? "" : "hidden"}" id="edit-grupo-opciones-${nodo.indice}">
                <label>Opciones separadas por coma (mínimo 2)</label>
                <input type="text" id="edit-opciones-${nodo.indice}" class="aero-input compact" value="${escaparHtml((nodo.opciones || []).join(", "))}">
            </div>
            <div class="two-col">
                <div class="field-group ${muestraChars ? "" : "hidden"}" id="edit-grupo-chars-${nodo.indice}">
                    <label>Mínimo de caracteres</label>
                    <input type="number" min="1" id="edit-chars-${nodo.indice}" class="aero-input compact" value="${nodo.min_caracteres || ""}">
                </div>
                <div class="field-group ${muestraOps ? "" : "hidden"}" id="edit-grupo-ops-${nodo.indice}">
                    <label>Mínimo de opciones</label>
                    <input type="number" min="1" id="edit-ops-${nodo.indice}" class="aero-input compact" value="${nodo.min_opciones || ""}">
                </div>
            </div>
            <div class="actions-bar" style="justify-content: space-between;">
                <div class="aero-option-pill ${nodo.es_obligatoria ? "selected" : ""}" id="edit-obligatoria-${nodo.indice}" onclick="alternarCapsulaSimple('edit-obligatoria-${nodo.indice}')">
                    <span class="aero-check-box">&#10003;</span>
                    <span>Obligatoria</span>
                </div>
                <div style="display: flex; gap: 6px;">
                    <button class="gel-btn primary compact" onclick="guardarEdicionPregunta('${escaparHtml(encId)}', ${nodo.indice})">Guardar cambios</button>
                    <button class="gel-btn secondary compact" onclick="cancelarEdicionPregunta()">Cancelar</button>
                </div>
            </div>
            <div id="alerta-edit-${nodo.indice}" class="aero-alert compact-alert"></div>
        </div>
    `;
}

function renderizarNodosArbol(enc, nodos, nivel) {
    if (!nodos || nodos.length === 0) {
        return "";
    }
    const esEditable = enc.estado === "Borrador" && enc.es_creador;
    return nodos
        .map((nodo) => {
            if (nodo.clase === "seccion") {
                const etiqueta = nivel > 0 ? "Subsección" : "Sección";
                return `
                    <div class="tree-section" style="margin-left: ${nivel * 14}px;">
                        <div class="tree-section-title">${etiqueta}: ${escaparHtml(nodo.titulo)} (${nodo.directas} directa(s))</div>
                        ${renderizarNodosArbol(enc, nodo.elementos, nivel + 1)}
                    </div>
                `;
            }
            const badges = [];
            if (nodo.es_obligatoria) {
                badges.push('<span class="pill obligatoria">Obligatoria</span>');
            }
            const detalles = [];
            if (nodo.opciones && nodo.opciones.length) {
                detalles.push("Opciones: " + nodo.opciones.map((o) => escaparHtml(o)).join(", "));
            }
            if (nodo.ayuda) {
                detalles.push("Ayuda: " + escaparHtml(nodo.ayuda));
            }
            if (nodo.min_caracteres) {
                detalles.push(`Mín. ${nodo.min_caracteres} caracteres`);
            }
            if (nodo.min_opciones) {
                detalles.push(`Mín. ${nodo.min_opciones} opciones`);
            }

            const botonesAccion = esEditable
                ? `
                    <div class="tree-question-actions">
                        <button class="gel-btn secondary compact" onclick="abrirEdicionPregunta(${nodo.indice})">Modificar</button>
                        <button class="gel-btn danger compact" onclick="borrarPregunta('${escaparHtml(enc.id)}', ${nodo.indice})">Borrar</button>
                    </div>
                `
                : "";

            const bloqueEdicion = esEditable && preguntaEditandoIndice === nodo.indice
                ? renderizarEditorPreguntaEnLinea(enc.id, nodo)
                : "";

            return `
                <div class="tree-question" style="margin-left: ${nivel * 14}px;">
                    <div class="tree-question-top">
                        <div><strong>P${nodo.numero}.</strong> [${escaparHtml(nodo.tipo)}] ${escaparHtml(nodo.enunciado)} ${badges.join(" ")}</div>
                        ${botonesAccion}
                    </div>
                    ${detalles.length ? `<div class="tree-question-sub">${detalles.join(" | ")}</div>` : ""}
                    ${bloqueEdicion}
                </div>
            `;
        })
        .join("");
}

function renderizarDetalleEncuesta() {
    const contenedor = document.getElementById("detalle-encuesta-contenedor");
    if (!contenedor) {
        return;
    }
    const enc = estadoApp.encuestas.find((e) => e.id === encuestaSeleccionadaId);
    if (!enc) {
        contenedor.innerHTML = '<div class="empty-state">Selecciona una encuesta de la lista para ver sus opciones o comprobar permisos con Proxy.</div>';
        return;
    }

    // Si pertenece a otro usuario, Proxy impide ver sus preguntas internas
    if (!enc.es_creador) {
        const botonDuplicarPublicada = enc.puede_duplicar
            ? `<button class="gel-btn aqua" onclick="duplicarEncuesta('${escaparHtml(enc.id)}')">Duplicar encuesta para '${escaparHtml(estadoApp.usuario_actual)}'</button>`
            : `<span style="font-size: 12px; color: var(--text-muted);">Esta encuesta sigue en Borrador; solo '${escaparHtml(enc.creador)}' puede duplicarla mientras la está creando.</span>`;

        contenedor.innerHTML = `
            <div class="proxy-lock-card">
                <div class="proxy-lock-badge">&#128274;</div>
                <h3 style="font-size: 17px; color: var(--aqua-deep); margin-bottom: 6px;">${escaparHtml(enc.titulo)}</h3>
                <div class="survey-item-meta" style="justify-content: center; margin-bottom: 12px;">
                    <span class="pill ${clasePillEstado(enc.estado)}">${escaparHtml(enc.estado)}</span>
                    <span>Creador propietario: <strong>${escaparHtml(enc.creador)}</strong></span>
                </div>
                <div class="aero-alert visible error" style="justify-content: center; margin-bottom: 16px;">
                    ${escaparHtml(mensajeProxyDetalle || `Solo '${enc.creador}' puede ver las preguntas internas o gestionar esta encuesta.`)}
                </div>
                <div style="display: flex; justify-content: center;">
                    ${botonDuplicarPublicada}
                </div>
                <div id="alerta-cabecera-encuesta" class="aero-alert"></div>
            </div>
        `;
        return;
    }

    const borrador = borradoresPregunta[enc.id] || {
        tipo: "seleccion_unica",
        seccion: "",
        enunciado: "",
        opciones: "",
        ayuda: "",
        obligatoria: false,
        minChars: "",
        minOps: "",
    };

    const opcionesSeccionPadre = enc.secciones
        .map((s) => `<option value="${s.indice}">${"&nbsp;&nbsp;".repeat(s.nivel)}${escaparHtml(s.titulo)} (${s.directas})</option>`)
        .join("");

    const opcionesSeccionPregunta = enc.secciones
        .map((s) => `<option value="${s.indice}" ${String(borrador.seccion) === String(s.indice) ? "selected" : ""}>${"&nbsp;&nbsp;".repeat(s.nivel)}${escaparHtml(s.titulo)} (${s.directas})</option>`)
        .join("");

    const bloqueEstructura = enc.arbol.length
        ? `<div class="tree-box">${renderizarNodosArbol(enc, enc.arbol, 0)}</div>`
        : '<div class="empty-state">Sin secciones ni preguntas todavía.</div>';

    const bloqueToken = enc.token
        ? enc.estado === "Cerrada"
            ? `
                <div class="aero-alert visible error" style="margin-top: 0; margin-bottom: 14px; justify-content: space-between; flex-wrap: wrap;">
                    <span>Encuesta cerrada (token: <strong class="token-selectable">${escaparHtml(enc.token)}</strong>). No recibe respuestas hasta volver a abrirla.</span>
                    <button class="gel-btn primary compact" onclick="reabrirEncuesta('${escaparHtml(enc.id)}')">Reabrir ahora</button>
                </div>
            `
            : `
                <div class="token-banner">
                    <div class="token-code-box">
                        <span>Token único de acceso:</span>
                        <span class="token-selectable" id="texto-token-${escaparHtml(enc.id)}">${escaparHtml(enc.token)}</span>
                    </div>
                    <div style="display: flex; gap: 8px;">
                        <button class="gel-btn secondary compact" id="btn-copiar-token" onclick="copiarTokenEncuesta('${escaparHtml(enc.token)}')">&#128203; Copiar token</button>
                        <button class="gel-btn aqua compact" onclick="irAResponderConToken('${escaparHtml(enc.token)}')">Responder ahora</button>
                    </div>
                </div>
            `
        : "";

    const bloqueRenombrar = modoRenombrar && enc.estado === "Borrador"
        ? `
            <div class="rename-row">
                <input type="text" id="input-nuevo-titulo" class="aero-input compact" value="${escaparHtml(enc.titulo)}" placeholder="Nuevo nombre de la encuesta">
                <button class="gel-btn primary compact" onclick="confirmarRenombrarEncuesta('${escaparHtml(enc.id)}')">Guardar</button>
                <button class="gel-btn secondary compact" onclick="alternarModoRenombrar(false)">Cancelar</button>
            </div>
        `
        : "";

    const formulariosBorrador = enc.estado === "Borrador"
        ? `
            <div class="glass-card">
                <div class="card-gloss-title">Agregar sección o subsección (Composite)</div>
                <div class="two-col">
                    <div class="field-group">
                        <label>Nombre de la sección *</label>
                        <input type="text" id="sec-titulo" class="aero-input" placeholder="Ej. Datos generales">
                    </div>
                    <div class="field-group">
                        <label>Dentro de qué sección va (opcional)</label>
                        <select id="sec-padre" class="aero-input">
                            <option value="">Sección principal</option>
                            ${opcionesSeccionPadre}
                        </select>
                    </div>
                </div>
                <button class="gel-btn secondary" onclick="crearSeccion('${escaparHtml(enc.id)}')">Crear sección</button>
                <div id="alerta-crear-seccion" class="aero-alert"></div>
            </div>

            <div class="glass-card">
                <div class="card-gloss-title">Agregar pregunta (Factory Method + Decorator)</div>
                <div class="two-col">
                    <div class="field-group">
                        <label>Tipo de pregunta</label>
                        <select id="preg-tipo" class="aero-input" onchange="alCambiarTipoPregunta()">
                            <option value="seleccion_unica" ${borrador.tipo === "seleccion_unica" ? "selected" : ""}>Selección única</option>
                            <option value="opcion_multiple" ${borrador.tipo === "opcion_multiple" ? "selected" : ""}>Opción múltiple</option>
                            <option value="escala" ${borrador.tipo === "escala" ? "selected" : ""}>Escala 1 a 5</option>
                            <option value="texto_libre" ${borrador.tipo === "texto_libre" ? "selected" : ""}>Texto libre</option>
                        </select>
                    </div>
                    <div class="field-group">
                        <label>Ubicación</label>
                        <select id="preg-seccion" class="aero-input" onchange="guardarBorradorPreguntaActual()">
                            <option value="">Sin sección</option>
                            ${opcionesSeccionPregunta}
                        </select>
                    </div>
                </div>

                <div class="field-group">
                    <label>Enunciado *</label>
                    <input type="text" id="preg-enunciado" class="aero-input" value="${escaparHtml(borrador.enunciado)}" oninput="guardarBorradorPreguntaActual()" placeholder="Escribe la pregunta">
                </div>

                <div class="field-group" id="grupo-opciones">
                    <label>Opciones separadas por coma (mínimo 2)</label>
                    <input type="text" id="preg-opciones" class="aero-input" value="${escaparHtml(borrador.opciones)}" oninput="guardarBorradorPreguntaActual()" placeholder="Ej. Sí, No, Tal vez">
                </div>

                <div class="two-col">
                    <div class="field-group">
                        <label>Texto de ayuda (opcional)</label>
                        <input type="text" id="preg-ayuda" class="aero-input" value="${escaparHtml(borrador.ayuda)}" oninput="guardarBorradorPreguntaActual()" placeholder="Guía para el participante">
                    </div>
                    <div class="field-group hidden" id="grupo-min-chars">
                        <label>Mínimo de caracteres (opcional)</label>
                        <input type="number" min="1" id="preg-min-chars" class="aero-input" value="${escaparHtml(borrador.minChars)}" oninput="guardarBorradorPreguntaActual()" placeholder="Ej. 10">
                    </div>
                    <div class="field-group hidden" id="grupo-min-ops">
                        <label>Mínimo de opciones (opcional)</label>
                        <input type="number" min="1" id="preg-min-ops" class="aero-input" value="${escaparHtml(borrador.minOps)}" oninput="guardarBorradorPreguntaActual()" placeholder="Ej. 2">
                    </div>
                </div>

                <div class="field-group">
                    <div class="aero-option-pill ${borrador.obligatoria ? "selected" : ""}" id="preg-obligatoria-pill" style="width: fit-content;" onclick="alternarObligatoriaNuevaPregunta()">
                        <span class="aero-check-box">&#10003;</span>
                        <span>Marcar pregunta como obligatoria</span>
                    </div>
                </div>

                <button class="gel-btn primary" onclick="agregarPregunta('${escaparHtml(enc.id)}')">Agregar pregunta</button>
                <div id="alerta-agregar-pregunta" class="aero-alert"></div>
            </div>
        `
        : "";

    contenedor.innerHTML = `
        <div class="glass-card">
            <div style="display: flex; justify-content: space-between; align-items: flex-start; gap: 12px; margin-bottom: 10px;">
                <div style="flex: 1; min-width: 0;">
                    <div style="display: flex; align-items: center; gap: 8px; flex-wrap: wrap;">
                        <h3 style="font-size: 17px; font-weight: 800; color: var(--aqua-deep);">${escaparHtml(enc.titulo)}</h3>
                        ${enc.estado === "Borrador" ? `<button class="gel-btn secondary compact" onclick="alternarModoRenombrar(true)">Cambiar nombre</button>` : ""}
                    </div>
                    ${bloqueRenombrar}
                    <p style="font-size: 12.5px; color: var(--text-muted); margin-top: 3px;">${escaparHtml(enc.descripcion || "Sin descripción")}</p>
                    <div class="survey-item-meta" style="margin-top: 7px;">
                        <span class="pill ${clasePillEstado(enc.estado)}">${escaparHtml(enc.estado)}</span>
                        <span>ID: ${escaparHtml(enc.id)}</span>
                        <span>Creador: <strong>${escaparHtml(enc.creador)}</strong></span>
                        <span>Privacidad: ${escaparHtml(enc.privacidad_etiqueta)}</span>
                        <span>Respuestas: ${enc.total_respuestas}</span>
                    </div>
                </div>
                <div class="actions-bar" style="margin-top: 0;">
                    <button class="gel-btn secondary compact" onclick="duplicarEncuesta('${escaparHtml(enc.id)}')">Duplicar</button>
                    ${enc.estado === "Borrador" ? `<button class="gel-btn aqua compact" onclick="publicarEncuesta('${escaparHtml(enc.id)}')">Publicar</button>` : ""}
                    ${enc.estado === "Publicada" ? `<button class="gel-btn danger compact" onclick="cerrarEncuesta('${escaparHtml(enc.id)}')">Cerrar encuesta</button>` : ""}
                    ${enc.estado === "Cerrada" ? `<button class="gel-btn primary compact" onclick="reabrirEncuesta('${escaparHtml(enc.id)}')">Reabrir encuesta</button>` : ""}
                </div>
            </div>
            <div id="alerta-cabecera-encuesta" class="aero-alert" style="margin-bottom: 12px;"></div>
            ${bloqueToken}
            ${bloqueEstructura}
        </div>
        ${formulariosBorrador}
    `;

    actualizarCamposPregunta();
}

function alternarModoRenombrar(activo) {
    guardarBorradorPreguntaActual();
    modoRenombrar = activo;
    renderizarDetalleEncuesta();
}

async function confirmarRenombrarEncuesta(encuestaId) {
    guardarBorradorPreguntaActual();
    const input = document.getElementById("input-nuevo-titulo");
    const nuevoTitulo = input ? input.value : "";
    const res = await window.pywebview.api.renombrar_encuesta(encuestaId, nuevoTitulo);
    if (!res.ok) {
        mostrarAlerta("alerta-cabecera-encuesta", res.mensaje, "error");
        return;
    }
    modoRenombrar = false;
    aplicarEstado(res.estado, false);
    mostrarAlerta("alerta-cabecera-encuesta", res.mensaje, "ok");
}

function alternarCapsulaSimple(idElemento) {
    const el = document.getElementById(idElemento);
    if (el) {
        el.classList.toggle("selected");
    }
}

function alternarObligatoriaNuevaPregunta() {
    alternarCapsulaSimple("preg-obligatoria-pill");
    guardarBorradorPreguntaActual();
}

function alCambiarTipoPregunta() {
    actualizarCamposPregunta();
    guardarBorradorPreguntaActual();
}

function actualizarCamposPregunta() {
    const tipoEl = document.getElementById("preg-tipo");
    if (!tipoEl) {
        return;
    }
    const tipo = tipoEl.value;
    document.getElementById("grupo-opciones")?.classList.toggle("hidden", tipo !== "seleccion_unica" && tipo !== "opcion_multiple");
    document.getElementById("grupo-min-chars")?.classList.toggle("hidden", tipo !== "texto_libre");
    document.getElementById("grupo-min-ops")?.classList.toggle("hidden", tipo !== "opcion_multiple");
}

function abrirEdicionPregunta(indice) {
    guardarBorradorPreguntaActual();
    preguntaEditandoIndice = indice;
    renderizarDetalleEncuesta();
}

function cancelarEdicionPregunta() {
    guardarBorradorPreguntaActual();
    preguntaEditandoIndice = null;
    renderizarDetalleEncuesta();
}

function actualizarCamposEdicion(indice) {
    const tipo = document.getElementById(`edit-tipo-${indice}`).value;
    document.getElementById(`edit-grupo-opciones-${indice}`)?.classList.toggle("hidden", tipo !== "seleccion_unica" && tipo !== "opcion_multiple");
    document.getElementById(`edit-grupo-chars-${indice}`)?.classList.toggle("hidden", tipo !== "texto_libre");
    document.getElementById(`edit-grupo-ops-${indice}`)?.classList.toggle("hidden", tipo !== "opcion_multiple");
}

async function guardarEdicionPregunta(encuestaId, indice) {
    guardarBorradorPreguntaActual();
    const tipo = document.getElementById(`edit-tipo-${indice}`).value;
    const enunciado = document.getElementById(`edit-enunciado-${indice}`).value;
    const opcionesTexto = document.getElementById(`edit-opciones-${indice}`) ? document.getElementById(`edit-opciones-${indice}`).value : "";
    const opciones = opcionesTexto.split(",").map((o) => o.trim()).filter(Boolean);
    const ayuda = document.getElementById(`edit-ayuda-${indice}`).value;
    const obligatoria = document.getElementById(`edit-obligatoria-${indice}`).classList.contains("selected");
    const minChars = document.getElementById(`edit-chars-${indice}`) ? document.getElementById(`edit-chars-${indice}`).value : "";
    const minOps = document.getElementById(`edit-ops-${indice}`) ? document.getElementById(`edit-ops-${indice}`).value : "";

    const res = await window.pywebview.api.modificar_pregunta(
        encuestaId,
        indice,
        tipo,
        enunciado,
        opciones,
        obligatoria,
        ayuda,
        minChars === "" ? null : parseInt(minChars, 10),
        minOps === "" ? null : parseInt(minOps, 10)
    );
    if (!res.ok) {
        mostrarAlerta(`alerta-edit-${indice}`, res.mensaje, "error");
        return;
    }
    preguntaEditandoIndice = null;
    aplicarEstado(res.estado, false);
    mostrarAlerta("alerta-cabecera-encuesta", res.mensaje, "ok");
}

async function borrarPregunta(encuestaId, indice) {
    guardarBorradorPreguntaActual();
    const res = await window.pywebview.api.eliminar_pregunta(encuestaId, indice);
    preguntaEditandoIndice = null;
    aplicarEstado(res.estado, false);
    mostrarAlerta("alerta-cabecera-encuesta", res.mensaje, res.ok ? "ok" : "error");
}

// Al crear una seccion conserva intacto todo lo escrito en Agregar pregunta y preselecciona la seccion nueva si estaba en Sin seccion
async function crearSeccion(encuestaId) {
    guardarBorradorPreguntaActual();
    const titulo = document.getElementById("sec-titulo").value;
    const padre = document.getElementById("sec-padre").value;
    const res = await window.pywebview.api.crear_seccion(
        encuestaId,
        titulo,
        padre === "" ? null : parseInt(padre, 10)
    );
    if (!res.ok) {
        mostrarAlerta("alerta-crear-seccion", res.mensaje, "error");
        return;
    }
    if (borradoresPregunta[encuestaId] && borradoresPregunta[encuestaId].seccion === "" && res.seccion_indice !== null) {
        borradoresPregunta[encuestaId].seccion = String(res.seccion_indice);
    }
    aplicarEstado(res.estado, false);
    mostrarAlerta("alerta-crear-seccion", res.mensaje, "ok");
}

async function agregarPregunta(encuestaId) {
    guardarBorradorPreguntaActual();
    const b = borradoresPregunta[encuestaId] || {};
    const opciones = (b.opciones || "").split(",").map((o) => o.trim()).filter(Boolean);

    const res = await window.pywebview.api.agregar_pregunta(
        encuestaId,
        b.tipo || "seleccion_unica",
        b.enunciado || "",
        opciones,
        b.seccion === "" || b.seccion === undefined ? null : parseInt(b.seccion, 10),
        Boolean(b.obligatoria),
        b.ayuda || "",
        b.minChars === "" || b.minChars === undefined ? null : parseInt(b.minChars, 10),
        b.minOps === "" || b.minOps === undefined ? null : parseInt(b.minOps, 10)
    );

    if (!res.ok) {
        mostrarAlerta("alerta-agregar-pregunta", res.mensaje, "error");
        return;
    }

    // Solo cuando se agrega con exito se limpian los campos de esa pregunta manteniendo la ubicacion elegida
    borradoresPregunta[encuestaId] = {
        tipo: b.tipo || "seleccion_unica",
        seccion: b.seccion || "",
        enunciado: "",
        opciones: "",
        ayuda: "",
        obligatoria: false,
        minChars: "",
        minOps: "",
    };
    aplicarEstado(res.estado, false);
    mostrarAlerta("alerta-agregar-pregunta", res.mensaje, "ok");
}

async function duplicarEncuesta(encuestaId) {
    guardarBorradorPreguntaActual();
    const res = await window.pywebview.api.duplicar_encuesta(encuestaId);
    if (res.ok && res.encuesta_id) {
        encuestaSeleccionadaId = res.encuesta_id;
        mensajeProxyDetalle = "";
    }
    aplicarEstado(res.estado, false);
    mostrarAlerta("alerta-cabecera-encuesta", res.mensaje, res.ok ? "ok" : "error");
}

async function publicarEncuesta(encuestaId) {
    guardarBorradorPreguntaActual();
    const res = await window.pywebview.api.publicar_encuesta(encuestaId);
    aplicarEstado(res.estado, false);
    mostrarAlerta("alerta-cabecera-encuesta", res.mensaje, res.ok ? "ok" : "error");
}

async function cerrarEncuesta(encuestaId) {
    const res = await window.pywebview.api.cerrar_encuesta(encuestaId);
    aplicarEstado(res.estado, false);
    mostrarAlerta("alerta-cabecera-encuesta", res.mensaje, res.ok ? "ok" : "error");
}

async function reabrirEncuesta(encuestaId) {
    const res = await window.pywebview.api.reabrir_encuesta(encuestaId);
    aplicarEstado(res.estado, false);
    mostrarAlerta("alerta-cabecera-encuesta", res.mensaje, res.ok ? "ok" : "error");
}

async function copiarTokenEncuesta(token) {
    const ok = await copiarTextoPortapapeles(token);
    const btn = document.getElementById("btn-copiar-token");
    if (btn && ok) {
        const original = btn.innerHTML;
        btn.textContent = "¡Token copiado!";
        setTimeout(() => {
            if (document.getElementById("btn-copiar-token")) {
                document.getElementById("btn-copiar-token").innerHTML = original;
            }
        }, 1600);
    }
}

function irAResponderConToken(token) {
    document.getElementById("input-token-buscar").value = token;
    cambiarVista("responder");
    cargarEncuestaPorToken();
}

function renderizarTokensRapidos() {
    const cont = document.getElementById("tokens-rapidos");
    if (!cont) {
        return;
    }
    const publicadas = estadoApp.encuestas.filter((e) => e.estado === "Publicada" && e.token);
    if (!publicadas.length) {
        cont.innerHTML = '<span style="font-size: 11.5px; color: var(--text-muted);">No hay encuestas publicadas todavía.</span>';
        return;
    }
    cont.innerHTML = publicadas
        .map((e) => `<button class="token-chip" onclick="usarTokenRapido('${escaparHtml(e.token)}')">${escaparHtml(e.titulo)}: ${escaparHtml(e.token)}</button>`)
        .join("");
}

function usarTokenRapido(token) {
    document.getElementById("input-token-buscar").value = token;
    cargarEncuestaPorToken();
}

async function cargarEncuestaPorToken() {
    const token = document.getElementById("input-token-buscar").value.trim();
    const res = await window.pywebview.api.buscar_por_token(token);
    const cont = document.getElementById("formulario-responder-contenedor");
    if (!res.ok) {
        if (res.estado) {
            aplicarEstado(res.estado, false);
        }
        encuestaRespondiendo = null;
        respuestasSeleccionadas = {};
        cont.innerHTML = "";
        mostrarAlerta("alerta-responder-busqueda", res.mensaje, "error");
        return;
    }
    mostrarAlerta("alerta-responder-busqueda", "", "");
    encuestaRespondiendo = res.encuesta;
    respuestasSeleccionadas = {};
    responderAnonimo = false;
    renderizarFormularioRespuesta(res.encuesta);
}

// Controles de respuesta y escala visual 1 a 5
function renderizarEscalaWii(nodo) {
    const slots = ESCALA_WII_NIVELES
        .map((info) => `
            <div class="wii-slot" id="wii-slot-${nodo.indice}-${info.valor}" onmousedown="event.preventDefault()" onclick="elegirEscalaWii(${nodo.indice}, ${info.valor}, ${nodo.es_obligatoria})">
                <div class="wii-pawn-wrap">${crearSvgMunecoAero(info.paleta, 34, 36)}</div>
                <span class="wii-slot-num">${info.valor}</span>
            </div>
        `)
        .join("");

    return `
        <div class="wii-scale-stage">
            <div class="wii-buddies-row">${slots}</div>
            <div class="wii-scale-footer">
                <span>1: Nada satisfecho &bull; 5: Muy satisfecho</span>
                <span class="wii-readout-pill" id="wii-readout-${nodo.indice}">0/5 · Sin seleccionar</span>
            </div>
        </div>
    `;
}

function elegirEscalaWii(indicePregunta, valor, esObligatoria) {
    const actual = respuestasSeleccionadas[indicePregunta] || "";
    if (!esObligatoria && String(actual) === String(valor)) {
        respuestasSeleccionadas[indicePregunta] = "";
    } else {
        respuestasSeleccionadas[indicePregunta] = String(valor);
    }
    const elegido = respuestasSeleccionadas[indicePregunta] ? parseInt(respuestasSeleccionadas[indicePregunta], 10) : 0;
    for (let n = 1; n <= 5; n++) {
        const slot = document.getElementById(`wii-slot-${indicePregunta}-${n}`);
        if (slot) {
            slot.classList.toggle("lit", elegido > 0 && n <= elegido);
        }
    }
    const readout = document.getElementById(`wii-readout-${indicePregunta}`);
    if (readout) {
        if (elegido === 0) {
            readout.textContent = "0/5 · Sin seleccionar";
        } else {
            const info = ESCALA_WII_NIVELES[elegido - 1];
            readout.textContent = `${elegido}/5 · ${info.etiqueta}`;
        }
    }
}

function elegirUnicaRespuesta(indicePregunta, valorOpcion, esObligatoria) {
    const actual = respuestasSeleccionadas[indicePregunta] || "";
    if (!esObligatoria && actual === String(valorOpcion)) {
        respuestasSeleccionadas[indicePregunta] = "";
    } else {
        respuestasSeleccionadas[indicePregunta] = String(valorOpcion);
    }
    document.querySelectorAll(`[data-q-unica="${indicePregunta}"]`).forEach((el) => {
        el.classList.toggle("selected", el.getAttribute("data-val") === respuestasSeleccionadas[indicePregunta]);
    });
}

function alternarMultipleRespuesta(indicePregunta, valorOpcion) {
    const actual = Array.isArray(respuestasSeleccionadas[indicePregunta])
        ? [...respuestasSeleccionadas[indicePregunta]]
        : [];
    const strVal = String(valorOpcion);
    const pos = actual.indexOf(strVal);
    if (pos >= 0) {
        actual.splice(pos, 1);
    } else {
        actual.push(strVal);
    }
    respuestasSeleccionadas[indicePregunta] = actual;
    document.querySelectorAll(`[data-q-multi="${indicePregunta}"]`).forEach((el) => {
        el.classList.toggle("selected", actual.includes(el.getAttribute("data-val")));
    });
}

function renderizarBloqueRespuesta(nodos, nivel) {
    return nodos
        .map((nodo) => {
            if (nodo.clase === "seccion") {
                const etiqueta = nivel > 0 ? "Subsección" : "Sección";
                return `
                    <div class="respond-section-header" style="margin-left: ${nivel * 14}px;">
                        ${etiqueta}: ${escaparHtml(nodo.titulo)} (${nodo.directas} pregunta(s))
                    </div>
                    ${renderizarBloqueRespuesta(nodo.elementos, nivel + 1)}
                `;
            }

            let controlHtml = "";
            if (nodo.tipo === "Selección única") {
                controlHtml = `
                    <div class="choice-row" style="margin-top: 9px;">
                        ${nodo.opciones
                            .map((op, i) => `
                                <div class="aero-option-pill" data-q-unica="${nodo.indice}" data-val="${i + 1}" onmousedown="event.preventDefault()" onclick="elegirUnicaRespuesta(${nodo.indice}, ${i + 1}, ${nodo.es_obligatoria})">
                                    <span class="aero-radio-dot"></span>
                                    <span>${escaparHtml(op)}</span>
                                </div>
                            `)
                            .join("")}
                    </div>
                `;
            } else if (nodo.tipo === "Opción múltiple") {
                controlHtml = `
                    <div class="choice-row" style="margin-top: 9px;">
                        ${nodo.opciones
                            .map((op, i) => `
                                <div class="aero-option-pill" data-q-multi="${nodo.indice}" data-val="${i + 1}" onmousedown="event.preventDefault()" onclick="alternarMultipleRespuesta(${nodo.indice}, ${i + 1})">
                                    <span class="aero-check-box">&#10003;</span>
                                    <span>${escaparHtml(op)}</span>
                                </div>
                            `)
                            .join("")}
                    </div>
                `;
            } else if (nodo.tipo.startsWith("Escala")) {
                controlHtml = renderizarEscalaWii(nodo);
            } else {
                controlHtml = `<input type="text" id="resp-q-${nodo.indice}" class="aero-input" style="margin-top: 9px;" placeholder="Escribe tu respuesta">`;
            }

            const notas = [];
            if (nodo.ayuda) {
                notas.push(`Ayuda: ${escaparHtml(nodo.ayuda)}`);
            }
            if (nodo.min_caracteres) {
                notas.push(`Mínimo ${nodo.min_caracteres} caracteres`);
            }
            if (nodo.min_opciones) {
                notas.push(`Mínimo ${nodo.min_opciones} opciones`);
            }
            if (!nodo.es_obligatoria) {
                notas.push("Opcional");
            }

            return `
                <div class="respond-question-card" id="card-q-${nodo.indice}" style="margin-left: ${nivel * 14}px;">
                    <div style="font-size: 13.5px; font-weight: 800; color: var(--aqua-deep); display: flex; align-items: center; gap: 8px; flex-wrap: wrap;">
                        <span>P${nodo.numero}. ${escaparHtml(nodo.enunciado)}</span>
                        ${nodo.es_obligatoria ? '<span class="pill obligatoria">Obligatoria</span>' : ""}
                    </div>
                    <div style="font-size: 11.5px; color: var(--text-muted); margin-top: 3px;">${notas.join(" | ")}</div>
                    ${controlHtml}
                </div>
            `;
        })
        .join("");
}

function renderizarFormularioRespuesta(enc) {
    const cont = document.getElementById("formulario-responder-contenedor");
    const bloquePrivacidad = enc.privacidad === "nombre_obligatorio"
        ? `
            <div class="field-group">
                <label>Tu nombre (obligatorio en esta encuesta) *</label>
                <input type="text" id="resp-nombre" class="aero-input" placeholder="Escribe tu nombre">
            </div>
        `
        : `
            <div class="field-group">
                <div class="aero-option-pill" id="resp-anonimo-pill" style="width: fit-content;" onmousedown="event.preventDefault()" onclick="alternarNombreAnonimo()">
                    <span class="aero-check-box">&#10003;</span>
                    <span>Responder de forma anónima</span>
                </div>
            </div>
            <div class="field-group" id="grupo-resp-nombre">
                <label>Tu nombre</label>
                <input type="text" id="resp-nombre" class="aero-input" placeholder="Escribe tu nombre">
            </div>
        `;

    cont.innerHTML = `
        <div class="glass-card">
            <div class="card-gloss-title">${escaparHtml(enc.titulo)}</div>
            ${enc.descripcion ? `<p style="font-size: 12.5px; color: var(--text-muted); margin-bottom: 12px;">${escaparHtml(enc.descripcion)}</p>` : ""}
            ${renderizarBloqueRespuesta(enc.arbol, 0)}
            <div style="margin-top: 16px; padding-top: 14px; border-top: 1px solid rgba(0, 132, 198, 0.25);">
                ${bloquePrivacidad}
                <button class="gel-btn primary" onclick="enviarRespuesta()">Enviar respuestas</button>
                <div id="alerta-enviar-respuesta" class="aero-alert"></div>
            </div>
        </div>
    `;
}

function alternarNombreAnonimo() {
    responderAnonimo = !responderAnonimo;
    document.getElementById("resp-anonimo-pill")?.classList.toggle("selected", responderAnonimo);
    document.getElementById("grupo-resp-nombre")?.classList.toggle("hidden", responderAnonimo);
}

function recolectarEntradasRespuesta(nodos, mapaEntradas) {
    nodos.forEach((nodo) => {
        if (nodo.clase === "seccion") {
            recolectarEntradasRespuesta(nodo.elementos, mapaEntradas);
            return;
        }
        if (nodo.tipo === "Selección única" || nodo.tipo.startsWith("Escala")) {
            mapaEntradas[nodo.indice] = respuestasSeleccionadas[nodo.indice] || "";
        } else if (nodo.tipo === "Opción múltiple") {
            const lista = respuestasSeleccionadas[nodo.indice] || [];
            mapaEntradas[nodo.indice] = Array.isArray(lista) ? lista.join(",") : "";
        } else {
            const input = document.getElementById(`resp-q-${nodo.indice}`);
            mapaEntradas[nodo.indice] = input ? input.value : "";
        }
    });
}

async function enviarRespuesta() {
    if (!encuestaRespondiendo) {
        return;
    }
    document.querySelectorAll(".respond-question-card.has-error").forEach((c) => c.classList.remove("has-error"));

    const mapaEntradas = {};
    recolectarEntradasRespuesta(encuestaRespondiendo.arbol, mapaEntradas);
    const entradas = [];
    for (let i = 0; i < encuestaRespondiendo.total_preguntas; i++) {
        entradas.push(mapaEntradas[i] ?? "");
    }

    const inputNombre = document.getElementById("resp-nombre");
    const nombre = inputNombre ? inputNombre.value : "";

    const res = await window.pywebview.api.enviar_respuesta(
        encuestaRespondiendo.token,
        entradas,
        nombre,
        responderAnonimo
    );
    aplicarEstado(res.estado, false);
    if (!res.ok) {
        mostrarAlerta("alerta-enviar-respuesta", res.mensaje, "error");
        if (typeof res.indice_error === "number") {
            const card = document.getElementById(`card-q-${res.indice_error}`);
            if (card) {
                card.classList.add("has-error");
            }
        }
        return;
    }
    encuestaRespondiendo = null;
    respuestasSeleccionadas = {};
    document.getElementById("formulario-responder-contenedor").innerHTML = "";
    mostrarAlerta("alerta-responder-busqueda", res.mensaje, "ok");
}

// Resultados protegidos por Proxy y ventanas Aero divididas para CSV y JSON
function renderizarSelectorResultados() {
    const select = document.getElementById("select-encuesta-resultados");
    if (!select) {
        return;
    }
    const valorPrevio = select.value;
    const analizables = estadoApp.encuestas.filter((e) => e.permite_analizar);
    if (!analizables.length) {
        select.innerHTML = '<option value="">Sin encuestas publicadas o cerradas</option>';
        return;
    }
    select.innerHTML = analizables
        .map((e) => `<option value="${escaparHtml(e.id)}">${escaparHtml(e.titulo)} [${escaparHtml(e.estado)}] (${e.total_respuestas} resp. | Creador: ${escaparHtml(e.creador)})</option>`)
        .join("");
    if (analizables.some((e) => e.id === valorPrevio)) {
        select.value = valorPrevio;
    }
}

function limpiarExportaciones() {
    ordenExportaciones = [];
    datosExportaciones = {};
    renderizarEscenarioExportaciones();
}

function alCambiarEncuestaResultados() {
    limpiarPanelesResultados();
}

// Patron Strategy: estrategia de analisis elegida en el selector de Resultados
function estrategiaSeleccionada() {
    const select = document.getElementById("select-estrategia-analisis");
    return select ? select.value : "estadistica";
}

// Al cambiar de estrategia se limpian exportaciones previas y se refresca el reporte si ya estaba visible
function alCambiarEstrategia() {
    limpiarExportaciones();
    mostrarAlerta("alerta-resultados", "", "");
    if (encuestaResultadosActiva) {
        cargarResultados();
    }
}

async function cargarResultados() {
    const encuestaId = document.getElementById("select-encuesta-resultados").value;
    if (!encuestaId) {
        limpiarPanelesResultados();
        mostrarAlerta("alerta-resultados", "No hay encuestas publicadas para analizar.", "error");
        return;
    }

    const res = await window.pywebview.api.analizar_encuesta(encuestaId, estrategiaSeleccionada());
    aplicarEstado(res.estado, false);
    if (!res.ok) {
        limpiarPanelesResultados();
        mostrarAlerta("alerta-resultados", res.mensaje, "error");
        return;
    }
    if (encuestaResultadosActiva !== encuestaId) {
        limpiarExportaciones();
    }
    encuestaResultadosActiva = encuestaId;
    mostrarAlerta("alerta-resultados", "", "");
    renderizarReporteVisual(res.datos);
    document.getElementById("barra-exportar-inferior").classList.remove("hidden");
}

function renderizarReporteVisual(datos) {
    const panel = document.getElementById("panel-resultados-visual");
    if (datos.total_participantes === 0) {
        panel.innerHTML = `
            <div class="glass-card">
                <div class="card-gloss-title">${escaparHtml(datos.titulo)}</div>
                <p style="font-size: 13px; color: var(--text-muted);">Total de participantes: 0. Aún no hay respuestas registradas para analizar.</p>
            </div>
        `;
        return;
    }

    const resultado = datos.resultado_estrategia || {};
    if (datos.estrategia === "por_participante" && Array.isArray(resultado.participantes)) {
        const tarjetasParticipantes = resultado.participantes
            .map((item) => {
                const clasePill = item.es_anonimo ? "borrador" : "publicada";
                const filas = item.respuestas
                    .map((r) => `
                        <div class="tree-question">
                            <div><strong>P${r.numero}.</strong> ${escaparHtml(r.enunciado)} <span style="font-size: 11px; color: var(--text-muted);">[${escaparHtml(r.tipo)}]</span></div>
                            <div class="tree-question-sub" style="margin-top: 5px; font-weight: 700; color: ${r.omitida ? "var(--text-muted)" : "var(--aqua-deep)"};">
                                Respuesta: ${escaparHtml(r.texto)}
                            </div>
                        </div>
                    `)
                    .join("");
                return `
                    <div class="glass-card">
                        <div class="card-gloss-title" style="display: flex; justify-content: space-between; align-items: center; gap: 10px;">
                            <span>Participante #${item.numero}: ${escaparHtml(item.participante)}</span>
                            <span style="display: inline-flex; align-items: center; gap: 8px;">
                                <span class="pill ${clasePill}">${item.es_anonimo ? "Anónimo" : "Con nombre"}</span>
                                <span style="font-size: 11px; font-weight: 600; color: var(--text-muted);">${escaparHtml(item.fecha_hora)}</span>
                            </span>
                        </div>
                        ${filas}
                    </div>
                `;
            })
            .join("");

        panel.innerHTML = `
            <div class="glass-card">
                <div style="display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 8px;">
                    <h3 style="font-size: 16.5px; font-weight: 800; color: var(--aqua-deep);">${escaparHtml(datos.titulo)}</h3>
                    <span class="pill publicada">Resultados por participante: ${datos.total_participantes}</span>
                </div>
            </div>
            ${tarjetasParticipantes}
        `;
        return;
    }

    const preguntasHtml = datos.preguntas
        .map((p) => {
            let cuerpo = "";
            if (p.analisis === "opciones") {
                cuerpo = p.opciones
                    .map((item) => `
                        <div class="bar-row">
                            <span>${escaparHtml(item.opcion)}</span>
                            <div class="bar-track"><div class="bar-fill" style="width: ${item.porcentaje}%;"></div></div>
                            <span style="text-align: right; font-weight: 800; color: var(--aqua-deep);">${item.cantidad} (${item.porcentaje}%)</span>
                        </div>
                    `)
                    .join("");
            } else if (p.analisis === "escala") {
                const est = p.estadisticas;
                if (est.media === null) {
                    cuerpo = '<p style="font-size: 12.5px; color: var(--text-muted);">Sin respuestas registradas.</p>';
                } else {
                    const barrasEscala = (p.frecuencias || [])
                        .map((f) => `
                            <div class="bar-row">
                                <span>Puntuación ${f.valor}</span>
                                <div class="bar-track"><div class="bar-fill" style="width: ${f.porcentaje}%;"></div></div>
                                <span style="text-align: right; font-weight: 800; color: var(--aqua-deep);">${f.cantidad} (${f.porcentaje}%)</span>
                            </div>
                        `)
                        .join("");
                    cuerpo = `
                        ${barrasEscala}
                        <div class="stats-strip" style="margin-top: 12px;">
                            <div class="stat-tile"><strong>${est.media}</strong><span>Media</span></div>
                            <div class="stat-tile"><strong>${est.mediana}</strong><span>Mediana</span></div>
                            <div class="stat-tile"><strong>${escaparHtml(est.moda.join(", "))}</strong><span>Moda</span></div>
                        </div>
                    `;
                }
            } else {
                if (!p.respuestas.length) {
                    cuerpo = '<p style="font-size: 12.5px; color: var(--text-muted);">Sin respuestas registradas.</p>';
                } else {
                    cuerpo = p.respuestas
                        .map((txt) => `<div class="tree-question">${escaparHtml(txt)}</div>`)
                        .join("");
                }
            }

            return `
                <div class="glass-card">
                    <div class="card-gloss-title">P${p.numero}. ${escaparHtml(p.enunciado)} [${escaparHtml(p.tipo)}]</div>
                    ${cuerpo}
                </div>
            `;
        })
        .join("");

    panel.innerHTML = `
        <div class="glass-card">
            <div style="display: flex; justify-content: space-between; align-items: center;">
                <h3 style="font-size: 16.5px; font-weight: 800; color: var(--aqua-deep);">${escaparHtml(datos.titulo)}</h3>
                <span class="pill publicada">Total de participantes: ${datos.total_participantes}</span>
            </div>
        </div>
        ${preguntasHtml}
    `;
}

// Exporta CSV o JSON segun la estrategia activa sin forzar el analisis visual previo
async function exportarResultados(formato) {
    const encuestaId = document.getElementById("select-encuesta-resultados").value;
    if (!encuestaId) {
        mostrarAlerta("alerta-resultados", "No hay encuestas publicadas para exportar.", "error");
        return;
    }

    const estrategia = estrategiaSeleccionada();
    const res = await window.pywebview.api.exportar_reporte(encuestaId, formato, estrategia);
    aplicarEstado(res.estado, false);
    if (!res.ok) {
        mostrarAlerta("alerta-resultados", res.mensaje, "error");
        return;
    }

    mostrarAlerta("alerta-resultados", res.mensaje, "ok");
    const clave = res.clave;
    datosExportaciones[clave] = {
        formato: res.formato,
        estrategiaNombre: res.estrategia_nombre || "",
        contenido: res.contenido,
    };
    if (!ordenExportaciones.includes(clave)) {
        ordenExportaciones.push(clave);
    }
    renderizarEscenarioExportaciones();

    const stage = document.getElementById("contenedor-exportaciones");
    if (stage) {
        stage.scrollIntoView({ behavior: "smooth", block: "nearest" });
    }
}

function renderizarEscenarioExportaciones() {
    const stage = document.getElementById("contenedor-exportaciones");
    if (!stage) {
        return;
    }
    if (!ordenExportaciones.length) {
        stage.innerHTML = "";
        stage.className = "exports-stage hidden";
        return;
    }

    stage.className = ordenExportaciones.length > 1 ? "exports-stage split" : "exports-stage";
    stage.innerHTML = ordenExportaciones
        .map((clave) => {
            const item = datosExportaciones[clave];
            const sufijo = item.estrategiaNombre ? ` · ${item.estrategiaNombre}` : "";
            return `
                <div class="aero-export-window" id="ventana-export-${escaparHtml(clave)}">
                    <div class="aero-export-titlebar">
                        <span class="aero-export-title">Salida ${escaparHtml(item.formato)}${escaparHtml(sufijo)}</span>
                        <button class="gel-btn secondary compact" id="btn-copy-${escaparHtml(clave)}" onclick="copiarSalidaFormato('${escaparHtml(clave)}')">&#128203; Copiar ${escaparHtml(item.formato)}</button>
                    </div>
                    <pre class="aero-export-body">${escaparHtml(item.contenido)}</pre>
                </div>
            `;
        })
        .join("");
}

async function copiarSalidaFormato(clave) {
    const item = datosExportaciones[clave];
    if (!item) {
        return;
    }
    const ok = await copiarTextoPortapapeles(item.contenido);
    const btn = document.getElementById(`btn-copy-${clave}`);
    if (btn && ok) {
        const original = btn.innerHTML;
        btn.textContent = "¡Copiado!";
        setTimeout(() => {
            if (document.getElementById(`btn-copy-${clave}`)) {
                document.getElementById(`btn-copy-${clave}`).innerHTML = original;
            }
        }, 1500);
    }
}
