# Voice Sales Agent MVP

<p align="center">
  <img src="assets/hero.svg" alt="Voice Sales Agent MVP hero" width="100%" />
</p>

<p align="center">
  <a href="#quickstart"><img alt="quickstart" src="https://img.shields.io/badge/quickstart-2_min-7C5CFF?style=for-the-badge" /></a>
  <a href="#api"><img alt="api" src="https://img.shields.io/badge/API-analyze_%2B_chat-00D1B2?style=for-the-badge" /></a>
  <a href="#modo-llm"><img alt="llm" src="https://img.shields.io/badge/LLM-openai_compatible-111A34?style=for-the-badge" /></a>
</p>

**Voice Sales Agent MVP** convierte mensajes entrantes en acciones comerciales concretas: analiza intención, urgencia y prioridad, propone una respuesta lista para enviar y mantiene una memoria corta por lead para seguir la conversación.

## Qué es

Este repo es un MVP local-first para validar una idea muy simple pero útil:

> **pegar un lead, priorizarlo rápido y sacar la siguiente respuesta comercial sin montar un CRM pesado.**

Funciona bien para:
- freelancers
- agencias pequeñas
- negocios locales
- inmobiliarias
- clínicas
- funnels donde los leads llegan por WhatsApp, Telegram o formularios

## Qué hace hoy

### 1) Analiza el lead
Devuelve:
- intención
- urgencia
- prioridad
- close score
- respuesta sugerida
- siguiente acción
- follow-up recomendado

### 2) Tiene advisor por chat
Puedes preguntarle cosas como:
- “¿qué le respondo?”
- “dame un follow-up corto”
- “¿qué objeción ves aquí?”

### 3) Guarda memoria corta por lead
Si repites el mismo `lead_id`, el servidor conserva en RAM:
- texto del lead
- nicho
- último análisis
- historial reciente de mensajes

### 4) Soporta 3 modos de análisis
- `heuristic` → 100% local, sin APIs
- `llm` → fuerza LLM y falla si no hay credenciales
- `auto` → intenta LLM y, si no hay credenciales o falla, usa fallback heurístico

## Por qué este repo es útil

Porque resuelve la parte incómoda del cierre comercial temprano:
- saber si ese lead merece atención inmediata
- responder sin pensar demasiado
- no perder contexto entre un mensaje y el siguiente

No intenta ser un CRM completo.
Intenta ser una **capa de inteligencia comercial rápida** sobre mensajes entrantes.

## Demo rápida

### Ejecutar análisis por archivo
```bash
python app.py sample_input.json
```

Salida real recortada (fragmento) obtenida en esta máquina:

```json
{
  "analysis": {
    "lead_score": 100,
    "temperature": "hot",
    "intent": "landing_page",
    "urgency": "alta",
    "budget_detected": 300,
    "quoted_range": {
      "min": 250,
      "max": 600
    },
    "next_action": "responder_en_menos_de_5_min_y_ofrecer_llamada"
  }
}
```

### Ejecutar servidor web
```bash
python serve.py
```

Luego abre:
```text
http://127.0.0.1:18087/
```

## Quickstart

### Requisitos
- Python 3.11+
- cero dependencias obligatorias para el core actual
- opcional: API key si quieres modo LLM
- opcional: Docker Desktop si vas a usar n8n

### Arranque mínimo
```bash
python serve.py
```

### Test suite
```bash
PYTHONPATH=. pytest tests/test_analysis.py tests/test_conversation.py tests/test_server.py -q
```

## API

### `GET /health`
Devuelve estado operativo del servicio.

Campos relevantes:
- `ok`
- `service`
- `analyze_endpoint`
- `chat_endpoint`
- `llm_ready`
- `default_analysis_mode`
- `lead_sessions`

### `POST /analyze`
Analiza un lead y devuelve JSON estructurado.

Ejemplo:
```bash
curl -X POST http://127.0.0.1:18087/analyze \
  -H 'Content-Type: application/json' \
  --data '{
    "lead_text": "Hola, quiero presupuesto para una landing y la necesito cuanto antes.",
    "niche": "general",
    "analysis_mode": "auto"
  }'
```

Respuesta esperada:
- `intent`
- `urgency`
- `priority`
- `close_score`
- `suggested_reply`
- `next_best_action`
- `follow_up`
- `analysis_source`
- `analysis_mode`
- `analysis_provider` / `analysis_model` cuando aplica

