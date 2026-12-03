"""Adaptador HTTP mínimo (stdlib) expondo CdssController como micro API."""

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import re
from urllib.parse import parse_qs, urlparse

from cdss_juntamed.controller.cdss_controller import CdssController


def criar_handler(controller: CdssController):
    class MicroApiHandler(BaseHTTPRequestHandler):
        def _send_json(self, status: int, payload: object) -> None:
            body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
            self.send_header("Access-Control-Allow-Headers", "Content-Type")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def _read_json(self) -> dict:
            length = int(self.headers.get("Content-Length", "0"))
            if length <= 0:
                return {}
            return json.loads(self.rfile.read(length).decode("utf-8"))

        def do_OPTIONS(self) -> None:
            self._send_json(204, {})

        def do_GET(self) -> None:
            parsed = urlparse(self.path)
            qs = parse_qs(parsed.query)

            if parsed.path == "/health":
                self._send_json(200, controller.health())
                return

            if parsed.path == "/api/unidades":
                limite = int(qs.get("limite", ["10"])[0])
                self._send_json(200, {"unidades": controller.listar_unidades(limite=limite)})
                return

            match_ex = re.fullmatch(r"/api/atendimentos/(\d+)/exames-criticos", parsed.path)
            if match_ex:
                hadm_id = int(match_ex.group(1))
                limite = int(qs.get("limite", ["20"])[0])
                res = controller.listar_exames_criticos(hadm_id=hadm_id, limite=limite)
                self._send_json(200 if res["ok"] else 400, res)
                return

            self._send_json(404, {"erro": "Rota não encontrada."})

        def do_POST(self) -> None:
            parsed = urlparse(self.path)

            if parsed.path == "/api/cnes/sincronizar":
                try:
                    self._send_json(200, controller.sincronizar_cnes_web())
                except Exception as exc:
                    self._send_json(502, {"erro": f"Falha ao consumir CNES web: {exc}"})
                return

            match_presc = re.fullmatch(r"/api/atendimentos/(\d+)/prescrever", parsed.path)
            if match_presc:
                hadm_id = int(match_presc.group(1))
                body = self._read_json()
                res = controller.prescrever(
                    hadm_id=hadm_id,
                    num_registro=str(body.get("num_registro", "")),
                    posologia=str(body.get("posologia", "")),
                )
                self._send_json(200 if res["ok"] else 400, res)
                return

            match_junta = re.fullmatch(r"/api/atendimentos/(\d+)/junta", parsed.path)
            if match_junta:
                hadm_id = int(match_junta.group(1))
                body = self._read_json()
                try:
                    res = controller.convocar_junta(
                        hadm_id=hadm_id,
                        hipotese=str(body.get("hipotese", "")),
                    )
                    self._send_json(200, res)
                except NotImplementedError as exc:
                    self._send_json(501, {"erro": str(exc)})
                return

            self._send_json(404, {"erro": "Rota não encontrada."})

        def log_message(self, format: str, *args) -> None:
            return

    return MicroApiHandler


def iniciar_micro_api(
    controller: CdssController, host: str = "127.0.0.1", port: int = 8000
) -> ThreadingHTTPServer:
    return ThreadingHTTPServer((host, port), criar_handler(controller))
