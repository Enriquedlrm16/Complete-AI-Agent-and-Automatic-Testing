"""
Test automatizado con Selenium para StratGen Agent en Hugging Face
URL: https://huggingface.co/spaces/Enriquedlrm/StratGen_Agent/

PUNTO DE FUGA: Ctrl+C en terminal para cerrar el navegador y salir limpiamente.

Selectores confirmados vía dom_diagnostics.log:
  - Textarea:      textarea.svelte-1hguek3
  - Botón enviar:  button.send-btn
  - Mensajes bot:  span.md.chatbot
  - Filas bot:     div.bot-row
"""

import sys
import time
import threading
import logging
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import (
    TimeoutException, NoSuchElementException, StaleElementReferenceException,
    WebDriverException,
)
from webdriver_manager.chrome import ChromeDriverManager

# ─────────────────────────────────────────────────────────────
# LOGGING
# ─────────────────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler("test_stratgen.log", encoding="utf-8"),
    ],
)
log = logging.getLogger(__name__)

# ─────────────────────────────────────────────────────────────
# SELECTORES (confirmados con dom_diagnostics.log)
# ─────────────────────────────────────────────────────────────
SEL_TEXTAREA   = "textarea.svelte-1hguek3"
SEL_BTN_ENVIAR = "button.send-btn"
SEL_MSG_BOT    = "span.md.chatbot"
SEL_FILA_BOT   = "div.bot-row"

URL = "https://huggingface.co/spaces/Enriquedlrm/StratGen_Agent/"

# ─────────────────────────────────────────────────────────────
# BASE DE CONOCIMIENTO DE NESTLÉ
# ─────────────────────────────────────────────────────────────
EMPRESA = "Nestlé"

AREAS = ["Alimentación", "Marketing", "Operaciones"]

OBJETIVOS = {
    "Alimentación": "Aumentar ventas generales a nivel global",
    "Marketing":    "Aumentar cuota de mercado en Asia",
    "Operaciones":  "Optimizar la cadena de suministro global",
}

DESAFIOS = {
    "Alimentación": "Reducir pérdidas en Latinoamérica derivadas de inflación, tipo de cambio y competencia local de bajo coste",
    "Marketing":    "Generar una campaña competitiva en Asia frente a marcas locales digitales y multinacionales",
    "Operaciones":  "Reducir costes logísticos y dependencia de importaciones en mercados emergentes",
}

INFO_ADICIONAL = (
    "Meta concreta de crecimiento en ventas: crecimiento orgánico global del 6% anual "
    "en los próximos 3 años.\n"
    "Desglose por región: Asia +10% (café, nutrición infantil, petcare), "
    "Europa +3% (confitería, plant-based), Latinoamérica +5% (culinarios, lácteos).\n"
    "Causas de pérdidas en LATAM: costes logísticos, tipo de cambio en ARG y BRA, "
    "inflación, portafolio poco adaptado al canal tradicional, competencia local de bajo coste.\n"
    "Países objetivo Asia: China (café y nutrición clínica), India (lácteos y culinarios), "
    "Indonesia (bebidas RTD), Vietnam (café y confitería).\n"
    "Competencia Asia: China→locales digitales+premium internacionales; "
    "India→locales bajo coste; SEA→multinacionales+marcas blancas.\n"
    "Áreas adicionales para diagnóstico integral: Finanzas, Supply Chain, I+D, "
    "Digital/e-commerce, Recursos Humanos."
)

CONFIRMACION = "Sí, confirmar. Podemos continuar."

