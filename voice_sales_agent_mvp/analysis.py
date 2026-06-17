from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any, Callable
from urllib import request

PromptRequester = Callable[[str, dict[str, str], dict[str, Any], int], dict[str, Any]]

VALID_ANALYSIS_MODES = {"auto", "heuristic", "llm"}
DEFAULT_OPENAI_BASE_URL = "https://api.openai.com/v1"
DEFAULT_OPENROUTER_BASE_URL = "https://openrouter.ai/api/v1"
DEFAULT_OPENAI_MODEL = "gpt-4o-mini"
DEFAULT_OPENROUTER_MODEL = "openai/gpt-4o-mini"
PROMPT_PATH = Path(__file__).resolve().parent.parent / "prompts" / "system_prompt.md"
DEFAULT_SYSTEM_PROMPT = """Eres un closer/operador comercial en español.
Devuelve siempre JSON válido sin markdown.
Campos exactos: intent, urgency, priority, close_score, suggested_reply, next_best_action, follow_up.
Usa urgency en {alta, media, media-alta, baja}, priority en {alta, media-alta, media, baja}, close_score entero 0-100 y follow_up como texto corto.
"""


class LLMConfigError(ValueError):
    """Raised when LLM mode is requested but not configured."""


class LLMResponseError(ValueError):
    """Raised when the provider returns malformed content."""



def analyze_lead(
    lead_text: str,
    niche: str = "general",
    *,
    analysis_mode: str = "auto",
    llm_requester: PromptRequester | None = None,
) -> dict[str, Any]:
    text = (lead_text or "").strip()
    if not text:
        raise ValueError("El lead está vacío")

    mode = _normalize_analysis_mode(analysis_mode)
    normalized_niche = (niche or "general").strip().lower()

    if mode == "heuristic":
        return _with_metadata(_analyze_heuristic(text, normalized_niche), mode=mode, source="heuristic")

    config = get_llm_config()
    if mode == "llm":
        if config is None:
            raise LLMConfigError(
                "Modo LLM solicitado pero no hay API key configurada. Usa OPENAI_API_KEY, OPENROUTER_API_KEY o VOICE_SALES_AGENT_API_KEY."
            )
        llm_result = _analyze_with_llm(text, normalized_niche, config, llm_requester=llm_requester)
        return _with_metadata(
            llm_result,
            mode=mode,
            source="llm",
            provider=config["provider"],
            model=config["model"],
        )

    if config is not None:
        try:
            llm_result = _analyze_with_llm(text, normalized_niche, config, llm_requester=llm_requester)
            return _with_metadata(
                llm_result,
                mode=mode,
                source="llm",
                provider=config["provider"],
                model=config["model"],
            )
        except Exception:
            pass

    return _with_metadata(_analyze_heuristic(text, normalized_niche), mode=mode, source="heuristic")



def llm_ready() -> bool:
    return get_llm_config() is not None



def get_llm_config() -> dict[str, str] | None:
    custom_key = os.getenv("VOICE_SALES_AGENT_API_KEY", "").strip()
    if custom_key:
        base_url = os.getenv("VOICE_SALES_AGENT_BASE_URL", DEFAULT_OPENAI_BASE_URL).strip() or DEFAULT_OPENAI_BASE_URL
        model = os.getenv("VOICE_SALES_AGENT_MODEL", DEFAULT_OPENAI_MODEL).strip() or DEFAULT_OPENAI_MODEL
        provider = os.getenv("VOICE_SALES_AGENT_PROVIDER", "custom").strip() or "custom"
        return {
            "provider": provider,
            "api_key": custom_key,
            "base_url": base_url.rstrip("/"),
            "model": model,
        }

    openrouter_key = os.getenv("OPENROUTER_API_KEY", "").strip()
    if openrouter_key:
        base_url = os.getenv("OPENROUTER_BASE_URL", DEFAULT_OPENROUTER_BASE_URL).strip() or DEFAULT_OPENROUTER_BASE_URL
        model = os.getenv("OPENROUTER_MODEL", os.getenv("VOICE_SALES_AGENT_MODEL", DEFAULT_OPENROUTER_MODEL)).strip() or DEFAULT_OPENROUTER_MODEL
        return {
            "provider": "openrouter",
            "api_key": openrouter_key,
            "base_url": base_url.rstrip("/"),
            "model": model,
        }

    openai_key = os.getenv("OPENAI_API_KEY", "").strip()
    if openai_key:
        base_url = os.getenv("OPENAI_BASE_URL", DEFAULT_OPENAI_BASE_URL).strip() or DEFAULT_OPENAI_BASE_URL
        model = os.getenv("OPENAI_MODEL", os.getenv("VOICE_SALES_AGENT_MODEL", DEFAULT_OPENAI_MODEL)).strip() or DEFAULT_OPENAI_MODEL
        return {
            "provider": "openai",
            "api_key": openai_key,
            "base_url": base_url.rstrip("/"),
            "model": model,
        }

    return None



