import json
import threading
import time
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from voice_sales_agent_mvp.conversation import reset_sessions
from voice_sales_agent_mvp.server import create_server



def setup_function():
    reset_sessions()



def test_health_endpoint_reports_service_metadata():
    server = create_server("127.0.0.1", 0)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    time.sleep(0.05)
    try:
        host, port = server.server_address
        with urlopen(f"http://{host}:{port}/health") as response:
            payload = json.loads(response.read().decode("utf-8"))
        assert payload["ok"] is True
        assert payload["service"] == "voice-sales-agent-mvp"
        assert payload["analyze_endpoint"] == "/analyze"
        assert payload["chat_endpoint"] == "/chat"
        assert payload["llm_ready"] is False
        assert payload["default_analysis_mode"] == "auto"
        assert payload["lead_sessions"] == 0
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=1)



def test_analyze_endpoint_returns_structured_analysis():
    server = create_server("127.0.0.1", 0)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    time.sleep(0.05)
    try:
        host, port = server.server_address
        body = json.dumps({
            "lead_text": "Hola, vi vuestro anuncio. Quería saber precio para una limpieza dental y si tenéis cita esta semana.",
            "niche": "clinic",
        }).encode("utf-8")
        request = Request(
            f"http://{host}:{port}/analyze",
            data=body,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urlopen(request) as response:
            payload = json.loads(response.read().decode("utf-8"))
        assert payload["ok"] is True
        assert payload["analysis"]["priority"] == "alta"
        assert payload["analysis"]["intent"] == "pedir precio / reservar"
        assert payload["analysis"]["analysis_source"] == "heuristic"
        assert payload["analysis"]["analysis_mode"] == "auto"
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=1)



def test_analyze_endpoint_rejects_explicit_llm_mode_without_key():
    server = create_server("127.0.0.1", 0)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    time.sleep(0.05)
    try:
        host, port = server.server_address
        body = json.dumps({
            "lead_text": "Necesito una landing urgente para esta semana.",
            "niche": "general",
            "analysis_mode": "llm",
        }).encode("utf-8")
        request = Request(
            f"http://{host}:{port}/analyze",
            data=body,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            urlopen(request)
        except HTTPError as exc:
            payload = json.loads(exc.read().decode("utf-8"))
            assert exc.code == 400
            assert payload["ok"] is False
            assert "api key" in payload["error"].lower()
        else:
            raise AssertionError("Expected HTTP 400 when explicit llm mode has no API key")
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=1)



def test_chat_endpoint_persists_lead_memory_across_requests():
    server = create_server("127.0.0.1", 0)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    time.sleep(0.05)
    try:
        host, port = server.server_address
        body = json.dumps({
            "lead_id": "lead-001",
            "lead_text": "Hola, quiero presupuesto para una landing y la necesito esta semana.",
            "niche": "general",
            "message": "¿Qué le respondo para intentar cerrar hoy?",
            "analysis_mode": "heuristic",
        }).encode("utf-8")
        request = Request(
            f"http://{host}:{port}/chat",
            data=body,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urlopen(request) as response:
            first_payload = json.loads(response.read().decode("utf-8"))

        assert first_payload["ok"] is True
        assert first_payload["chat"]["lead_id"] == "lead-001"
        assert first_payload["chat"]["memory"]["message_count"] == 2
        assert first_payload["chat"]["chat_source"] == "heuristic"

        body = json.dumps({
            "lead_id": "lead-001",
            "message": "Dame un follow-up corto si no responde hoy.",
            "analysis_mode": "heuristic",
        }).encode("utf-8")
        request = Request(
            f"http://{host}:{port}/chat",
            data=body,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urlopen(request) as response:
            second_payload = json.loads(response.read().decode("utf-8"))

        assert second_payload["ok"] is True
        assert second_payload["chat"]["memory"]["message_count"] == 4
        assert len(second_payload["chat"]["memory"]["history_tail"]) == 4

        with urlopen(f"http://{host}:{port}/health") as response:
            health_payload = json.loads(response.read().decode("utf-8"))
        assert health_payload["lead_sessions"] == 1
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=1)



def test_chat_endpoint_requires_lead_text_for_new_session():
    server = create_server("127.0.0.1", 0)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    time.sleep(0.05)
    try:
        host, port = server.server_address
        body = json.dumps({
            "lead_id": "lead-missing",
            "message": "¿Qué hago con este lead?",
            "analysis_mode": "heuristic",
        }).encode("utf-8")
        request = Request(
            f"http://{host}:{port}/chat",
            data=body,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            urlopen(request)
        except HTTPError as exc:
            payload = json.loads(exc.read().decode("utf-8"))
            assert exc.code == 400
            assert payload["ok"] is False
            assert "lead_text" in payload["error"]
        else:
            raise AssertionError("Expected HTTP 400 when creating a session without lead_text")
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=1)