# ─────────────────────────────────────────────────────────────
# MOTOR DE DETECCIÓN DE INTENCIÓN
# ─────────────────────────────────────────────────────────────
def detectar_respuesta(mensaje: str, estado: dict) -> str | None:
    msg = mensaje.lower()

    # ── ATAJO GLOBAL: el agente pide explícitamente escribir "confirmar" ──────
    # Captura frases como "escribe confirmar", "escribe 'confirmar'",
    # "escribe confirmar para lanzar", independientemente de la fase actual.
    if any(p in msg for p in ["escribe confirmar", "escribir confirmar", "escribe: confirmar"]):
        log.info("  → Atajo: agente pide 'confirmar' directamente → enviando confirmación.")
        estado["fase"] = "fin"
        return CONFIRMACION

    if estado["fase"] == "empresa":
        if any(k in msg for k in ["empresa", "compañía", "organización", "trabajamos", "nombre"]):
            estado["fase"] = "areas"
            return EMPRESA

    if estado["fase"] == "areas":
        if any(k in msg for k in ["área", "areas", "áreas", "departamento", "unidad", "división", "cuáles"]):
            estado["fase"] = "objetivos"
            estado["area_idx"] = 0
            return ", ".join(AREAS)

    if estado["fase"] == "objetivos":
        idx = estado["area_idx"]
        area = AREAS[idx]
        if any(k in msg for k in ["objetivo", "meta", "busca", "quiere lograr", "pretende"]):
            estado["fase"] = "desafios"
            return OBJETIVOS[area]

    if estado["fase"] == "desafios":
        idx = estado["area_idx"]
        area = AREAS[idx]
        if any(k in msg for k in ["desafío", "reto", "problema", "dificultad", "obstáculo", "challenge"]):
            respuesta = DESAFIOS[area]
            if idx + 1 < len(AREAS):
                estado["area_idx"] += 1
                estado["fase"] = "objetivos"
            else:
                estado["fase"] = "info_extra"
            return respuesta

    if estado["fase"] == "info_extra":
        if any(k in msg for k in [
            "más información", "más info", "más detalles", "ampliar", "detalla",
            "específica", "concreta", "aclarar", "necesito", "podría", "cuéntame",
            "cuantifica", "objetivo", "meta", "crecimiento", "países", "competencia",
        ]):
            estado["fase"] = "confirmacion"
            return INFO_ADICIONAL

    if estado["fase"] == "confirmacion":
        if any(k in msg for k in [
            "confirmar", "confirma", "correcto", "¿es correcto", "¿todo correcto", "adelante",
            "procedo", "generaré", "continuar", "¿continuamos", "¿de acuerdo",
        ]):
            estado["fase"] = "fin"
            return CONFIRMACION

    # Fallbacks por fase si no hay keyword clara
    if estado["fase"] == "objetivos":
        idx = estado["area_idx"]
        area = AREAS[idx]
        log.warning(f"  ⚠️  Fallback objetivos → {area}")
        estado["fase"] = "desafios"
        return OBJETIVOS[area]

    if estado["fase"] == "desafios":
        idx = estado["area_idx"]
        area = AREAS[idx]
        log.warning(f"  ⚠️  Fallback desafios → {area}")
        respuesta = DESAFIOS[area]
        if idx + 1 < len(AREAS):
            estado["area_idx"] += 1
            estado["fase"] = "objetivos"
        else:
            estado["fase"] = "info_extra"
        return respuesta

    log.warning(f"  ⚠️  Sin respuesta para fase='{estado['fase']}' | msg: {mensaje[:150]}")
    return None


def es_plan_terminado(mensaje: str) -> bool:
    """Detecta que el agente ha terminado de generar el plan estratégico completo."""
    msg = mensaje.lower()
    return (
        any(p in msg for p in [
            "estrategia", "informe", "reporte", "diagnóstico", "resumen final",
            "conclusión", "iniciativas", "documentos word", "descargable", "word descargable",
            "puedes descargar", "archivo", "generado",
        ])
        and len(mensaje) > 400
    )

# ─────────────────────────────────────────────────────────────
# PUNTO DE FUGA
# ─────────────────────────────────────────────────────────────
_abort = threading.Event()

def _keyboard_watcher():
    try:
        while not _abort.is_set():
            time.sleep(0.3)
    except KeyboardInterrupt:
        log.warning("⚠️  Ctrl+C detectado.")
        _abort.set()

# ─────────────────────────────────────────────────────────────
# DRIVER
# ─────────────────────────────────────────────────────────────
def crear_driver() -> webdriver.Chrome:
    options = Options()
    # options.add_argument("--headless=new")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    options.add_argument("--disable-gpu")
    options.add_argument("--window-size=1440,900")
    options.add_argument("--lang=es-ES")
    options.add_experimental_option("excludeSwitches", ["enable-logging"])
    return webdriver.Chrome(
        service=Service(ChromeDriverManager().install()),
        options=options,
    )

# ─────────────────────────────────────────────────────────────
# IFRAME
# ─────────────────────────────────────────────────────────────
def cambiar_a_iframe_gradio(driver, timeout=20) -> bool:
    try:
        WebDriverWait(driver, timeout).until(
            EC.frame_to_be_available_and_switch_to_it((By.CSS_SELECTOR, "iframe"))
        )
        log.info("✅ Contexto cambiado al iframe de Gradio.")
        return True
    except TimeoutException:
        log.info("ℹ️  Sin iframe — app carga directamente.")
        return False

