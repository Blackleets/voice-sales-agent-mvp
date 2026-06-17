import json
import re
import sys
from dataclasses import dataclass, asdict
from typing import Any, Dict, List, Optional, Tuple


SERVICE_HINTS = {
    "landing": (250, 600),
    "landing page": (250, 600),
    "pagina web": (300, 900),
    "sitio web": (400, 1200),
    "bot": (150, 700),
    "bot de telegram": (150, 450),
    "automatizacion": (200, 1000),
    "crm": (300, 1200),
    "embudo": (200, 800),
    "inmobiliaria": (200, 700),
}

HOT_WORDS = [
    "urgente", "hoy", "esta semana", "cuanto antes", "rápido", "rapido",
    "cerrar", "empezar ya", "necesito ya", "lanzamiento", "esta misma semana"
]

INTENT_MAP = {
    "landing": "landing_page",
    "landing page": "landing_page",
    "pagina web": "website",
    "sitio web": "website",
    "bot": "bot",
    "telegram": "telegram_bot",
    "automatizacion": "automation",
    "crm": "crm_setup",
    "seguimiento": "follow_up_automation",
    "whatsapp": "whatsapp_sales_flow",
    "citas": "appointments",
    "cotizacion": "quote_request",
    "presupuesto": "quote_request",
}


@dataclass
class Analysis:
    lead_score: int
    temperature: str
    intent: str
    urgency: str
    budget_detected: Optional[int]
    quoted_range: Dict[str, int]
    missing_fields: List[str]
    next_action: str
    reply_suggestion: str
    follow_up: Dict[str, str]


def normalize_text(payload: Dict[str, Any]) -> str:
    transcript = (payload.get("transcript") or "").strip()
    text = (payload.get("text") or "").strip()
    source = transcript if transcript else text
    return source.lower().strip()


def detect_budget(text: str) -> Optional[int]:
    patterns = [
        r"(\d{2,5})\s*(usd|dolares|dólares|eur|euros|€|\$)",
        r"presupuesto\s*(?:de|es|seria|sería|ronda|aprox|aproximado)?\s*(\d{2,5})",
        r"tengo\s*(\d{2,5})\s*(?:de presupuesto)?",
    ]
    for pattern in patterns:
        m = re.search(pattern, text, re.IGNORECASE)
        if m:
            try:
                return int(m.group(1))
            except (TypeError, ValueError):
                continue
    return None


def detect_intent(text: str, catalog: List[str]) -> str:
    for service in sorted(catalog, key=len, reverse=True):
        if service.lower() in text:
            return service.lower().replace(" ", "_")
    for token, mapped in INTENT_MAP.items():
        if token in text:
            return mapped
    return "general_inquiry"


def price_range_for_intent(intent: str, catalog: List[str]) -> Tuple[int, int]:
    normalized_catalog = [c.lower() for c in catalog]
    for label, price_range in SERVICE_HINTS.items():
        if label in intent.replace("_", " "):
            return price_range
    for item in normalized_catalog:
        for label, price_range in SERVICE_HINTS.items():
            if label in item:
                return price_range
    return (150, 500)


def detect_urgency(text: str) -> str:
    for hot_word in HOT_WORDS:
        if hot_word in text:
            return "alta"
    if any(word in text for word in ["este mes", "pronto", "cuando puedas"]):
        return "media"
    return "baja"


def score_lead(text: str, urgency: str, budget: Optional[int]) -> int:
    score = 40

    if urgency == "alta":
        score += 20
    elif urgency == "media":
        score += 10

    if budget is not None:
        if budget >= 300:
            score += 20
        elif budget >= 150:
            score += 10
        else:
            score += 2

    if any(word in text for word in ["quiero", "necesito", "busco", "contratar", "me interesa"]):
        score += 10

    if any(word in text for word in ["hablemos", "llamada", "agenda", "cotizacion", "presupuesto"]):
        score += 10

    return max(0, min(100, score))


def temperature_from_score(score: int) -> str:
    if score >= 75:
        return "hot"
    if score >= 55:
        return "warm"
    return "cold"


