"""Script único e idempotente de carga de dados públicos (CNES + ANVISA + MIMIC-IV + SOFA)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from cdss_juntamed.dependencies import build_controller


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Carrega as fontes públicas do CDSS-JuntaMed (OpenDataSUS/CNES, ANVISA e "
            "PhysioNet MIMIC-IV Demo) passando por staging (stg_*) e etl_audit_log."
        )
    )
    parser.add_argument(
        "--modo",
        choices=("auto", "web", "local", "demo"),
        default="auto",
        help=(
            "auto: usa API CNES + arquivos locais se existirem (ou amostra oficial reprodutível); "
            "web: prioriza fontes online; local: exige arquivos em data/raw/; demo: modo offline rápido."
        ),
    )
    parser.add_argument(
        "--baixar-fontes",
        action="store_true",
        help="Baixa automaticamente o CSV da ANVISA e os .csv.gz do PhysioNet MIMIC-IV Demo v2.2 para data/raw/.",
    )
    parser.add_argument(
        "--limite-cnes",
        type=int,
        default=10,
        help="Número máximo de estabelecimentos CNES a sincronizar (padrão: 10).",
    )
    parser.add_argument(
        "--limite-anvisa",
        type=int,
        default=250,
        help="Número máximo de medicamentos ANVISA a carregar (padrão: 250).",
    )
    parser.add_argument(
        "--limite-mimic",
        type=int,
        default=25,
        help="Número máximo de pacientes MIMIC-IV a carregar (padrão: 25).",
    )
    parser.add_argument(
        "--limite-exames",
        type=int,
        default=300,
        help="Número máximo de exames laboratoriais MIMIC-IV a carregar (padrão: 300).",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    print("=" * 72, flush=True)
    print("CDSS-JuntaMed :: Pipeline ETL em Duplo Estágio (stg_* -> Produção)", flush=True)
    print("=" * 72, flush=True)
    print(f"Modo: {args.modo} | Baixar fontes: {args.baixar_fontes}", flush=True)
    print("Conectando ao PostgreSQL e validando esquema...", flush=True)

    controller = build_controller(ROOT, limite_cnes=args.limite_cnes)
    print("Banco pronto. Executando carga (CNES -> ANVISA -> MIMIC-IV -> SOFA)...", flush=True)
    resumo = controller.carregar_dados_etl(
        modo=args.modo,
        baixar_fontes=args.baixar_fontes,
        limite_anvisa=args.limite_anvisa,
        limite_pacientes=args.limite_mimic,
        limite_exames=args.limite_exames,
    )

    cnes = resumo["cnes"]
    cnes_det = cnes.get("detalhes") or {}
    anvisa = resumo["anvisa"]
    mimic = resumo["mimic"]
    mimic_det = mimic.get("detalhes") or {}

    print("\n[1/4] OpenDataSUS / CNES")
    print(
        f"  Unidades: {cnes_det.get('unidades_salvas', 0)} | "
        f"Médicos: {cnes_det.get('medicos_salvos', 0)} | "
        f"Lotações (R1): {cnes_det.get('lotacoes_salvas', 0)} | "
        f"Rejeições: {cnes.get('rejeitados', 0)}"
    )

    print("\n[2/4] ANVISA (Catálogo de Medicamentos)")
    print(
        f"  Staging: {anvisa.get('staging_inseridos', 0)} | "
        f"Promovidos: {anvisa.get('promovidos', 0)} | "
        f"Rejeições: {anvisa.get('rejeitados', 0)}"
    )

    print("\n[3/4] PhysioNet MIMIC-IV Clinical Demo (1FN Alergias / 3FN Exames)")
    print(
        f"  Pacientes: {mimic_det.get('pacientes', 0)} | "
        f"Atendimentos: {mimic_det.get('atendimentos', 0)} | "
        f"Exames únicos: {mimic_det.get('exames', 0)} | "
        f"Rejeições: {mimic.get('rejeitados', 0)}"
    )

    print("\n[4/4] Escore SOFA (FN-10)")
    print(f"  Atendimentos recalculados: {resumo.get('sofa_recalculados', 0)}")

    print("\n" + "-" * 72)
    print(
        f"Carga finalizada com sucesso! Total de rejeições auditadas em etl_audit_log: "
        f"{resumo.get('total_rejeicoes', 0)}"
    )
    print("-" * 72)


if __name__ == "__main__":
    main()
