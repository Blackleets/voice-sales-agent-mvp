from voice_sales_agent_mvp.analysis import analyze_lead


def test_clinic_price_and_availability_is_high_priority():
    result = analyze_lead(
        "Hola, vi vuestro anuncio. Quería saber precio para una limpieza dental y si tenéis cita esta semana.",
        niche="clinic",
    )

    assert result["intent"] == "pedir precio / reservar"
    assert result["urgency"] == "media-alta"
    assert result["priority"] == "alta"
    assert result["close_score"] >= 75
    assert "cita" in result["next_best_action"]
    assert "Hola" in result["suggested_reply"]
    assert result["analysis_source"] == "heuristic"


def test_real_estate_visit_request_is_high_urgency():
    result = analyze_lead(
        "Buenas, vi el piso de 3 habitaciones. ¿Sigue disponible? También quería saber si se puede visitar esta semana.",
        niche="realestate",
    )

    assert result["intent"] == "confirmar disponibilidad / agendar visita"
    assert result["urgency"] == "alta"
    assert result["priority"] == "alta"
    assert result["close_score"] >= 80
    assert "visita" in result["suggested_reply"].lower()



def test_b2b_agency_request_is_demo_first_not_hard_close():
    result = analyze_lead(
        "Hola, estamos buscando alguien que nos ayude con captación de leads y seguimiento comercial. ¿Cómo trabajáis?",
        niche="agency",
    )

    assert result["intent"] == "evaluar servicio / pedir información"
    assert result["urgency"] == "media"
    assert result["priority"] == "media-alta"
    assert 60 <= result["close_score"] <= 79
    assert "demo" in result["next_best_action"].lower()



def test_blank_input_raises_value_error():
    try:
        analyze_lead("   ", niche="general")
    except ValueError as exc:
        assert "vacío" in str(exc).lower()
    else:
        raise AssertionError("Expected ValueError for blank lead text")



def test_explicit_llm_mode_requires_config(monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    monkeypatch.delenv("VOICE_SALES_AGENT_API_KEY", raising=False)

    try:
        analyze_lead("Necesito una landing urgente para esta semana", analysis_mode="llm")
    except ValueError as exc:
        assert "api key" in str(exc).lower()
    else:
        raise AssertionError("Expected ValueError when LLM mode has no API key configured")



def test_llm_mode_uses_remote_analysis_when_configured(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")
    monkeypatch.setenv("OPENAI_MODEL", "gpt-test")

    captured = {}

    def fake_requester(url, headers, payload, timeout):
        captured["url"] = url
        captured["headers"] = headers
        captured["payload"] = payload
        captured["timeout"] = timeout
        return {
            "choices": [
                {
                    "message": {
                        "content": '{"intent":"pedir precio / evaluar compra","urgency":"alta","priority":"alta","close_score":91,"suggested_reply":"Hola, sí. Si quieres, hoy te dejo una propuesta base y cerramos siguiente paso.","next_best_action":"Empujar a propuesta hoy.","follow_up":"Si no responde hoy, reenviar con CTA concreta."}'
                    }
                }
            ]
        }

    result = analyze_lead(
        "Necesito una landing urgente para esta semana y quiero presupuesto hoy.",
        niche="general",
        analysis_mode="llm",
        llm_requester=fake_requester,
    )

    assert result == {
        "intent": "pedir precio / evaluar compra",
        "urgency": "alta",
        "priority": "alta",
        "close_score": 91,
        "suggested_reply": "Hola, sí. Si quieres, hoy te dejo una propuesta base y cerramos siguiente paso.",
        "next_best_action": "Empujar a propuesta hoy.",
        "follow_up": "Si no responde hoy, reenviar con CTA concreta.",
        "analysis_source": "llm",
        "analysis_mode": "llm",
        "analysis_provider": "openai",
        "analysis_model": "gpt-test",
    }
    assert captured["url"] == "https://api.openai.com/v1/chat/completions"
    assert captured["headers"]["Authorization"] == "Bearer test-key"
    assert captured["payload"]["response_format"] == {"type": "json_object"}
    assert captured["timeout"] == 30



def test_auto_mode_falls_back_to_heuristic_when_llm_call_fails(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")

    def fake_requester(url, headers, payload, timeout):
        raise RuntimeError("upstream timeout")

    result = analyze_lead(
        "Hola, quiero presupuesto para una landing y la necesito cuanto antes.",
        niche="general",
        analysis_mode="auto",
        llm_requester=fake_requester,
    )

    assert result["analysis_source"] == "heuristic"
    assert result["analysis_mode"] == "auto"
    assert result["close_score"] >= 58
