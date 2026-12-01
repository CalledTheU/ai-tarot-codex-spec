import { useState, type FormEvent } from "react";
import { type Card, type CardPage, suitNames } from "../api/catalog";
import RequestState from "../components/RequestState";
import { cardArt, cardCopy } from "../cardContent";
import { useResource } from "../hooks/useResource";

function FilterForm({ query }: { query: string }) {
  const params = new URLSearchParams(query);
  const [search, setSearch] = useState(params.get("q") ?? "");
  const [arcana, setArcana] = useState(params.get("arcana_type") ?? "");
  const [suit, setSuit] = useState(params.get("suit") ?? "");
  function submit(event: FormEvent) {
    event.preventDefault();
    const next = new URLSearchParams();
    if (search.trim()) next.set("q", search.trim());
    if (arcana) next.set("arcana_type", arcana);
    if (suit) next.set("suit", suit);
    window.location.hash = "/cards?" + next.toString();
  }
  return (
    <form className="filters" onSubmit={submit}>
      <label>
        搜索牌名
        <input
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          maxLength={100}
          placeholder="中文或英文牌名"
        />
      </label>
      <label>
        分类
        <select value={arcana} onChange={(e) => setArcana(e.target.value)}>
          <option value="">全部分类</option>
          <option value="major">大阿尔卡那</option>
          <option value="minor">小阿尔卡那</option>
        </select>
      </label>
      <label>
        花色
        <select value={suit} onChange={(e) => setSuit(e.target.value)}>
          <option value="">全部花色</option>
          {Object.entries(suitNames).map(([value, name]) => (
            <option key={value} value={value}>
              {name}
            </option>
          ))}
        </select>
      </label>
      <button type="submit">查询</button>
      <a href="#/cards">清除筛选</a>
    </form>
  );
}

export function Cards({ query }: { query: string }) {
  const { state, retry } = useResource<CardPage>("/api/v1/cards?" + query);
  function pageLink(page: number) {
    const params = new URLSearchParams(query);
    params.set("page", String(page));
    return "#/cards?" + params.toString();
  }
  return (
    <>
      <header className="page-heading">
        <h1>牌库</h1>
        <p>从名称与象征入手，查阅每张牌的正逆位文献。</p>
      </header>
      <FilterForm key={query} query={query} />
      {state.status !== "success" ? (
        <RequestState state={state} retry={retry} />
      ) : (
        <>
          <p className="result-count" role="status">
            共 {state.data.total} 张牌
          </p>
          {state.data.items.length === 0 ? (
            <p className="notice">
              没有找到符合条件的牌，请调整筛选或返回上一页。
            </p>
          ) : (
            <div className="card-grid">
              {state.data.items.map((card) => {
                const art = cardArt(card.slug);
                return (
                  <a
                    className="catalog-card"
                    href={"#/cards/" + card.slug}
                    key={card.id}
                  >
                    {art && (
                      <img
                        className="catalog-art"
                        src={art.src}
                        alt=""
                        loading="lazy"
                      />
                    )}
                    <h2>{card.name_zh}</h2>
                    <p>{card.suit ? suitNames[card.suit] : "大阿尔卡那"}</p>
                  </a>
                );
              })}
            </div>
          )}
          <nav className="pagination" aria-label="牌库分页">
            {state.data.page > 1 && (
              <a href={pageLink(state.data.page - 1)}>上一页</a>
            )}
            <span>
              第 {state.data.page} 页 / 共{" "}
              {Math.max(1, Math.ceil(state.data.total / state.data.page_size))}{" "}
              页
            </span>
            {state.data.page * state.data.page_size < state.data.total && (
              <a href={pageLink(state.data.page + 1)}>下一页</a>
            )}
          </nav>
        </>
      )}
    </>
  );
}

export function CardDetail({ identifier }: { identifier: string }) {
  const { state, retry } = useResource<Card>(
    "/api/v1/cards/" + encodeURIComponent(identifier),
  );
  if (state.status !== "success")
    return <RequestState state={state} retry={retry} />;
  const card = state.data,
    source = card.source_reference,
    art = cardArt(card.slug);
  return (
    <article>
      <a href="#/cards">返回牌库</a>
      <div className="card-study">
        {art && (
          <figure>
            <img src={art.src} alt={card.name_zh + "塔罗牌面"} />
            <figcaption>1918 年版历史插图</figcaption>
          </figure>
        )}
        <div>
          <header className="page-heading">
            <p>{card.suit ? suitNames[card.suit] : "大阿尔卡那"}</p>
            <h1>{card.name_zh}</h1>
          </header>
          <p>
            以下是结合历史资料与牌面象征编写的中文释义，可用于日常自我反思。
          </p>
          <div className="meaning-columns">
            <section>
              <h2>正位</h2>
              <p>{cardCopy(card.slug, "upright") ?? "这张牌暂无中文释义。"}</p>
            </section>
            <section>
              <h2>逆位</h2>
              <p>{cardCopy(card.slug, "reversed") ?? "这张牌暂无中文释义。"}</p>
            </section>
          </div>
        </div>
      </div>
      <section className="source">
        <h2>来源与版本</h2>
        <p>
          《塔罗图解》1918 年版，古登堡计划第 43548
          号。插图与历史摘录来自同一版书。
        </p>
        <details>
          <summary>展开英文历史摘录与书目信息</summary>
          <p>原文保留当时的用语。阅读时请留意其中的年代局限。</p>
          <h3>正位原文</h3>
          <blockquote lang="en">{card.upright_meaning}</blockquote>
          <h3>逆位原文</h3>
          <blockquote lang="en">{card.reversed_meaning}</blockquote>
          <p lang="en">
            {card.name_en} · {source.title} · {source.author}
          </p>
          <p lang="en">
            {source.locator} · {source.license}
          </p>
          <p>内容版本：{card.content_version}</p>
        </details>
        <a href={source.url} target="_blank" rel="noreferrer">
          查阅原文（新窗口）
        </a>
        {art && (
          <p>
            <a href={art.url} target="_blank" rel="noreferrer">
              查看原始插图（新窗口）
            </a>
          </p>
        )}
        {source.reversed_url && (
          <p>
            <a href={source.reversed_url} target="_blank" rel="noreferrer">
              逆位补充章节（新窗口）
            </a>
          </p>
        )}
      </section>
    </article>
  );
}
