export function ArchitectureDiagram() {
  return (
    <section aria-labelledby="arquitetura-titulo" className="card">
      <h2 id="arquitetura-titulo">Desenho do que está feito (Clean Architecture + MVP)</h2>
      <p className="hint">
        Fluxo atual conectado do frontend Vite/React até a API CNES Web e o banco SQLite (3FN),
        deixando DTOs, tratamento determinístico completo e modelo de IA (Groq) prontos para os próximos passos.
      </p>

      <figure className="diagram-box">
        <svg
          role="img"
          aria-label="Diagrama da arquitetura atual do CDSS-JuntaMed"
          viewBox="0 0 860 250"
          className="diagram-svg"
        >
          <title>
            Frontend React Vite consome Micro API HTTP no Controller, que chama Application, Domain Ports e Services (SQLite, CNES Web e Stub IA)
          </title>

          {/* Frontend */}
          <rect x="16" y="75" width="145" height="90" rx="10" className="node node-done" />
          <text x="88" y="108" textAnchor="middle" className="node-title">Frontend Vite</text>
          <text x="88" y="128" textAnchor="middle" className="node-sub">React + TypeScript</text>
          <text x="88" y="148" textAnchor="middle" className="node-badge">Feito</text>

          <line x1="161" y1="120" x2="195" y2="120" className="arrow" />

          {/* Controller + Dependencies */}
          <rect x="195" y="60" width="150" height="120" rx="10" className="node node-done" />
          <text x="270" y="92" textAnchor="middle" className="node-title">Controller</text>
          <text x="270" y="112" textAnchor="middle" className="node-sub">Micro API HTTP</text>
          <text x="270" y="132" textAnchor="middle" className="node-sub">+ Dependencies</text>
          <text x="270" y="156" textAnchor="middle" className="node-badge">Base pronta</text>

          <line x1="345" y1="120" x2="379" y2="120" className="arrow" />

          {/* Application */}
          <rect x="379" y="65" width="140" height="110" rx="10" className="node node-done" />
          <text x="449" y="98" textAnchor="middle" className="node-title">Application</text>
          <text x="449" y="118" textAnchor="middle" className="node-sub">Use Cases base</text>
          <text x="449" y="138" textAnchor="middle" className="node-sub">(sem DTOs ainda)</text>
          <text x="449" y="158" textAnchor="middle" className="node-badge">Base pronta</text>

          <line x1="519" y1="120" x2="553" y2="120" className="arrow" />

          {/* Domain */}
          <rect x="553" y="75" width="115" height="90" rx="10" className="node node-done" />
          <text x="610" y="106" textAnchor="middle" className="node-title">Domain</text>
          <text x="610" y="126" textAnchor="middle" className="node-sub">Ports / Erros</text>
          <text x="610" y="148" textAnchor="middle" className="node-badge">Base pronta</text>

          {/* Services branches */}
          <line x1="668" y1="95" x2="704" y2="45" className="arrow" />
          <line x1="668" y1="120" x2="704" y2="120" className="arrow" />
          <line x1="668" y1="145" x2="704" y2="195" className="arrow" />

          {/* SQLite */}
          <rect x="704" y="16" width="140" height="58" rx="8" className="node node-done" />
          <text x="774" y="40" textAnchor="middle" className="node-title">SQLite (3FN)</text>
          <text x="774" y="58" textAnchor="middle" className="node-sub">Migrável p/ Postgres</text>

          {/* CNES Web */}
          <rect x="704" y="91" width="140" height="58" rx="8" className="node node-done" />
          <text x="774" y="115" textAnchor="middle" className="node-title">CNES Web API</text>
          <text x="774" y="133" textAnchor="middle" className="node-sub">Consumo ao vivo</text>

          {/* Stub IA */}
          <rect x="704" y="166" width="140" height="58" rx="8" className="node node-pending" />
          <text x="774" y="190" textAnchor="middle" className="node-title">Modelo IA (Stub)</text>
          <text x="774" y="208" textAnchor="middle" className="node-sub">Groq Free a fazer</text>
        </svg>
        <figcaption className="diagram-caption">
          Camadas em verde estão ativas e integradas; o bloco tracejado representa o gancho para o seu modelo de IA.
        </figcaption>
      </figure>
    </section>
  );
}