# ─────────────────────────────────────────────────────────────
# LECTURA DE MENSAJES
# ─────────────────────────────────────────────────────────────
def obtener_mensajes_bot(driver) -> list:
    try:
        spans = driver.find_elements(By.CSS_SELECTOR, SEL_MSG_BOT)
        textos = [s.text.strip() for s in spans if s.text.strip()]
        if textos:
            return textos
    except (StaleElementReferenceException, Exception):
        pass
    try:
        filas = driver.find_elements(By.CSS_SELECTOR, SEL_FILA_BOT)
        textos = [f.text.strip() for f in filas if f.text.strip()]
        if textos:
            return textos
    except Exception:
        pass
    return []


def contar_filas_bot(driver) -> int:
    try:
        return len(driver.find_elements(By.CSS_SELECTOR, SEL_FILA_BOT))
    except Exception:
        return 0


def navegador_sigue_abierto(driver) -> bool:
    """Devuelve False si el usuario ya cerró la ventana del navegador."""
    try:
        _ = driver.window_handles
        return True
    except WebDriverException:
        return False

# ─────────────────────────────────────────────────────────────
# ENVÍO DE MENSAJES
# ─────────────────────────────────────────────────────────────
def enviar_mensaje(driver, texto: str) -> bool:
    try:
        textarea = WebDriverWait(driver, 10).until(
            EC.element_to_be_clickable((By.CSS_SELECTOR, SEL_TEXTAREA))
        )
    except TimeoutException:
        log.error(f"❌ Textarea no encontrado: {SEL_TEXTAREA}")
        return False

    driver.execute_script("arguments[0].scrollIntoView(true);", textarea)
    textarea.click()
    time.sleep(0.3)

    driver.execute_script("""
        const el = arguments[0];
        const texto = arguments[1];
        const setter = Object.getOwnPropertyDescriptor(
            window.HTMLTextAreaElement.prototype, 'value'
        ).set;
        setter ? setter.call(el, texto) : (el.value = texto);
        el.dispatchEvent(new Event('input', {bubbles: true}));
        el.dispatchEvent(new Event('change', {bubbles: true}));
    """, textarea, texto)
    time.sleep(0.4)

    valor = driver.execute_script("return arguments[0].value;", textarea)
    if not valor:
        log.warning("⚠️  JS injection sin resultado, usando send_keys...")
        textarea.clear()
        for i, linea in enumerate(texto.split("\n")):
            textarea.send_keys(linea)
            if i < texto.count("\n"):
                textarea.send_keys(Keys.SHIFT + Keys.ENTER)
        time.sleep(0.3)

    log.info(f"[USUARIO] {texto[:150]}{'...' if len(texto) > 150 else ''}")

    try:
        boton = WebDriverWait(driver, 10).until(
            EC.element_to_be_clickable((By.CSS_SELECTOR, SEL_BTN_ENVIAR))
        )
        driver.execute_script("arguments[0].scrollIntoView(true);", boton)
        time.sleep(0.2)
        driver.execute_script("arguments[0].click();", boton)
        log.info("  → Enviado vía button.send-btn ✅")
        return True
    except TimeoutException:
        log.warning("⚠️  Botón send-btn no encontrado, usando Keys.RETURN...")

    try:
        textarea = driver.find_element(By.CSS_SELECTOR, SEL_TEXTAREA)
        textarea.send_keys(Keys.RETURN)
        log.info("  → Enviado vía Keys.RETURN.")
        return True
    except Exception as e:
        log.error(f"❌ No se pudo enviar: {e}")
        return False

