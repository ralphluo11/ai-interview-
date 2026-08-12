from __future__ import annotations

import argparse
import json
import mimetypes
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from .application import (
    InterviewApplication,
    SessionNotFoundError,
    build_demo_application,
)


class InterviewRequestHandler(BaseHTTPRequestHandler):
    application: InterviewApplication
    static_dir: Path

    def do_GET(self) -> None:
        path = urlparse(self.path).path
        if path == "/api/health":
            self._send_json({"status": "ok"})
            return
        if path == "/api/study":
            self._send_json(self.application.study_payload())
            return
        if path.startswith("/api/sessions/"):
            session_id = path.removeprefix("/api/sessions/").strip("/")
            if not session_id:
                self._send_error(HTTPStatus.NOT_FOUND, "route_not_found")
                return
            try:
                self._send_json(self.application.get_session(session_id))
            except SessionNotFoundError:
                self._send_error(HTTPStatus.NOT_FOUND, "session_not_found")
            return
        if path.startswith("/api/"):
            self._send_error(HTTPStatus.NOT_FOUND, "route_not_found")
            return
        self._serve_static(path)

    def do_POST(self) -> None:
        path = urlparse(self.path).path
        if path == "/api/sessions":
            self._send_json(
                self.application.create_session(),
                status=HTTPStatus.CREATED,
            )
            return
        if path.startswith("/api/sessions/") and path.endswith("/answers"):
            session_id = path.removeprefix("/api/sessions/").removesuffix("/answers").strip("/")
            try:
                payload = self._read_json()
                final_transcript = payload.get("final_transcript")
                if not isinstance(final_transcript, str):
                    self._send_error(
                        HTTPStatus.BAD_REQUEST,
                        "final_transcript_must_be_a_string",
                    )
                    return
                result = self.application.submit_answer(
                    session_id=session_id,
                    final_transcript=final_transcript,
                )
                self._send_json(result)
            except SessionNotFoundError:
                self._send_error(HTTPStatus.NOT_FOUND, "session_not_found")
            except ValueError as exc:
                self._send_error(HTTPStatus.BAD_REQUEST, str(exc))
            return
        self._send_error(HTTPStatus.NOT_FOUND, "route_not_found")

    def log_message(self, format: str, *args: Any) -> None:
        return

    def _read_json(self) -> dict:
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError as exc:
            raise ValueError("invalid_content_length") from exc
        if length <= 0:
            return {}
        try:
            payload = json.loads(self.rfile.read(length))
        except (json.JSONDecodeError, UnicodeDecodeError) as exc:
            raise ValueError("invalid_json") from exc
        if not isinstance(payload, dict):
            raise ValueError("json_body_must_be_an_object")
        return payload

    def _serve_static(self, request_path: str) -> None:
        relative = "index.html" if request_path == "/" else request_path.lstrip("/")
        candidate = (self.static_dir / relative).resolve()
        static_root = self.static_dir.resolve()
        if static_root not in candidate.parents and candidate != static_root:
            self._send_error(HTTPStatus.NOT_FOUND, "file_not_found")
            return
        if not candidate.is_file():
            self._send_error(HTTPStatus.NOT_FOUND, "file_not_found")
            return

        content_type, _ = mimetypes.guess_type(candidate.name)
        data = candidate.read_bytes()
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", content_type or "application/octet-stream")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def _send_json(
        self,
        payload: dict,
        status: HTTPStatus = HTTPStatus.OK,
    ) -> None:
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def _send_error(self, status: HTTPStatus, code: str) -> None:
        self._send_json({"error": code}, status=status)


def build_server(
    host: str,
    port: int,
    application: InterviewApplication,
    static_dir: str | Path,
) -> ThreadingHTTPServer:
    handler = type(
        "ConfiguredInterviewRequestHandler",
        (InterviewRequestHandler,),
        {
            "application": application,
            "static_dir": Path(static_dir),
        },
    )
    return ThreadingHTTPServer((host, port), handler)


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the AI UX interview prototype.")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()

    project_root = Path(__file__).resolve().parents[2]
    application = build_demo_application(project_root)
    server = build_server(
        host=args.host,
        port=args.port,
        application=application,
        static_dir=project_root / "static",
    )
    print(f"AI UX interview prototype: http://{args.host}:{args.port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
