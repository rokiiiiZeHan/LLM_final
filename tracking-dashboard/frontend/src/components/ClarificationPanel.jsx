import { useState } from "react";

export function ClarificationPanel({ result, onSubmit }) {
  const [answer, setAnswer] = useState("");

  return (
    <section className="clarifyPanel">
      <div className="panelHeader">
        <h2>需要补充</h2>
        <span>{result.domain}</span>
      </div>
      <p>{result.message}</p>
      <ul>
        {result.clarification_questions.map((question) => (
          <li key={question}>{question}</li>
        ))}
      </ul>
      <input
        value={answer}
        onChange={(event) => setAnswer(event.target.value)}
        placeholder="补充航线、日期、关键词等信息"
      />
      <button type="button" className="secondaryButton" onClick={() => answer.trim() && onSubmit(answer.trim())}>
        提交补充信息
      </button>
    </section>
  );
}
