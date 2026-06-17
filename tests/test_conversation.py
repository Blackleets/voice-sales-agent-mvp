from voice_sales_agent_mvp.conversation import chat_with_lead, reset_sessions


def setup_function():
    reset_sessions()



def test_chat_creates_lead_memory_and_persists_history():
    first = chat_with_lead(
        lead_id="lead-001",
        lead_text="Hola, quiero precio para una landing y la necesito esta semana.",
        niche="general",
        message="¿Qué le respondo para intentar cerrar hoy?",
        analysis_mode="heuristic",
    )

    assert first["lead_id"] == "lead-001"
    assert first["memory"]["message_count"] == 2
    assert first["memory"]["lead_text"] == "Hola, quiero precio para una landing y la necesito esta semana."
    assert first["memory"]["latest_analysis"]["analysis_source"] == "heuristic"
    assert "cerrar" in first["reply"].lower() or "responder" in first["reply"].lower()

    second = chat_with_lead(
        lead_id="lead-001",
        message="Ahora dame un follow-up corto si no responde hoy.",
        analysis_mode="heuristic",
    )

    assert second["lead_id"] == "lead-001"
    assert second["memory"]["message_count"] == 4
    assert len(second["memory"]["history_tail"]) == 4
    assert "follow-up" in second["reply"].lower() or "seguimiento" in second["reply"].lower()



def test_chat_requires_existing_or_new_lead_text():
    try:
        chat_with_lead(
            lead_id="lead-missing",
            message="¿Qué hago con este lead?",
            analysis_mode="heuristic",
        )
    except ValueError as exc:
        assert "lead_text" in str(exc)
    else:
        raise AssertionError("Expected ValueError when creating a new lead session without lead_text")



def test_chat_forced_llm_requires_credentials(monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    monkeypatch.delenv("VOICE_SALES_AGENT_API_KEY", raising=False)

    try:
        chat_with_lead(
            lead_id="lead-llm",
            lead_text="Necesito una landing urgente.",
            message="¿Qué le respondo?",
            analysis_mode="llm",
        )
    except ValueError as exc:
        assert "api key" in str(exc).lower()
    else:
        raise AssertionError("Expected ValueError for llm chat mode without credentials")



def test_chat_llm_mode_uses_remote_reply_when_configured(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")
    monkeypatch.setenv("OPENAI_MODEL", "gpt-test")

    calls = {"count": 0}

    def fake_requester(url, headers, payload, timeout):
        calls["count"] += 1
        if calls["count"] == 1:
            return {
                "choices": [
                    {
                        "message": {
                            "content": '{"intent":"pedir precio / evaluar compra","urgency":"alta","priority":"alta","close_score":88,"suggested_reply":"Hola, hoy te dejo propuesta base.","next_best_action":"Empujar a propuesta.","follow_up":"Si no responde hoy, reenviar CTA."}'
                        }
                    }
                ]
            }
        return {
            "choices": [
                {
                    "message": {
                        "content": '{"reply":"Respóndele con una propuesta corta, urgencia clara y CTA a llamada hoy."}'
                    }
                }
            ]
        }

    result = chat_with_lead(
        lead_id="lead-remote",
        lead_text="Necesito una landing urgente y quiero precio hoy.",
        message="¿Qué le respondo para cerrar hoy?",
        analysis_mode="llm",
        llm_requester=fake_requester,
    )

    assert result["reply"] == "Respóndele con una propuesta corta, urgencia clara y CTA a llamada hoy."
    assert result["chat_source"] == "llm"
    assert result["chat_model"] == "gpt-test"
    assert result["memory"]["latest_analysis"]["analysis_source"] == "llm"