# ─────────────────────────────────────────────────────────────
# ESPERA DE RESPUESTA
# ─────────────────────────────────────────────────────────────
def esperar_respuesta_bot(driver, n_filas_antes: int, timeout: int = 180) -> str:
    log.info(f"Esperando respuesta (filas bot antes={n_filas_antes})...")
    deadline = time.time() + timeout

    while time.time() < deadline:
        if _abort.is_set():
            raise KeyboardInterrupt
        if not navegador_sigue_abierto(driver):
            raise WebDriverException("Navegador cerrado por el usuario")
        if contar_filas_bot(driver) > n_filas_antes:
            log.info("  → Nueva fila bot detectada")
            break
        time.sleep(1)
    else:
        raise TimeoutException(f"Sin respuesta en {timeout}s")

    # Esperar estabilización del streaming
    log.info("  → Esperando fin de streaming...")
    texto_prev = ""
    iguales = 0
    deadline2 = time.time() + 120

    while time.time() < deadline2:
        if _abort.is_set():
            raise KeyboardInterrupt
        if not navegador_sigue_abierto(driver):
            raise WebDriverException("Navegador cerrado por el usuario")
        msgs = obtener_mensajes_bot(driver)
        texto = msgs[-1] if msgs else ""
        if texto and texto == texto_prev:
            iguales += 1
            if iguales >= 3:
                log.info(f"  → Estabilizado ({len(texto)} chars)")
                return texto
        else:
            iguales = 0
            texto_prev = texto
        time.sleep(2)

    msgs = obtener_mensajes_bot(driver)
    return msgs[-1] if msgs else ""


def esperar_plan_completo(driver, n_filas_antes: int, timeout: int = 600) -> str:
    """
    Versión extendida de esperar_respuesta_bot pensada para la generación
    del plan estratégico, que puede tardar varios minutos.
    Timeout por defecto: 10 minutos.
    """
    log.info(f"⏳ Esperando generación del plan estratégico (timeout={timeout}s)...")
    deadline = time.time() + timeout

    # Fase 1: esperar a que empiece a aparecer contenido nuevo
    while time.time() < deadline:
        if _abort.is_set():
            raise KeyboardInterrupt
        if not navegador_sigue_abierto(driver):
            raise WebDriverException("Navegador cerrado por el usuario")
        if contar_filas_bot(driver) > n_filas_antes:
            log.info("  → El agente ha comenzado a generar el plan...")
            break
        time.sleep(2)
    else:
        raise TimeoutException(f"El agente no comenzó a generar el plan en {timeout}s")

    # Fase 2: esperar a que el streaming se estabilice completamente
    log.info("  → Esperando que el plan se complete (puede tardar varios minutos)...")
    texto_prev = ""
    iguales = 0
    ultimo_log = time.time()

    while time.time() < deadline:
        if _abort.is_set():
            raise KeyboardInterrupt
        if not navegador_sigue_abierto(driver):
            raise WebDriverException("Navegador cerrado por el usuario")

        msgs = obtener_mensajes_bot(driver)
        texto = msgs[-1] if msgs else ""

        # Log de progreso cada 30 segundos
        if time.time() - ultimo_log > 30:
            log.info(f"  ⏳ Generando plan... ({len(texto)} chars hasta ahora)")
            ultimo_log = time.time()

        if texto and texto == texto_prev:
            iguales += 1
            if iguales >= 4:  # más conservador que en respuestas normales
                log.info(f"  → Plan completado ({len(texto)} chars)")
                return texto
        else:
            iguales = 0
            texto_prev = texto

        time.sleep(3)

    msgs = obtener_mensajes_bot(driver)
    return msgs[-1] if msgs else ""

# ─────────────────────────────────────────────────────────────
# ESPERA CON NAVEGADOR ABIERTO (fase final)
# ─────────────────────────────────────────────────────────────
def esperar_cierre_manual(driver):
    """
    Mantiene el script vivo hasta que el usuario cierre el navegador manualmente.
    Muestra un mensaje claro en la terminal y comprueba cada segundo.
    """
    print("\n" + "█" * 60)
    print("█                                                          █")
    print("█   ✅  PLAN GENERADO — DESCARGA TUS ARCHIVOS             █")
    print("█                                                          █")
    print("█   Cierra el navegador cuando hayas terminado            █")
    print("█   para finalizar el test.                               █")
    print("█                                                          █")
    print("█   (También puedes pulsar Ctrl+C en la terminal)         █")
    print("█                                                          █")
    print("█" * 60 + "\n")

    log.info("⏸️  Test en pausa — esperando cierre manual del navegador...")

    while True:
        if _abort.is_set():
            log.info("Ctrl+C recibido durante la espera.")
            break
        if not navegador_sigue_abierto(driver):
            log.info("🔒 Navegador cerrado por el usuario.")
            break
        time.sleep(1)

