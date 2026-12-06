"""Ponto de entrada mínimo do MVP em Clean Architecture."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from cdss_juntamed.dependencies import build_controller


def main() -> None:
    controller = build_controller(ROOT)
    print("[Health]", controller.health())

    sync = controller.sincronizar_cnes_web()
    print("[CNES Web -> PostgreSQL]", sync)

    unidades = controller.listar_unidades(limite=3)
    print("[Amostra Unidades]", unidades)


if __name__ == "__main__":
    main()
