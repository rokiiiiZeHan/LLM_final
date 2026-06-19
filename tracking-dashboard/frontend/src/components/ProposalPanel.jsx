export function ProposalPanel({ result, onCreate, loading }) {
  return (
    <section className="proposalPanel">
      <div className="panelHeader">
        <div>
          <h2>任务规划结果</h2>
          <p>{result.message}</p>
        </div>
        <span>{result.domain}</span>
      </div>

      <div className="metaGrid">
        <div>
          <span>对象</span>
          <strong>{result.entity || "未指定"}</strong>
        </div>
        <div>
          <span>意图</span>
          <strong>{result.intent}</strong>
        </div>
        <div>
          <span>检索到的 connector</span>
          <strong>{result.retrieved_connectors.join(", ") || "无"}</strong>
        </div>
      </div>

      <div className="proposalList">
        {result.proposals.map((proposal) => (
          <article className="proposalCard" key={`${proposal.card_type}-${proposal.title}`}>
            <div>
              <div className="cardTopline">
                <span>{proposal.connector}</span>
                <span>{proposal.visualization.chart_type}</span>
              </div>
              <h3>{proposal.title}</h3>
              <p>{proposal.description}</p>
            </div>

            <div className="tagRow">
              {proposal.metrics.map((metric) => (
                <span key={metric}>{metric}</span>
              ))}
            </div>

            <button type="button" className="secondaryButton" disabled={loading} onClick={() => onCreate(proposal)}>
              创建卡片
            </button>
          </article>
        ))}
      </div>
    </section>
  );
}
