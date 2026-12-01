import { useRef, useState, type FormEvent } from "react";
import { ApiError } from "../api/catalog";
import { request, type Interpretation, type Reading } from "../api/private";

function InterpretationText({
  value,
  reading,
}: {
  value: Interpretation;
  reading: Reading;
}) {
  return (
    <section aria-label="AI 解读">
      <h2>AI 解读</h2>
      <p>{value.scope_note}</p>
      <h3>整体摘要</h3>
      <p>{value.summary}</p>
      {value.card_interpretations.map((c) => (
        <section key={c.position_index}>
          <h3>
            {c.position_name}（{c.orientation === "upright" ? "正位" : "逆位"}）
          </h3>
          <h4>结合背景的解释</h4>
          <p>{c.contextual_interpretation}</p>
          <details>
            <summary>查看历史牌义摘录（英文）</summary>
            <p lang="en">{c.traditional_meaning}</p>
          </details>
          {reading.sources?.length
            ? reading.sources
                .filter((source) => c.source_ids.includes(source.source_id))
                .map((source) => (
                  <aside key={source.source_id} aria-label="本次解读来源">
                    <a
                      href={source.reference.url}
                      target="_blank"
                      rel="noreferrer"
                    >
                      查看历史资料
                    </a>
                    <p>
                      {source.chunk_id ? "已检索知识切片" : "创建时的历史牌义"}
                    </p>
                    <details>
                      <summary>来源信息</summary>
                      <p lang="en">
                        {source.reference.title} · {source.reference.locator}
                      </p>
                      <p lang="en">{source.reference.license}</p>
                      <p>
                        版本 {source.content_version} · 编号 {source.source_id}
                      </p>
                    </details>
                  </aside>
                ))
            : reading.cards
                .filter((card) => card.position_index === c.position_index)
                .map((card) => (
                  <p key={card.card_id}>
                    <a
                      href={
                        (card.orientation === "reversed" &&
                          card.card_snapshot.source_reference.reversed_url) ||
                        card.card_snapshot.source_reference.url
                      }
                      target="_blank"
                      rel="noreferrer"
                    >
                      查看创建时的历史资料
                    </a>
                  </p>
                ))}
        </section>
      ))}
      <h3>综合解读</h3>
      <p>{value.synthesis}</p>
      <h3>可能情境（推演）</h3>
      <ul>
        {value.possible_scenarios.map((s, i) => (
          <li key={i}>
            {s.description} · 依据：{s.basis}
          </li>
        ))}
      </ul>
      {(
        [
          ["行动建议", value.action_suggestions],
          ["反思问题", value.reflection_questions],
          ["不确定性", value.uncertainties],
        ] as const
      ).map(([title, items]) => (
        <section key={title}>
          <h3>{title}</h3>
          <ul>
            {items.map((s, i) => (
              <li key={i}>{s}</li>
            ))}
          </ul>
        </section>
      ))}
    </section>
  );
}

export default function InterpretationPanel({
  reading,
  refresh,
}: {
  reading: Reading;
  refresh: () => void;
}) {
  const [busy, setBusy] = useState(false),
    [message, setMessage] = useState("");
  const sending = useRef(false);
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (sending.current) return;
    sending.current = true;
    setBusy(true);
    setMessage("");
    const form = new FormData(event.currentTarget);
    try {
      await request("/readings/" + reading.id + "/interpret", {
        style: form.get("style"),
        include_sources: true,
      });
      refresh();
    } catch (error) {
      setMessage(
        error instanceof ApiError
          ? error.message
          : "解读失败，请检查网络后重试",
      );
    } finally {
      sending.current = false;
      setBusy(false);
    }
  }
  if (reading.interpretation)
    return (
      <InterpretationText value={reading.interpretation} reading={reading} />
    );
  return (
    <section>
      <h2>生成解读</h2>
      <details className="interpretation-privacy">
        <summary>模型如何处理资料</summary>
        <p>
          解读会将问题、背景和牌面发送至配置的模型服务。若使用外部服务，资料会离开本机，请勿提交敏感信息。启用向量检索时，问题也会发送至向量服务。
        </p>
      </details>
      {reading.status === "failed" && (
        <p role="status">上次解读失败，原抽牌结果已保留。</p>
      )}
      {reading.status === "processing" ? (
        <>
          <p role="status">
            正在生成解读，请稍后刷新。服务中断后可以沿用原牌重试。
          </p>
          <button onClick={refresh}>刷新状态</button>
        </>
      ) : null}
      {message && <p role="alert">{message}。可以重试，牌面与牌位不会改变。</p>}
      <form className="reading-form" onSubmit={submit}>
        <label>
          解读风格
          <select name="style">
            <option value="detailed">详细</option>
            <option value="concise">简洁</option>
          </select>
        </label>
        <label className="consent">
          <input type="checkbox" required />
          同意将本次记录发送至模型服务
        </label>
        <button disabled={busy}>
          {busy
            ? "生成中…"
            : message || reading.status === "failed"
              ? "保留原牌重试解读"
              : reading.status === "processing"
                ? "检查并恢复解读"
                : "生成 AI 解读"}
        </button>
      </form>
    </section>
  );
}
