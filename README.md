# 🤖 StratGen Agent v4 — Azure OpenAI Multi-Model Strategic Consultant

A **conversational AI agent** that guides organizations through a full strategic planning process — from internal diagnosis to actionable initiatives — powered by a multi-model Azure OpenAI architecture and deployed on Hugging Face Spaces via Gradio.

Includes a **Selenium-based automated test** that drives the entire conversation end-to-end against the live deployed app.

> 🚀 **Live demo:** [huggingface.co/spaces/Enriquedlrm/StratGen_Agent](https://huggingface.co/spaces/Enriquedlrm/StratGen_Agent/)

---

## 📐 Architecture Overview

```
┌─────────────────────────────────────────────────────────────────┐
│                     USER (Gradio Chat)                          │
└────────────────────────────┬────────────────────────────────────┘
                             │
                             ▼
┌─────────────────────────────────────────────────────────────────┐
│              PLANNER — gpt-4o (JSON mode)                       │
│         Orchestrator · Decides which tool to call               │
│                                                                 │
│  Tools: save_company / save_areas / save_area_detail /          │
│         confirm_step1 / ask_user                                │
└────────────────────────────┬────────────────────────────────────┘
                             │  (Step 1 confirmed)
                             ▼
┌──────────────┬─────────────────────────┬────────────────────────┐
│   STEP 2     │         STEP 3          │        STEP 4          │
│  ANALYST     │       STRATEGIST        │      INITIATOR         │
│ gpt-4.1-mini │        gpt-4o           │    gpt-4.1-mini        │
│              │                         │                        │
│ Market       │ Strategic               │ 5–8 Actionable         │
│ Analysis     │ Consolidation           │ Initiatives            │
└──────┬───────┴────────────┬────────────┴──────────┬─────────────┘
       │                    │                        │
       ▼                    ▼                        ▼
┌─────────────────────────────────────────────────────────────────┐
│              4 × Word Documents (.docx) — in-memory             │
│  P1 Diagnosis · P2 Market Analysis · P3 Strategy · P4 Plan      │
└─────────────────────────────────────────────────────────────────┘
```

### Model assignment

| Role | Model | Purpose |
|---|---|---|
| Planner | `gpt-4o` | Orchestrator — JSON mode, tool routing |
| Analyst | `gpt-4.1-mini` | Market analysis — fast and cost-efficient |
| Strategist | `gpt-4o` | Strategic consolidation — most critical step |
| Initiator | `gpt-4.1-mini` | Actionable initiatives — speed over power |

---

## 🗂️ Project Structure

```
stratgen-agent/
│
├── StratGen_Agent_v4.ipynb        # Full agent — development notebook
├── app.py                         # Auto-generated from notebook via nbconvert
│                                  # (deployed to Hugging Face Spaces)
│
├── 05_webdriver.py                # Selenium end-to-end test against live HF app
├── documentacion_test_stratgen.md # Full technical docs for the test script
│
├── requirements.txt               # App dependencies (HF Spaces)
├── dom_diagnostics.log            # DOM snapshot used to identify CSS selectors
├── test_stratgen.log              # Generated on test run — full session log
│
└── .gitignore
```

---

## ⚙️ How It Works — The 4-Step Process

**Step 1 — Internal Diagnosis (interactive)**
The Planner agent conducts a structured conversation to collect:
- Company name
- Organizational areas (minimum 3)
- Objectives and challenges for each area

The Planner operates in **JSON mode**, always outputting a structured tool call. It uses numeric area indices internally to avoid encoding issues with accented characters.

**Steps 2–4 — Automated (triggered on confirmation)**

Once the user confirms the diagnosis, three specialist models run sequentially without further user input:

| Step | Model | Output |
|---|---|---|
| 2 — Market Analysis | `gpt-4.1-mini` | Sector context, global trends, opportunities/threats |
| 3 — Strategic Consolidation | `gpt-4o` | Top priorities, org gaps, strategic direction |
| 4 — Initiatives | `gpt-4.1-mini` | 5–8 initiatives with horizon, impact, area assignment |

Each step generates a formatted `.docx` document available for download directly from the Gradio interface.

---

## 🚀 Deployment — Hugging Face Spaces

The app is deployed as a **Gradio Space** on Hugging Face. The notebook is converted to `app.py` using `nbconvert`, then deployed via `gradio deploy`.

### Convert notebook to app.py

```bash
pip install nbconvert
jupyter nbconvert --to python StratGen_Agent_v4.ipynb --output app.py
```

Make sure `app.py` ends with:

```python
if __name__ == "__main__":
    demo.launch()
```

### Deploy

```bash
pip install huggingface_hub gradio
gradio deploy
```

The CLI will ask for a Space name, visibility and hardware tier. **CPU basic (free)** is sufficient.

### Secrets (API keys)

Never store credentials in code. Add them in **Space Settings → Repository secrets**:

| Secret name | Value |
|---|---|
| `AZURE_OPENAI_KEY` | Your Azure OpenAI key |
| `AZURE_OPENAI_ENDPOINT` | `https://your-resource.openai.azure.com/` |
| `AZURE_OPENAI_API_VERSION` | `2024-10-21` |

> ⚠️ Do not add quotes around endpoint or API version values when entering them in the HF secrets panel.

### Dependency pinning

For Hugging Face Spaces compatibility, pin these in `requirements.txt`:

```
gradio==4.44.0
huggingface-hub<0.26.0
openai
python-dotenv
python-docx
```

> Gradio 6.x changed its API and Python 3.13 removed the `audioop` module that Gradio needs. Force Python 3.11 in the Space's `README.md` header:
> `python_version: "3.11"`

---

## 🧪 Automated Testing — Selenium WebDriver

`05_webdriver.py` drives the **full conversation end-to-end** against the live Hugging Face app using Selenium. No manual interaction needed.

### Install

```bash
pip install selenium webdriver-manager
```

ChromeDriver is managed automatically — no manual download required.

### Run

```bash
python 05_webdriver.py
```

Chrome opens automatically and the script handles the entire dialogue. Logs stream in real time to the terminal and are saved to `test_stratgen.log`. Press `Ctrl+C` at any time to exit cleanly.

### How the test works

The script contains a **hardcoded Nestlé knowledge base** and a conversation state machine (`detectar_respuesta()`) that analyzes each agent message and decides what to send next:

```
empresa → areas → objetivos ─┐
                              ├─► (repeats per area)
                         desafios ─┘
                              │
                         info_extra
                              │
                         confirmacion
                              │
                             fin ──► waits for full plan generation
```

**Key design decisions:**

- **JS injection for Svelte** — Gradio is built with Svelte, so `send_keys()` alone doesn't trigger reactivity. The script injects text via the native `HTMLTextAreaElement` setter and fires `input`/`change` events manually.
- **Global confirmation shortcut** — if the agent says "escribe confirmar para lanzar...", the script detects it and sends confirmation immediately, bypassing any pending phases.
- **Two-tier timeouts** — normal responses wait up to 3 minutes; plan generation waits up to 10 minutes with progress logs every 30 seconds.
- **Manual close phase** — after the plan is generated, the browser stays open so the user can download the `.docx` files. The script only exits when Chrome is closed or `Ctrl+C` is pressed.

### CSS selectors

Identified by inspecting the live DOM (see `dom_diagnostics.log`):

| Element | Selector |
|---|---|
| Input textarea | `textarea.svelte-1hguek3` |
| Send button | `button.send-btn` |
| Bot message text | `span.md.chatbot` |
| Bot message row | `div.bot-row` |

> If the app upgrades its Gradio version, these selectors may change. Re-run the DOM diagnostic and update the four `SEL_*` constants at the top of the script.

### Generated files

| File | Content |
|---|---|
| `test_stratgen.log` | Full timestamped session log |
| `dom_diagnostics.log` | DOM snapshot used to identify CSS selectors |
| `error_screenshot.png` | Auto-captured on unexpected errors |

---

## 🔧 Customization

| What | Where |
|---|---|
| Target company / knowledge base | `EMPRESA`, `AREAS`, `OBJETIVOS`, `DESAFIOS`, `INFO_ADICIONAL` in `05_webdriver.py` |
| Add more areas | Extend the three dicts and the `AREAS` list |
| Plan generation timeout | `timeout` param in `esperar_plan_completo()` (default: 600s) |
| Headless mode | Uncomment `--headless=new` in `crear_driver()` |
| Azure model assignments | `MODELS` dict in `StratGen_Agent_v4.ipynb` / `app.py` |

---

## 🛠️ Tech Stack

![Azure OpenAI](https://img.shields.io/badge/Azure-OpenAI-0078D4)
![Gradio](https://img.shields.io/badge/Gradio-4.44-orange)
![Hugging Face](https://img.shields.io/badge/Hugging%20Face-Spaces-yellow)
![Selenium](https://img.shields.io/badge/Selenium-WebDriver-green)
![Python](https://img.shields.io/badge/Python-3.11+-blue)

---

## 📄 License

This project is for educational and portfolio purposes.

---

*Built as part of a hands-on AI agent development practice — March 2026*
