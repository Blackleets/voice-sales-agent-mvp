from __future__ import annotations

import json
from copy import deepcopy
from typing import Any

from voice_sales_agent_mvp.analysis import (
    PromptRequester,
    _default_llm_requester,
    analyze_lead,
    get_llm_config,
)

_SESSIONS: dict[str, dict[str, Any]] = {}



def reset_sessions() -> None:
    _SESSIONS.clear()



def session_count() -> int:
    return len(_SESSIONS)



def chat_with_lead(
    *,
    lead_id: str,
    message: str,
    lead_text: str | None = None,
    niche: str = "general",
    analysis_mode: str = "auto",
    llm_requester: PromptRequester | None = None,
) -> dict[str, Any]:
    normalized_lead_id = (lead_id or "").strip()
    if not normalized_lead_id:
        raise ValueError("lead_id es obligatorio")

    user_message = (message or "").strip()
    if not user_message:
        raise ValueError("message es obligatorio")

    session = _SESSIONS.get(normalized_lead_id)
    if session is None:
        if not (lead_text or "").strip():
            raise ValueError("lead_text es obligatorio al crear una nueva sesión de lead")
        session = {
            "lead_id": normalized_lead_id,
            "lead_text": (lead_text or "").strip(),
            "niche": (niche or "general").strip().lower(),
            "history": [],
            "latest_analysis": None,
        }
        _SESSIONS[normalized_lead_id] = session
    else:
        if (lead_text or "").strip():
            session["lead_text"] = (lead_text or "").strip()
        if (niche or "").strip():
            session["niche"] = (niche or session["niche"] or "general").strip().lower()

    analysis = analyze_lead(
        session["lead_text"],
        niche=session["niche"],
        analysis_mode=analysis_mode,
        llm_requester=llm_requester,
    )
    session["latest_analysis"] = analysis
    session["history"].append({"role": "user", "content": user_message})

    reply, source, provider, model = _generate_chat_reply(
        session=session,
        message=user_message,
        analysis=analysis,
        analysis_mode=analysis_mode,
        llm_requester=llm_requester,
    )
    session["history"].append({"role": "assistant", "content": reply})

    return {
        "lead_id": normalized_lead_id,
        "reply": reply,
        "chat_source": source,
        "chat_mode": analysis_mode,
        "chat_provider": provider,
        "chat_model": model,
        "memory": _memory_snapshot(session),
    }



def _generate_chat_reply(
    *,
    session: dict[str, Any],
    message: str,
    analysis: dict[str, Any],
    analysis_mode: str,
    llm_requester: PromptRequester | None,
) -> tuple[str, str, str | None, str | None]:
    config = get_llm_config()
    if analysis_mode == "llm":
        if config is None:
            raise ValueError(
                "Modo LLM solicitado pero no hay API key configurada. Usa OPENAI_API_KEY, OPENROUTER_API_KEY o VOICE_SALES_AGENT_API_KEY."
            )
        reply = _chat_with_llm(session=session, message=message, analysis=analysis, config=config, llm_requester=llm_requester)
        return reply, "llm", config["provider"], config["model"]

    if analysis_mode == "auto" and config is not None:
        try:
            reply = _chat_with_llm(session=session, message=message, analysis=analysis, config=config, llm_requester=llm_requester)
            return reply, "llm", config["provider"], config["model"]
        except Exception:
            pass

    return _chat_with_heuristics(session=session, message=message, analysis=analysis), "heuristic", None, None



def _chat_with_llm(
    *,
    session: dict[str, Any],
    message: str,
    analysis: dict[str, Any],
    config: dict[str, str],
    llm_requester: PromptRequester | None,
) -> str:
    requester = llm_requester or _default_llm_requester
    payload = {
        "model": config["model"],
        "response_format": {"type": "json_object"},
        "messages": [
            {
                "role": "system",
                "content": (
                    "Eres un advisor comercial dentro de una app de leads. "
                    "Responde siempre en español y devuelve SOLO JSON válido con una clave exacta: reply. "
                    "Tu reply debe ser corto, accionable y orientado a cerrar o avanzar el lead."
                ),
            },
            {
                "role": "user",
                "content": _build_chat_prompt(session=session, message=message, analysis=analysis),
            },
        ],
        "temperature": 0.3,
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
    try:
        raw_content = response["choices"][0]["message"]["content"]
        if isinstance(raw_content, list):
            raw_content = "\n".join(
                part.get("text", "") for part in raw_content if isinstance(part, dict) and part.get("type") == "text"
            )
        data = json.loads(raw_content)
        reply = str(data["reply"]).strip()
    except Exception as exc:  # pragma: no cover - covered by fallback path tests
        raise ValueError("El LLM de chat no devolvió un JSON válido con reply") from exc
    if not reply:
        raise ValueError("El LLM de chat devolvió una respuesta vacía")
    return reply



def _build_chat_prompt(*, session: dict[str, Any], message: str, analysis: dict[str, Any]) -> str:
    history_tail = session["history"][-6:]
    return json.dumps(
        {
            "lead_id": session["lead_id"],
            "lead_text": session["lead_text"],
            "niche": session["niche"],
            "latest_analysis": analysis,
            "operator_question": message,
            "history_tail": history_tail,
            "instruction": "Devuelve JSON con una sola clave: reply.",
        },
        ensure_ascii=False,
    )



def _chat_with_heuristics(*, session: dict[str, Any], message: str, analysis: dict[str, Any]) -> str:
    normalized = message.lower()
    if "follow-up" in normalized or "follow up" in normalized or "seguimiento" in normalized:
        return (
            f"Mándale esto: {analysis['follow_up']} "
            f"Si quieres apretar más, cierra con: 'Si te encaja, hoy mismo te dejo el siguiente paso cerrado.'"
        )
    if any(token in normalized for token in ["qué le respondo", "que le respondo", "respondo", "contesto"]):
        return (
            f"Respóndele con algo así: {analysis['suggested_reply']} "
            f"Luego empuja esta acción: {analysis['next_best_action']}"
        )
    if any(token in normalized for token in ["objec", "duda", "miedo"]):
        return (
            f"La objeción principal parece ser de claridad/certeza. Resuelve rápido con una respuesta corta y remata con: {analysis['next_best_action']}"
        )
    return (
        f"Lead {analysis['priority']} con urgencia {analysis['urgency']}. "
        f"Mi recomendación: {analysis['next_best_action']} "
        f"Respuesta sugerida: {analysis['suggested_reply']}"
    )



def _memory_snapshot(session: dict[str, Any]) -> dict[str, Any]:
    history_tail = deepcopy(session["history"][-6:])
    latest_analysis = deepcopy(session["latest_analysis"])
    return {
        "lead_id": session["lead_id"],
        "lead_text": session["lead_text"],
        "niche": session["niche"],
        "message_count": len(session["history"]),
        "history_tail": history_tail,
        "latest_analysis": latest_analysis,
    }