# ─────────────────────────────────────────────────────────────
# TEST PRINCIPAL
# ─────────────────────────────────────────────────────────────
def ejecutar_test():
    log.info("=" * 60)
    log.info("INICIO — StratGen Agent Selenium Test")
    log.info("💡 Ctrl+C para abortar en cualquier momento.")
    log.info("=" * 60)

    threading.Thread(target=_keyboard_watcher, daemon=True).start()
    driver = crear_driver()
    historial = []

    estado = {
        "fase":     "empresa",
        "area_idx": 0,
    }

    try:
        log.info(f"→ Abriendo {URL}")
        driver.get(URL)
        WebDriverWait(driver, 60).until(
            lambda d: d.execute_script("return document.readyState") == "complete"
        )
        log.info("Página base cargada.")
        time.sleep(3)

        cambiar_a_iframe_gradio(driver, timeout=15)
        time.sleep(4)

        # Estado inicial
        msgs_iniciales = obtener_mensajes_bot(driver)
        n_filas_ref = contar_filas_bot(driver)

        if msgs_iniciales:
            log.info(f"[AGENTE — bienvenida]\n{msgs_iniciales[-1][:500]}")
            historial.append(("AGENTE", msgs_iniciales[-1]))
        else:
            log.warning("No se detectaron mensajes iniciales.")

        log.info(f"Filas bot al inicio: {n_filas_ref}")

        mensaje_agente = msgs_iniciales[-1] if msgs_iniciales else ""
        plan_en_curso = False

        for turno in range(20):
            if _abort.is_set():
                break
            if not navegador_sigue_abierto(driver):
                log.info("Navegador cerrado durante el bucle conversacional.")
                break

            log.info(f"\n── Turno {turno + 1} | Fase: {estado['fase']} | Área: {estado['area_idx']} ──")

            respuesta = detectar_respuesta(mensaje_agente, estado)

            if respuesta is None:
                log.warning("Sin respuesta detectada — fin del flujo conversacional.")
                break

            ok = enviar_mensaje(driver, respuesta)
            if not ok:
                log.error("No se pudo enviar. Abortando.")
                break

            historial.append(("USUARIO", respuesta))

            # Si acabamos de enviar la confirmación, el agente va a generar el plan
            # Usamos el timeout extendido
            if estado["fase"] == "fin":
                plan_en_curso = True
                try:
                    log.info("🚀 Confirmación enviada — iniciando espera del plan estratégico...")
                    mensaje_agente = esperar_plan_completo(driver, n_filas_ref, timeout=600)
                    n_filas_ref = contar_filas_bot(driver)
                    historial.append(("AGENTE", mensaje_agente))
                    log.info(f"[AGENTE — PLAN FINAL]\n{mensaje_agente[:600]}{'...' if len(mensaje_agente) > 600 else ''}")
                except (TimeoutException, WebDriverException, KeyboardInterrupt) as e:
                    log.warning(f"Espera del plan interrumpida: {e}")
                break  # Salir del bucle tras el plan
            else:
                try:
                    mensaje_agente = esperar_respuesta_bot(driver, n_filas_ref, timeout=180)
                    n_filas_ref = contar_filas_bot(driver)
                    historial.append(("AGENTE", mensaje_agente))
                    log.info(f"[AGENTE]\n{mensaje_agente[:400]}{'...' if len(mensaje_agente) > 400 else ''}")
                except TimeoutException:
                    log.error("Timeout esperando respuesta. Abortando.")
                    break
                except (WebDriverException, KeyboardInterrupt):
                    break

            time.sleep(1.5)

        # ── Resumen en log ─────────────────────────────────
        log.info("\n" + "=" * 60)
        log.info("CONVERSACIÓN COMPLETA")
        log.info("=" * 60)
        for rol, txt in historial:
            log.info(f"\n[{rol}]\n{txt}\n" + "-" * 40)

        # ── Espera de cierre manual ────────────────────────
        if navegador_sigue_abierto(driver):
            esperar_cierre_manual(driver)

    except KeyboardInterrupt:
        log.info("⚠️  Interrumpido por el usuario.")
    except Exception as e:
        log.exception(f"❌ Error inesperado: {e}")
        try:
            driver.save_screenshot("error_screenshot.png")
            log.info("Screenshot guardado: error_screenshot.png")
        except Exception:
            pass
        if navegador_sigue_abierto(driver):
            esperar_cierre_manual(driver)
    finally:
        _abort.set()
        log.info("\n✅ TEST FINALIZADO — cerrando proceso.")
        try:
            driver.quit()
        except Exception:
            pass
        sys.exit(0)


if __name__ == "__main__":
    ejecutar_test()