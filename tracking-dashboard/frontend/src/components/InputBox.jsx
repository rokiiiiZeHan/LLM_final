export function InputBox({ value, onChange, onSubmit, loading, quickStarts, onQuickStart }) {
  function handleKeyDown(event) {
    if ((event.metaKey || event.ctrlKey) && event.key === "Enter") {
      onSubmit();
    }
  }

  return (
    <section className="inputPanel">
      <div className="panelHeader">
        <h2>创建追踪任务</h2>
        <span>自然语言输入</span>
      </div>

      <textarea
        value={value}
        onChange={(event) => onChange(event.target.value)}
        onKeyDown={handleKeyDown}
        placeholder="例如：帮我跟踪 Leclerc 的 F1 信息"
      />

      <div className="quickRow">
        {quickStarts.map((item) => (
          <button key={item} type="button" className="chipButton" onClick={() => onQuickStart(item)}>
            {item}
          </button>
        ))}
      </div>

      <button type="button" className="primaryButton" onClick={onSubmit} disabled={loading}>
        {loading ? "处理中" : "规划任务"}
      </button>
    </section>
  );
}