def detect_missing_fields(payload: Dict[str, Any], budget: Optional[int], intent: str) -> List[str]:
    missing = []
    if not payload.get("customer_name"):
        missing.append("customer_name")
    if budget is None:
        missing.append("budget")
    if intent == "general_inquiry":
        missing.append("service_scope")
    return missing


def next_action(temperature: str, urgency: str, missing_fields: List[str]) -> str:
    if temperature == "hot" and urgency == "alta":
        return "responder_en_menos_de_5_min_y_ofrecer_llamada"
    if missing_fields:
        return "pedir_datos_faltantes_y_filtrar_lead"
    if temperature == "warm":
        return "enviar_rango_precio_y_pedir_objetivo"
    return "seguir_con_plantilla_y_programar_follow_up"


def quote_range(base_range: Tuple[int, int], budget: Optional[int]) -> Dict[str, int]:
    low, high = base_range
    if budget is None:
        return {"min": low, "max": high}
    if budget < low:
        return {"min": max(50, int(budget * 0.8)), "max": low}
    if budget > high:
        return {"min": low, "max": min(int(budget * 1.1), high + 500)}
    return {"min": low, "max": high}


def build_reply(payload: Dict[str, Any], intent: str, urgency: str, quoted: Dict[str, int], missing_fields: List[str]) -> str:
    name = payload.get("customer_name") or "hola"
    opener = f"Hola {name}, gracias por escribir."
    service_line = f"Por lo que me cuentas, lo que necesitas encaja con **{intent.replace('_', ' ')}**."
    price_line = f"Una referencia inicial estaría entre **{quoted['min']} y {quoted['max']} USD**."
    urgency_line = "Veo que lo necesitas con prioridad, así que puedo ayudarte a definir el siguiente paso hoy mismo." if urgency == "alta" else "Si quieres, te puedo orientar con una propuesta inicial y siguiente paso."

    questions = []
    if "budget" in missing_fields:
        questions.append("qué presupuesto aproximado tienes")
    if "service_scope" in missing_fields:
        questions.append("qué alcance exacto necesitas")

    if questions:
        ask = "Para afinarlo mejor, dime " + " y ".join(questions) + "."
    else:
        ask = "Si te cuadra, te paso propuesta corta o te dejo una llamada de 10 minutos."

    return " ".join([opener, service_line, price_line, urgency_line, ask])


def build_follow_up(temperature: str, urgency: str) -> Dict[str, str]:
    if temperature == "hot":
        return {
            "when": "4h",
            "message": "Hola, te escribo para saber si quieres que te deje la propuesta cerrada hoy."
        }
    if urgency == "media":
        return {
            "when": "24h",
            "message": "Hola, ¿quieres que te deje una propuesta simple con precio y tiempos?"
        }
    return {
        "when": "48h",
        "message": "Hola, retomo esto por si todavía necesitas ayuda con tu proyecto."
    }


def analyze(payload: Dict[str, Any]) -> Analysis:
    catalog = payload.get("service_catalog") or []
    text = normalize_text(payload)
    budget = detect_budget(text)
    intent = detect_intent(text, catalog)
    urgency = detect_urgency(text)
    score = score_lead(text, urgency, budget)
    temp = temperature_from_score(score)
    quoted = quote_range(price_range_for_intent(intent, catalog), budget)
    missing = detect_missing_fields(payload, budget, intent)
    action = next_action(temp, urgency, missing)
    reply = build_reply(payload, intent, urgency, quoted, missing)
    follow = build_follow_up(temp, urgency)
    return Analysis(
        lead_score=score,
        temperature=temp,
        intent=intent,
        urgency=urgency,
        budget_detected=budget,
        quoted_range=quoted,
        missing_fields=missing,
        next_action=action,
        reply_suggestion=reply,
        follow_up=follow,
    )


def read_payload() -> Dict[str, Any]:
    if len(sys.argv) > 1:
        with open(sys.argv[1], "r", encoding="utf-8") as fh:
            return json.load(fh)
    raw = sys.stdin.read().strip()
    if not raw:
        raise SystemExit("No se recibió JSON por archivo ni stdin")
    return json.loads(raw)


def main() -> None:
    payload = read_payload()
    result = analyze(payload)
    output = {
        "input": payload,
        "analysis": asdict(result),
    }
    print(json.dumps(output, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
