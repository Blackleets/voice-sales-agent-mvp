from __future__ import annotations

import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

from voice_sales_agent_mvp.analysis import analyze_lead, llm_ready
from voice_sales_agent_mvp.conversation import chat_with_lead, session_count

PACKAGE_DIR = Path(__file__).resolve().parent
PROJECT_DIR = PACKAGE_DIR.parent
STATIC_DIR = PROJECT_DIR / "static"
INDEX_FILE = STATIC_DIR / "index.html"


class VoiceSalesRequestHandler(BaseHTTPRequestHandler):
    server_version = "VoiceSalesAgentMVP/0.3"

    def _send_json(self, status: int, payload: dict[str, Any]) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _send_file(self, path: Path, content_type: str) -> None:
        body = path.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        if self.path in {"/", "/index.html"}:
            self._send_file(INDEX_FILE, "text/html; charset=utf-8")
            return
        if self.path == "/health":
            self._send_json(
                200,
                {
                    "ok": True,
                    "service": "voice-sales-agent-mvp",
                    "ui": "/",
                    "analyze_endpoint": "/analyze",
                    "chat_endpoint": "/chat",
                    "llm_ready": llm_ready(),
                    "default_analysis_mode": "auto",
                    "lead_sessions": session_count(),
                },
            )
            return
        self._send_json(404, {"ok": False, "error": "Not found"})

    def do_POST(self) -> None:
        if self.path == "/analyze":
            self._handle_analyze()
            return
        if self.path == "/chat":
            self._handle_chat()
            return
        self._send_json(404, {"ok": False, "error": "Not found"})

    def _handle_analyze(self) -> None:
        try:
            payload = self._read_json_payload()
            lead_text = payload.get("lead_text", "")
            niche = payload.get("niche", "general")
            analysis_mode = payload.get("analysis_mode", "auto")
            analysis = analyze_lead(lead_text, niche=niche, analysis_mode=analysis_mode)
            self._send_json(200, {"ok": True, "analysis": analysis})
        except ValueError as exc:
            self._send_json(400, {"ok": False, "error": str(exc)})
        except json.JSONDecodeError:
            self._send_json(400, {"ok": False, "error": "JSON inválido"})
        except Exception as exc:  # pragma: no cover - fallback guardrail
            self._send_json(500, {"ok": False, "error": f"Error interno: {exc}"})

    def _handle_chat(self) -> None:
        try:
            payload = self._read_json_payload()
            chat = chat_with_lead(
                lead_id=payload.get("lead_id", ""),
                lead_text=payload.get("lead_text"),
                niche=payload.get("niche", "general"),
                message=payload.get("message", ""),
                analysis_mode=payload.get("analysis_mode", "auto"),
            )
            self._send_json(200, {"ok": True, "chat": chat})
        except ValueError as exc:
            self._send_json(400, {"ok": False, "error": str(exc)})
        except json.JSONDecodeError:
            self._send_json(400, {"ok": False, "error": "JSON inválido"})
        except Exception as exc:  # pragma: no cover - fallback guardrail
            self._send_json(500, {"ok": False, "error": f"Error interno: {exc}"})

    def _read_json_payload(self) -> dict[str, Any]:
        content_length = int(self.headers.get("Content-Length", "0"))
        return json.loads(self.rfile.read(content_length).decode("utf-8"))

    def log_message(self, format: str, *args: Any) -> None:
        return


def create_server(host: str = "127.0.0.1", port: int = 18087) -> ThreadingHTTPServer:
    return ThreadingHTTPServer((host, port), VoiceSalesRequestHandler)
