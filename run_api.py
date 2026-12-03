"""Sobe a micro API HTTP local para o frontend React/Vite consumir."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from cdss_juntamed.controller import iniciar_micro_api
from cdss_juntamed.dependencies import build_controller


def main() -> None:
    controller = build_controller(ROOT)
    server = iniciar_micro_api(controller, host="127.0.0.1", port=8000)
    print("Micro API CDSS-JuntaMed rodando em http://127.0.0.1:8000 (Ctrl+C para encerrar)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        server.server_close()


if __name__ == "__main__":
    main()
