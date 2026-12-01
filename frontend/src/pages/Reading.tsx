import { useRef, useState, type FormEvent } from "react";
import { ApiError, type Spread } from "../api/catalog";
import { request, type Reading } from "../api/private";
import { cardArt, cardCopy } from "../cardContent";
import { useResource } from "../hooks/useResource";
import RequestState from "../components/RequestState";
import InterpretationPanel from "../components/Interpretation";

const categories = {
  love: "爱情",
  relationship: "人际关系",
  career: "事业",
  study: "学业",
  growth: "成长",
  other: "其他",
};

export function NewReading() {
  const { state, retry } = useResource<Spread[]>("/api/v1/spreads");
  const [busy, setBusy] = useState(false),
    [message, setMessage] = useState("");
  const pending = useRef<{ fingerprint: string; key: string } | null>(null);
  const sending = useRef(false);
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (sending.current) return;
    const form = new FormData(event.currentTarget);
    const data = {
      question: String(form.get("question")).trim(),
      category: form.get("category"),
      background: String(form.get("background")).trim() || null,
      spread_id: form.get("spread_id"),
    };
    const fingerprint = JSON.stringify(data);
    if (pending.current?.fingerprint !== fingerprint)
      pending.current = { fingerprint, key: crypto.randomUUID() };
    sending.current = true;
    setBusy(true);
    setMessage("");
    try {
      const reading = await request<Reading>(
        "/readings",
        data,
        pending.current.key,
      );
      window.location.hash = "/readings/" + reading.id;
    } catch (error) {
      setMessage(
        error instanceof ApiError
          ? error.message
          : "抽牌失败，请检查网络后重试。",
      );
    } finally {
      sending.current = false;
      setBusy(false);
    }
  }
  if (state.status !== "success")
    return <RequestState state={state} retry={retry} />;
  return (
    <section>
      <h1>提出你的问题</h1>
      <p>直接开始抽牌。记录可在当前标签页的访客会话内回看。</p>
      {message && <p role="alert">{message}</p>}
      <form className="reading-form" onSubmit={submit}>
        <label>
          牌阵
          <select name="spread_id" required>
            {state.data.map((s) => (
              <option key={s.id} value={s.slug}>
                {s.name} · {s.positions.length} 张牌
              </option>
            ))}
          </select>
        </label>
        <label>
          问题
          <textarea name="question" required maxLength={1000} />
        </label>
        <label>
          领域
          <select name="category">
            {Object.entries(categories).map(([value, label]) => (
              <option key={value} value={value}>
                {label}
              </option>
            ))}
          </select>
        </label>
        <label>
          背景（可选）
          <textarea name="background" maxLength={5000} />
        </label>
        <button disabled={busy || !state.data.length}>
          {busy ? "保存抽牌中…" : "创建一次新抽牌"}
        </button>
      </form>
    </section>
  );
}

export function ReadingDetail({ id }: { id: string }) {
  const { state, retry } = useResource<Reading>(
    "/api/v1/readings/" + encodeURIComponent(id),
    true,
  );
  if (state.status !== "success")
    return (
      <>
        <RequestState state={state} retry={retry} />
        <a href="#/new">开始新的抽牌</a>
      </>
    );
  const reading = state.data;
  return (
    <article className="reading-result">
      <header className="reading-result-heading">
        <div>
          <h1>{reading.spread.name}</h1>
          <p>{reading.question}</p>
        </div>
        <a className="reading-draw-again" href="#/new">
          再抽一次
        </a>
      </header>
      <ol className="drawn-cards" role="list">
        {reading.cards.map((c) => {
          const slug = c.card_snapshot.slug;
          const art = slug ? cardArt(slug) : null;
          const meaning = cardCopy(slug, c.orientation);
          const reversed = c.orientation === "reversed";
          const direction = reversed ? "逆位" : "正位";
          return (
            <li key={c.position_index}>
              <p className="drawn-card-position">{c.position_name}</p>
              {art && (
                <div className="drawn-card-frame">
                  <img
                    className="drawn-card-art"
                    data-orientation={c.orientation}
                    src={art.src}
                    alt={`${c.name}牌面（${direction}）`}
                  />
                </div>
              )}
              <h2>{c.name}</h2>
              <span
                className="drawn-card-direction"
                data-orientation={c.orientation}
              >
                {direction}
              </span>
              <details className="drawn-card-copy">
                <summary>查看牌义</summary>
                {meaning && <p>{meaning}</p>}
                <details>
                  <summary>历史摘录</summary>
                  <p lang="en">
                    {reversed
                      ? c.card_snapshot.reversed_meaning
                      : c.card_snapshot.upright_meaning}
                  </p>
                  <a
                    href={
                      (reversed &&
                        c.card_snapshot.source_reference.reversed_url) ||
                      c.card_snapshot.source_reference.url
                    }
                    target="_blank"
                    rel="noreferrer"
                  >
                    查看原文来源
                  </a>
                </details>
              </details>
            </li>
          );
        })}
      </ol>
      <div className="reading-result-interpretation">
        <InterpretationPanel reading={reading} refresh={retry} />
      </div>
    </article>
  );
}
