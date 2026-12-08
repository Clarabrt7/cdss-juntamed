export function ArchitectureDiagram() {
  return (
    <section aria-labelledby="arquitetura-titulo" className="card">
      <h2 id="arquitetura-titulo">Arquitetura Completa — CDSS-JuntaMed (Clean Architecture)</h2>
      <p className="hint">
        Fluxo ponta a ponta: painel clínico React/TypeScript → FastAPI (Pydantic v2) → Application (DTOs e
        Use Cases FN-01..FN-10) → Domain (Ports, SOFA e Regras R1–R8) → Services (PostgreSQL 16 em 3FN,
        ETL Staging CNES/ANVISA/MIMIC-IV e Junta IA Groq + Fallback Determinístico).
      </p>

      <figure className="diagram-box">
        <svg
          role="img"
          aria-label="Diagrama da arquitetura final do CDSS-JuntaMed"
          viewBox="0 0 880 260"
          className="diagram-svg"
        >
          <title>
            Frontend React Vite consome API FastAPI no Controller, que chama Application com DTOs, Domain Ports R1-R8 e Services (PostgreSQL 16, ETL Staging e Groq LLM + Fallback)
          </title>

          {/* Frontend */}
          <rect x="14" y="78" width="146" height="96" rx="10" className="node node-done" />
          <text x="87" y="108" textAnchor="middle" className="node-title">Frontend Clínico</text>
          <text x="87" y="128" textAnchor="middle" className="node-sub">React + TS (Vite)</text>
          <text x="87" y="146" textAnchor="middle" className="node-sub">WCAG AA · UTI</text>
          <text x="87" y="164" textAnchor="middle" className="node-badge">Ativo</text>

          <line x1="160" y1="126" x2="192" y2="126" className="arrow" />

          {/* Controller + Dependencies */}
          <rect x="192" y="64" width="152" height="124" rx="10" className="node node-done" />
          <text x="268" y="96" textAnchor="middle" className="node-title">Controller</text>
          <text x="268" y="116" textAnchor="middle" className="node-sub">FastAPI + Pydantic v2</text>
          <text x="268" y="134" textAnchor="middle" className="node-sub">OpenAPI /docs + DI</text>
          <text x="268" y="160" textAnchor="middle" className="node-badge">Ativo</text>

          <line x1="344" y1="126" x2="376" y2="126" className="arrow" />

          {/* Application */}
          <rect x="376" y="68" width="144" height="116" rx="10" className="node node-done" />
          <text x="448" y="98" textAnchor="middle" className="node-title">Application</text>
          <text x="448" y="118" textAnchor="middle" className="node-sub">Use Cases FN-01..10</text>
          <text x="448" y="136" textAnchor="middle" className="node-sub">+ DTOs + ETL Flow</text>
          <text x="448" y="160" textAnchor="middle" className="node-badge">Ativo</text>

          <line x1="520" y1="126" x2="552" y2="126" className="arrow" />

          {/* Domain */}
          <rect x="552" y="72" width="124" height="108" rx="10" className="node node-done" />
          <text x="614" y="102" textAnchor="middle" className="node-title">Domain</text>
          <text x="614" y="122" textAnchor="middle" className="node-sub">Entidades · VOs</text>
          <text x="614" y="140" textAnchor="middle" className="node-sub">SOFA · Regras R1–R8</text>
          <text x="614" y="162" textAnchor="middle" className="node-badge">Ativo</text>

          {/* Services branches */}
          <line x1="676" y1="98" x2="710" y2="45" className="arrow" />
          <line x1="676" y1="126" x2="710" y2="126" className="arrow" />
          <line x1="676" y1="154" x2="710" y2="207" className="arrow" />

          {/* PostgreSQL */}
          <rect x="710" y="14" width="156" height="62" rx="8" className="node node-done" />
          <text x="788" y="38" textAnchor="middle" className="node-title">PostgreSQL 16 (3FN)</text>
          <text x="788" y="58" textAnchor="middle" className="node-sub">Docker · PL/pgSQL · ACID</text>

          {/* ETL Staging */}
          <rect x="710" y="95" width="156" height="62" rx="8" className="node node-done" />
          <text x="788" y="119" textAnchor="middle" className="node-title">ETL Duplo Estágio</text>
          <text x="788" y="139" textAnchor="middle" className="node-sub">CNES · ANVISA · MIMIC-IV</text>

          {/* Groq IA + Fallback */}
          <rect x="710" y="176" width="156" height="62" rx="8" className="node node-done" />
          <text x="788" y="200" textAnchor="middle" className="node-title">Junta IA Multiagente</text>
          <text x="788" y="220" textAnchor="middle" className="node-sub">Groq LLM + Fallback</text>
        </svg>
        <figcaption className="diagram-caption">
          Todas as camadas da Clean Architecture estão integradas e ativas sobre o banco relacional PostgreSQL 16.
        </figcaption>
      </figure>
    </section>
  );
}
