<h1 align="center">Aero Survey</h1>

---

<p align="center">
  <img src="survey_platform/ui/assets/logo.svg" alt="Aero Survey Logo" width="220">
</p>

<p align="center">
  <strong>Plataforma de encuestas con análisis de resultados e interfaz de escritorio estilo Frutiger Aero.</strong>
</p>

<p align="center">
  Una plataforma interactiva en Python diseñada para la creación, gestión, publicación, cierre y análisis de encuestas, aplicando Programación Orientada a Objetos (POO) y Patrones de Diseño Creacionales, Estructurales y de Comportamiento.
</p>

---

### 🛠️ Arquitectura y Patrones de Diseño

El sistema está estructurado modularmente para resolver el ciclo de vida completo de una encuesta:

#### Patrones Creacionales
- **Builder (`patrones/encuesta_builder.py`):** Permite la construcción paso a paso de la encuesta (título, descripción, privacidad y usuario creador), dejándola inicialmente en estado Borrador.
- **Factory Method (`patrones/pregunta_creator.py`):** Delega la creación de los distintos tipos de preguntas (selección única, opción múltiple, escala 1–5 y texto libre) a creadores concretos, facilitando la incorporación de nuevos tipos.
- **Prototype (`modelos/encuesta.py`):** Implementa la clonación profunda (*deep copy*) de encuestas existentes con todas sus secciones, preguntas, decoradores y opciones, garantizando copias independientes en estado Borrador.
- **Singleton (`patrones/token_generator.py`):** Centraliza la generación de tokens únicos para las encuestas publicadas, asegurando una única instancia global para evitar enlaces duplicados.

#### Patrones Estructurales
- **Composite (`patrones/seccion_composite.py`):** Organiza la encuesta como una estructura de árbol (`Encuesta -> Sección -> Subsección / Pregunta`) mediante la interfaz común `ElementoEncuesta`, permitiendo mostrar, contar y validar de forma uniforme.
- **Decorator (`patrones/pregunta_decorator.py`):** Permite envolver cualquier `Pregunta` con comportamientos combinables en tiempo de ejecución (`Obligatoria`, `ConAyuda` y `ConValidacion`) sin crear múltiples subclases por combinación, habilitando además preguntas opcionales.
- **Proxy (`patrones/encuesta_proxy.py`):** `EncuestaProxy` es un proxy de protección que se interpone entre la interfaz y la encuesta real. Restringe al creador las operaciones sensibles (modificar, renombrar, publicar, cerrar, reabrir, analizar y exportar), bloqueando a cualquier otro usuario.
- **Adapter (`patrones/exportador_adapter.py`):** Adapta los datos del reporte analítico a formatos externos (`ExportadorCSV` y `ExportadorJSON`), respetando la estrategia de análisis activa.

#### Patrones de Comportamiento
- **Strategy (`patrones/analisis_strategy.py`):** Permite cambiar en tiempo de ejecución el algoritmo de análisis de resultados entre **Resumen estadístico** (barras, frecuencias 1–5 y media/mediana/moda sin nombres) y **Resultados por participante** (detalle individual con nombre o `Persona anónima`), reflejándose también en las exportaciones CSV y JSON.
- **State (`patrones/encuesta_state.py`):** Modela el ciclo de vida de la encuesta mediante estados concretos (`EstadoBorrador`, `EstadoPublicada` y `EstadoCerrada`), controlando qué operaciones se permiten en cada fase y habilitando cerrar o reabrir encuestas sin condicionales repetidos.

---

### 📁 Estructura del proyecto

- `modelos/`: Entidades de dominio (`encuesta.py`, `pregunta.py`, `respuesta.py`, `reporte.py`).
- `patrones/`: Implementaciones desacopladas de los patrones de diseño (creacionales, estructurales y de comportamiento).
- `servicios/`: Lógica de negocio y coordinación del sistema (`plataforma.py`).
- `ui/`: Interfaz gráfica de escritorio estilo Frutiger Aero (`index.html`, `styles.css`, `app.js`, `assets/logo.svg`).
- `gui.py`: Punto de entrada de la aplicación de escritorio con `pywebview`.
- `main.py`: Punto de entrada alternativo en modo consola.

---

### ▶️ Cómo ejecutar

Requiere **Python 3.8 o superior** y la librería **`pywebview`** para la interfaz gráfica de escritorio.

```bash
git clone https://github.com/paulmopl2025/-survey_platform.git
cd ./-survey_platform
pip install pywebview
python survey_platform/gui.py
```

Esto abre la aplicación de escritorio **Aero Survey** (crear encuestas, organizar secciones, configurar preguntas con decoradores, editar o eliminar en borrador, duplicar, publicar, cerrar/reabrir, responder mediante token, analizar con estrategias intercambiables, exportar a CSV/JSON y cambiar de usuario).

> También puedes ejecutar la versión clásica en terminal con `python survey_platform/main.py`.
