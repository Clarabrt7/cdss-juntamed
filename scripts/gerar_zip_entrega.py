"""Empacotador limpo da Entrega 3 (IMD0401 / UFRN) — exclui .git, .venv, node_modules, .env e data/raw."""

from __future__ import annotations

import argparse
from pathlib import Path
import zipfile

ROOT = Path(__file__).resolve().parents[1]

DIRETORIOS_EXCLUIDOS = {
    ".git",
    ".venv",
    "venv",
    "__pycache__",
    ".pytest_cache",
    ".mypy_cache",
    ".ruff_cache",
    "node_modules",
    "dist",
    "build",
    "docs",
}

ARQUIVOS_EXCLUIDOS = {
    ".env",
    ".DS_Store",
    "Thumbs.db",
}

EXTENSOES_EXCLUIDAS = {
    ".pyc",
    ".pyo",
    ".zip",
    ".log",
    ".db",
    ".sqlite",
    ".sqlite3",
}


def deve_incluir(caminho: Path, raiz: Path) -> bool:
    rel = caminho.relative_to(raiz)
    partes = set(rel.parts)

    if partes & DIRETORIOS_EXCLUIDOS:
        return False

    # Exclui arquivos brutos pesados em data/raw/ e data/processed/ (mantém apenas .gitkeep)
    if len(rel.parts) >= 2 and rel.parts[0] == "data" and caminho.name != ".gitkeep":
        return False

    if caminho.name in ARQUIVOS_EXCLUIDOS:
        return False

    if caminho.suffix.lower() in EXTENSOES_EXCLUIDAS:
        return False

    return True


def gerar_zip(destino: Path) -> tuple[Path, int, int]:
    destino.parent.mkdir(parents=True, exist_ok=True)
    arquivos_adicionados = 0

    with zipfile.ZipFile(destino, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
        for caminho in sorted(ROOT.rglob("*")):
            if not caminho.is_file():
                continue
            if caminho.resolve() == destino.resolve():
                continue
            if not deve_incluir(caminho, ROOT):
                continue
            arcname = Path("cdss-juntamed") / caminho.relative_to(ROOT)
            zf.write(caminho, arcname.as_posix())
            arquivos_adicionados += 1

    tamanho_bytes = destino.stat().st_size
    return destino, arquivos_adicionados, tamanho_bytes


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Gera o arquivo .zip limpo do protótipo CDSS-JuntaMed para a Entrega 3."
    )
    parser.add_argument(
        "--saida",
        default=str(ROOT / "dist" / "cdss-juntamed-entrega3.zip"),
        help="Caminho do arquivo .zip de saída (padrão: dist/cdss-juntamed-entrega3.zip).",
    )
    args = parser.parse_args()
    destino = Path(args.saida)
    if not destino.is_absolute():
        destino = ROOT / destino

    caminho_final, qtd, tamanho = gerar_zip(destino)
    print(f"ZIP gerado com sucesso: {caminho_final}")
    print(f"Arquivos incluídos: {qtd} | Tamanho: {tamanho / 1024:.1f} KB")


if __name__ == "__main__":
    main()
