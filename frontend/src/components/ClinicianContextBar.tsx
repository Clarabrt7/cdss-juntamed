import type { CorpoClinicoItem } from '../types/api';

interface ClinicianContextBarProps {
  corpoClinico: CorpoClinicoItem[];
  selecionado: CorpoClinicoItem | null;
  onSelecionar: (item: CorpoClinicoItem | null) => void;
}

export function ClinicianContextBar({
  corpoClinico,
  selecionado,
  onSelecionar,
}: ClinicianContextBarProps) {
  const chaveAtual = selecionado ? `${selecionado.crm}|${selecionado.co_cnes}` : '';

  return (
    <section aria-label="Contexto do médico e unidade de saúde" className="context-bar card">
      <div className="context-bar-row">
        <div className="field grow">
          <label htmlFor="seletor-corpo-clinico">Médico Assistente e Unidade CNES (FN-01 · Regra R1)</label>
          <select
            id="seletor-corpo-clinico"
            value={chaveAtual}
            onChange={(e) => {
              const val = e.target.value;
              const encontrado =
                corpoClinico.find((item) => `${item.crm}|${item.co_cnes}` === val) ?? null;
              onSelecionar(encontrado);
            }}
            disabled={corpoClinico.length === 0}
          >
            {corpoClinico.length === 0 ? (
              <option value="">Nenhum médico lotado — execute a Carga ETL na aba Governança</option>
            ) : (
              corpoClinico.map((item) => (
                <option
                  key={`${item.crm}|${item.co_cnes}`}
                  value={`${item.crm}|${item.co_cnes}`}
                >
                  {item.nome_medico} ({item.crm} · {item.especialidade}) — {item.no_fantasia} [CNES {item.co_cnes}]
                </option>
              ))
            )}
          </select>
        </div>

        {selecionado && (
          <div className="context-badges" aria-live="polite">
            <span className="badge badge-info">CRM {selecionado.crm}</span>
            <span className="badge badge-neutral">CNES {selecionado.co_cnes}</span>
            <span className="badge badge-ok">{selecionado.especialidade}</span>
          </div>
        )}
      </div>
    </section>
  );
}