def _normalize_analysis_mode(value: str | None) -> str:
    mode = (value or "auto").strip().lower()
    if mode not in VALID_ANALYSIS_MODES:
        raise ValueError("analysis_mode debe ser auto, heuristic o llm")
    return mode



def _analyze_heuristic(lead_text: str, niche: str) -> dict[str, Any]:
    normalized = lead_text.lower()

    if niche == "clinic" or any(word in normalized for word in ["limpieza dental", "cita", "dent", "consulta"]):
        return {
            "intent": "pedir precio / reservar",
            "urgency": "media-alta",
            "priority": "alta",
            "close_score": 78,
            "suggested_reply": "Hola, claro. La limpieza tiene un precio desde X€ y sí, esta semana tenemos algunos huecos. Si quieres, te digo disponibilidad exacta y te ayudo a dejar la cita cerrada hoy.",
            "next_best_action": "Ofrecer disponibilidad exacta y mover a cita en la misma conversación.",
            "follow_up": "Si no responde hoy, enviar follow-up corto el mismo día con una opción concreta de horario.",
        }

    if niche == "realestate" or any(word in normalized for word in ["piso", "visita", "disponible", "habitaciones", "inmobiliaria"]):
        return {
            "intent": "confirmar disponibilidad / agendar visita",
            "urgency": "alta",
            "priority": "alta",
            "close_score": 84,
            "suggested_reply": "Hola, sí, ahora mismo sigue disponible. Si quieres, te confirmo los huecos de visita que tenemos esta semana y te ayudo a dejarla cerrada cuanto antes.",
            "next_best_action": "Empujar a visita rápida y confirmar horario concreto.",
            "follow_up": "Si no responde en pocas horas, reenviar con dos opciones cerradas de visita.",
        }

    if niche == "agency" or any(word in normalized for word in ["captación", "seguimiento comercial", "agencia", "leads"]):
        return {
            "intent": "evaluar servicio / pedir información",
            "urgency": "media",
            "priority": "media-alta",
            "close_score": 71,
            "suggested_reply": "Hola, claro. Trabajo montando flujos para priorizar leads, responder mejor y no perder oportunidades por desorden. Si quieres, te enseño un caso corto y vemos si encaja con vuestro proceso.",
            "next_best_action": "Mover a demo corta con un caso de uso relevante antes de cerrar nada.",
            "follow_up": "Si no responde, follow-up al día siguiente con caso breve y CTA a demo.",
        }

    return _analyze_general(lead_text)



def _analyze_general(text: str) -> dict[str, Any]:
    normalized = text.lower()
    score = 45

    if any(word in normalized for word in ["precio", "presupuesto", "coste", "costo"]):
        score += 12
    if any(word in normalized for word in ["hoy", "esta semana", "urgente", "cuanto antes"]):
        score += 15
    if any(word in normalized for word in ["llamada", "reunión", "demo", "cita", "visita"]):
        score += 10
    if any(word in normalized for word in ["hola", "buenas", "vi vuestro anuncio", "me interesa"]):
        score += 6

    score = max(25, min(score, 92))

    urgency = "baja"
    if score >= 75:
        urgency = "alta"
    elif score >= 58:
        urgency = "media"

    priority = "baja"
    if score >= 75:
        priority = "alta"
    elif score >= 58:
        priority = "media-alta"
    elif score >= 45:
        priority = "media"

    intent = _infer_general_intent(normalized)
    reply = _build_general_reply(normalized)
    next_action = _build_next_action(normalized, priority)
    follow_up = _build_follow_up(priority)

    return {
        "intent": intent,
        "urgency": urgency,
        "priority": priority,
        "close_score": score,
        "suggested_reply": reply,
        "next_best_action": next_action,
        "follow_up": follow_up,
    }



def _infer_general_intent(normalized: str) -> str:
    if any(word in normalized for word in ["precio", "presupuesto", "coste", "costo"]):
        return "pedir precio / evaluar compra"
    if any(word in normalized for word in ["demo", "cómo trabajáis", "información", "servicio"]):
        return "evaluar servicio / pedir información"
    if any(word in normalized for word in ["cita", "visita", "llamada", "reunión"]):
        return "agendar siguiente paso"
    return "consulta comercial general"



def _build_general_reply(normalized: str) -> str:
    if "precio" in normalized or "presupuesto" in normalized:
        return "Hola, claro. Te puedo orientar con una base inicial y, si quieres, dejamos el siguiente paso cerrado hoy para no enfriar la oportunidad."
    if "demo" in normalized or "cómo trabajáis" in normalized:
        return "Hola, claro. Te explico rápido cómo trabajo y, si encaja, te enseño un caso corto aplicado a tu flujo."
    return "Hola, claro. Cuéntame un poco más del caso y te digo el siguiente paso más útil para avanzar sin perder tiempo."



