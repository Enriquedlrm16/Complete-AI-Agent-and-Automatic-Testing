# 📋 Documentación — `test_stratgen_agent.py`

Test automatizado con Selenium para [StratGen Agent](https://huggingface.co/spaces/Enriquedlrm/StratGen_Agent/), un agente estratégico multi-modelo desplegado en Hugging Face con Gradio.

---

## 📦 Requisitos previos

```bash
pip install selenium webdriver-manager
```

> No es necesario descargar ni instalar ChromeDriver manualmente. El script lo gestiona automáticamente con `webdriver-manager`.

---

## ▶️ Cómo ejecutar

```bash
python test_stratgen_agent.py
```

- Se abrirá Chrome automáticamente y el script conducirá toda la conversación solo.
- Los logs se muestran en tiempo real en la terminal **y** se guardan en `test_stratgen.log`.
- **Punto de fuga:** pulsa `Ctrl+C` en cualquier momento para cerrar el navegador y terminar el proceso limpiamente.

---

## 🗺️ Estructura general del script

```
test_stratgen_agent.py
│
├── Configuración inicial
│   ├── Logging (terminal + fichero)
│   ├── Selectores CSS confirmados
│   └── Base de conocimiento de Nestlé
│
├── Motor conversacional
│   └── detectar_respuesta()   ← cerebro del test
│
├── Control del navegador
│   ├── crear_driver()
│   ├── cambiar_a_iframe_gradio()
│   └── navegador_sigue_abierto()
│
├── Interacción con Gradio
│   ├── enviar_mensaje()
│   ├── obtener_mensajes_bot()
│   └── contar_filas_bot()
│
├── Gestión de tiempos de espera
│   ├── esperar_respuesta_bot()    ← respuestas normales
│   └── esperar_plan_completo()    ← generación del plan (hasta 10 min)
│
├── Fase final
│   └── esperar_cierre_manual()    ← mantiene el navegador abierto para descargas
│
└── ejecutar_test()                ← función principal que lo orquesta todo
```

---

## 🔑 Selectores CSS

Identificados inspeccionando el DOM real de la app mediante un diagnóstico automático (`dom_diagnostics.log`). Son fijos y directos, sin heurísticas:

| Elemento | Selector | Descripción |
|---|---|---|
| Área de texto | `textarea.svelte-1hguek3` | Campo donde el usuario escribe |
| Botón enviar | `button.send-btn` | Botón "Enviar ➤" |
| Mensajes del bot | `span.md.chatbot` | Texto renderizado de cada respuesta |
| Filas del bot | `div.bot-row` | Contenedor de cada burbuja del bot |

> ⚠️ Si la app actualiza su versión de Gradio, estos selectores pueden cambiar. En ese caso, basta con volver a ejecutar el diagnóstico DOM y actualizar las cuatro constantes `SEL_*` al inicio del script.

---

## 🧠 Motor conversacional — `detectar_respuesta()`

Es la función más importante del script. En lugar de enviar respuestas en orden fijo, **analiza cada mensaje del agente** y decide qué responder en función de dos cosas:

1. **`estado["fase"]`** — en qué etapa del diálogo estamos.
2. **Keywords** — palabras clave presentes en el mensaje del agente.

### Fases y transiciones

```
empresa → areas → objetivos ─┐
                              ├─► (repite por cada área)
                         desafios ─┘
                              │
                         info_extra
                              │
                         confirmacion
                              │
                             fin ──► generación del plan
```

| Fase | El agente pregunta por... | El script responde |
|---|---|---|
| `empresa` | nombre de la empresa | `"Nestlé"` |
| `areas` | áreas / departamentos | `"Alimentación, Marketing, Operaciones"` |
| `objetivos` | objetivo del área actual | objetivo del área correspondiente |
| `desafios` | desafío/reto del área actual | desafío del área → avanza a la siguiente |
| `info_extra` | más detalles o datos concretos | bloque completo de información adicional |
| `confirmacion` | confirmación para proceder | `"Sí, confirmar."` |
| `fin` | — | espera el plan generado |

### Atajo global de confirmación

Independientemente de la fase actual, si el agente dice literalmente **"Escribe confirmar para lanzar..."**, el script lo detecta y envía la confirmación de inmediato, saltando cualquier fase intermedia pendiente. Esto resuelve el caso en que el agente consolida todas las áreas y pide confirmación directamente sin seguir el flujo pregunta a pregunta.

```python
if any(p in msg for p in ["escribe confirmar", "escribir confirmar", ...]):
    estado["fase"] = "fin"
    return CONFIRMACION
```

### Fallbacks

Si el agente hace una pregunta que no contiene ninguna keyword reconocida pero el estado indica que estamos en `objetivos` o `desafios`, el script responde igualmente con el dato que toca y avanza el estado. Esto evita quedarse bloqueado ante pequeñas variaciones en la formulación del agente.

---

## ✉️ Envío de mensajes — `enviar_mensaje()`

Gradio está construido con **Svelte**, lo que significa que `send_keys()` de Selenium no es suficiente: el framework no detecta el cambio de valor y el botón de enviar queda deshabilitado.

La solución es inyectar el texto vía JavaScript usando el setter nativo del prototipo de `HTMLTextAreaElement` y disparar los eventos `input` y `change` manualmente:

```javascript
const setter = Object.getOwnPropertyDescriptor(
    window.HTMLTextAreaElement.prototype, 'value'
).set;
setter.call(el, texto);
el.dispatchEvent(new Event('input', {bubbles: true}));
el.dispatchEvent(new Event('change', {bubbles: true}));
```

Si la inyección JS no funciona (valor vacío tras la inyección), el script cae en un fallback con `send_keys()` como segunda opción. El envío se realiza con un click JS en `button.send-btn`, y si tampoco funciona, con `Keys.RETURN` en el textarea.

---

## ⏳ Gestión de tiempos de espera

### Respuestas normales — `esperar_respuesta_bot()`

Timeout de **3 minutos**. Funciona en dos fases:

1. Espera a que el número de filas del bot aumente (nueva burbuja aparece).
2. Espera a que el texto del último mensaje se estabilice: si el contenido no cambia en **3 comprobaciones consecutivas** (cada 2 segundos), considera que el streaming terminó.

### Generación del plan — `esperar_plan_completo()`

Timeout de **10 minutos** (el plan puede ser extenso). Igual que el anterior pero:
- Comprueba cada **3 segundos** en lugar de 2.
- Requiere **4 comprobaciones estables** en lugar de 3, para evitar cortar el plan si el agente hace pausas largas entre secciones.
- Emite un log de progreso cada 30 segundos para que el usuario sepa que el proceso sigue vivo.

---

## 🔒 Control del navegador

### `navegador_sigue_abierto()`

Comprueba en cada ciclo si el navegador sigue abierto llamando a `driver.window_handles`. Si el usuario cerró Chrome manualmente, Selenium lanza `WebDriverException`, que se captura y devuelve `False`. Esta comprobación se realiza en todos los bucles de espera.

### `esperar_cierre_manual()`

Una vez generado el plan, el script **no cierra el navegador automáticamente**. En su lugar entra en este bucle y muestra en terminal:

```
████████████████████████████████████████████████████████████
█   ✅  PLAN GENERADO — DESCARGA TUS ARCHIVOS             █
█   Cierra el navegador cuando hayas terminado            █
█   para finalizar el test.                               █
████████████████████████████████████████████████████████████
```

El script termina cuando el usuario cierra Chrome o pulsa `Ctrl+C`.

---

## 🧵 Hilo de teclado — `_keyboard_watcher()`

Se lanza como hilo demonio al inicio. Escucha `KeyboardInterrupt` (Ctrl+C) y activa el flag `_abort`, que es comprobado en todos los bucles del script. Cuando se activa, el flujo principal sale limpiamente, cierra el driver y termina el proceso con `sys.exit(0)`.

---

## 📁 Archivos generados

| Archivo | Contenido |
|---|---|
| `test_stratgen.log` | Log completo de la sesión con timestamps |
| `dom_diagnostics.log` | Snapshot del DOM de Gradio (textareas, botones, mensajes) |
| `error_screenshot.png` | Captura de pantalla automática si ocurre un error inesperado |

---

## 🔧 Personalización rápida

| Qué cambiar | Dónde |
|---|---|
| Empresa o datos de Nestlé | Constantes `EMPRESA`, `AREAS`, `OBJETIVOS`, `DESAFIOS`, `INFO_ADICIONAL` |
| Añadir más áreas | Añadir entradas en `AREAS`, `OBJETIVOS` y `DESAFIOS` |
| Timeout del plan | Parámetro `timeout` en `esperar_plan_completo()` (por defecto 600s) |
| Modo sin ventana | Descomentar `options.add_argument("--headless=new")` en `crear_driver()` |
| Selectores CSS | Constantes `SEL_*` al inicio del script |