### `POST /chat`
Usa el advisor y conserva contexto por `lead_id`.

Ejemplo:
```bash
curl -X POST http://127.0.0.1:18087/chat \
  -H 'Content-Type: application/json' \
  --data '{
    "lead_id": "lead-demo-001",
    "lead_text": "Hola, quiero presupuesto para una landing y la necesito esta semana.",
    "niche": "general",
    "message": "¿Qué le respondo para intentar cerrar hoy?",
    "analysis_mode": "auto"
  }'
```

Respuesta esperada:
- `reply`
- `chat_source`
- `chat_mode`
- `chat_provider` / `chat_model`
- `memory`

## UI web

La UI incluida permite:
- pegar el mensaje del lead
- asignar `lead_id`
- elegir modo de análisis
- analizar el lead
- preguntar al advisor en la misma pantalla
- copiar la respuesta comercial
- ver la memoria corta del lead

## Modo LLM

La app detecta automáticamente estas variables de entorno.

### OpenAI
```bash
export OPENAI_API_KEY='tu_api_key'
export OPENAI_MODEL='gpt-4o-mini'
# opcional
export OPENAI_BASE_URL='https://api.openai.com/v1'
```

### OpenRouter
```bash
export OPENROUTER_API_KEY='tu_api_key'
export OPENROUTER_MODEL='openai/gpt-4o-mini'
# opcional
export OPENROUTER_BASE_URL='https://openrouter.ai/api/v1'
```

### Endpoint custom OpenAI-compatible
```bash
export VOICE_SALES_AGENT_API_KEY='tu_api_key'
export VOICE_SALES_AGENT_BASE_URL='https://tu-endpoint/v1'
export VOICE_SALES_AGENT_MODEL='tu-modelo'
export VOICE_SALES_AGENT_PROVIDER='custom'
```

Si no hay credenciales y usas `analysis_mode: auto`, el sistema sigue funcionando con fallback local.

## Integración con n8n

Este repo también incluye un flujo base para conectar el análisis comercial con automatizaciones.

Archivos relevantes:
- `n8n/workflow.json`
- `n8n-start.sh`
- `n8n-start.cmd`
- `n8n-import.sh`
- `n8n-import.cmd`

Uso típico:
1. webhook recibe lead
2. normalizas payload
3. llamas a este MVP
4. guardas resultado
5. disparas respuesta o recordatorio

## Estructura del proyecto

```text
voice-sales-agent-mvp/
├─ assets/
│  ├─ hero.svg
│  └─ social-preview.svg
├─ prompts/
│  └─ system_prompt.md
├─ static/
│  └─ index.html
├─ tests/
│  ├─ test_analysis.py
│  ├─ test_conversation.py
│  └─ test_server.py
├─ voice_sales_agent_mvp/
│  ├─ analysis.py
│  ├─ conversation.py
│  └─ server.py
├─ app.py
├─ serve.py
├─ sample_input.json
└─ README.md
```

## Casos de uso claros

- priorizar leads calientes sin abrir 4 herramientas
- responder más rápido a leads de presupuesto
- prototipar un “sales copilot” local
- enchufarlo a n8n antes de construir un SaaS completo
- venderlo como automatización ligera para pequeños negocios

## Roadmap recomendado

### V1.1
- persistencia real fuera de RAM
- export simple de leads
- plantillas por nicho

### V1.2
- integración con WhatsApp
- transcripción real de audio
- pequeño panel de seguimiento

### V2
- CRM mínimo
- métricas de conversión
- prompts/versionado por vertical

## Modelo de negocio sugerido

Este MVP apunta bien a un servicio tipo:
- setup inicial: 150–400 USD
- mensualidad: 30–100 USD
- upsell: CRM + automatización + seguimiento

## Seguridad y límites actuales

- la memoria de leads vive en RAM, no en base de datos
- no hay autenticación en el servidor local
- no sustituye un CRM ni una bandeja multicanal completa
- está pensado para validación rápida y demos funcionales

## Publicación y branding

Assets incluidos para GitHub:
- `assets/hero.svg` → banner principal del README
- `assets/social-preview.svg` → preview social / Open Graph manual

## Licencia

MIT

## Autor

**Blackleets**