def _build_next_action(normalized: str, priority: str) -> str:
    if any(word in normalized for word in ["cita", "visita", "llamada", "reunión"]):
        return "Proponer una opción concreta de agenda y mover al siguiente paso en esta conversación."
    if priority in {"alta", "media-alta"}:
        return "Responder rápido, validar intención y empujar a una acción concreta hoy."
    return "Pedir un dato clave más antes de invertir más tiempo comercial."



def _build_follow_up(priority: str) -> str:
    if priority == "alta":
        return "Si no responde, follow-up el mismo día con una opción concreta de siguiente paso."
    if priority == "media-alta":
        return "Si no responde, follow-up en 24 horas con recordatorio breve y CTA clara."
    return "Si no responde, follow-up ligero en 48 horas o dejarlo en nurturing."



def _with_metadata(
    analysis: dict[str, Any],
    *,
    mode: str,
    source: str,
    provider: str | None = None,
    model: str | None = None,
) -> dict[str, Any]:
    result = dict(analysis)
    result["analysis_source"] = source
    result["analysis_mode"] = mode
    if provider:
        result["analysis_provider"] = provider
    if model:
        result["analysis_model"] = model
    return result



def _analyze_with_llm(
    lead_text: str,
    niche: str,
    config: dict[str, str],
    *,
    llm_requester: PromptRequester | None = None,
) -> dict[str, Any]:
    requester = llm_requester or _default_llm_requester
    payload = {
        "model": config["model"],
        "response_format": {"type": "json_object"},
        "messages": [
            {"role": "system", "content": _load_system_prompt()},
            {"role": "user", "content": _build_user_prompt(lead_text, niche)},
        ],
        "temperature": 0.2,
    }
    headers = {
        "Authorization": f"Bearer {config['api_key']}",
        "Content-Type": "application/json",
    }
    response = requester(
        f"{config['base_url']}/chat/completions",
        headers,
        payload,
        30,
    )
    return _parse_llm_response(response)



def _default_llm_requester(url: str, headers: dict[str, str], payload: dict[str, Any], timeout: int) -> dict[str, Any]:
    body = json.dumps(payload).encode("utf-8")
    req = request.Request(url, data=body, headers=headers, method="POST")
    with request.urlopen(req, timeout=timeout) as response:
        return json.loads(response.read().decode("utf-8"))



def _parse_llm_response(response: dict[str, Any]) -> dict[str, Any]:
    try:
        content = response["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError) as exc:
        raise LLMResponseError("Respuesta LLM sin choices/message/content") from exc

    if isinstance(content, list):
        text_parts = []
        for part in content:
            if isinstance(part, dict) and part.get("type") == "text":
                text_parts.append(part.get("text", ""))
        content = "\n".join(text_parts).strip()

    if not isinstance(content, str) or not content.strip():
        raise LLMResponseError("El contenido devuelto por el LLM está vacío")

    try:
        parsed = json.loads(content)
    except json.JSONDecodeError as exc:
        raise LLMResponseError("El LLM no devolvió JSON válido") from exc

    required_fields = [
        "intent",
        "urgency",
        "priority",
        "close_score",
        "suggested_reply",
        "next_best_action",
        "follow_up",
    ]
    missing = [field for field in required_fields if field not in parsed]
    if missing:
        raise LLMResponseError(f"Faltan campos en la respuesta LLM: {', '.join(missing)}")

    return {
        "intent": str(parsed["intent"]).strip(),
        "urgency": str(parsed["urgency"]).strip().lower(),
        "priority": str(parsed["priority"]).strip().lower(),
        "close_score": max(0, min(100, int(parsed["close_score"]))),
        "suggested_reply": str(parsed["suggested_reply"]).strip(),
        "next_best_action": str(parsed["next_best_action"]).strip(),
        "follow_up": _normalize_follow_up(parsed["follow_up"]),
    }



def _normalize_follow_up(value: Any) -> str:
    if isinstance(value, str):
        return value.strip()
    if isinstance(value, dict):
        when = str(value.get("when", "")).strip()
        message = str(value.get("message", "")).strip()
        if when and message:
            return f"{when}: {message}"
        if message:
            return message
        if when:
            return when
    raise LLMResponseError("follow_up debe ser string o un objeto con when/message")



def _load_system_prompt() -> str:
    if PROMPT_PATH.exists():
        return PROMPT_PATH.read_text(encoding="utf-8").strip()
    return DEFAULT_SYSTEM_PROMPT.strip()



def _build_user_prompt(lead_text: str, niche: str) -> str:
    return (
        "Analiza este lead y devuelve SOLO JSON válido con el esquema pedido.\n"
        f"Nicho: {niche or 'general'}\n"
        f"Lead: {lead_text.strip()}\n"
        "Recuerda: suggested_reply debe sonar humana, útil y orientada al cierre."
    )
