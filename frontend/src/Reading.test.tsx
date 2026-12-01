// @vitest-environment jsdom
import {
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
} from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import spreads from "../../backend/app/data/spreads.json";
import cards from "../../backend/app/data/cards.json";
import { NewReading, ReadingDetail } from "./pages/Reading";
import { cardCopy } from "./cardContent";
import InterpretationPanel from "./components/Interpretation";
import type { Reading } from "./api/private";

const fetchMock = vi.fn();
const ok = (data: unknown) => ({ ok: true, json: async () => data });
const reading: Reading = {
  category: "growth",
  background: null,
  id: "saved-reading",
  question: "我可以如何反思？",
  status: "pending_interpretation",
  spread: { name: "单张牌" },
  interpretation: null,
  cards: [
    {
      card_id: cards[0].id,
      name: "愚者",
      position_index: 0,
      position_name: "当前主题",
      orientation: "reversed",
      card_snapshot: cards[0],
    },
  ],
};
beforeEach(() => {
  fetchMock.mockReset();
  vi.stubGlobal("fetch", fetchMock);
  sessionStorage.clear();
});
afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

test("first draw starts an anonymous session without an account", async () => {
  fetchMock
    .mockResolvedValueOnce(ok(spreads))
    .mockResolvedValueOnce(ok({ access_token: "test-token" }))
    .mockResolvedValueOnce(ok(reading));
  render(<NewReading />);
  await userEvent.type(await screen.findByLabelText("问题"), reading.question);
  await userEvent.click(screen.getByRole("button", { name: "创建一次新抽牌" }));
  await waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(3));
  expect(fetchMock.mock.calls[1][0]).toBe("/api/v1/visitor-session");
  expect(fetchMock.mock.calls[1][1].body).toBeUndefined();
  expect(fetchMock.mock.calls[2][0]).toBe("/api/v1/readings");
  expect(fetchMock.mock.calls[2][1].headers.Authorization).toBe(
    "Bearer test-token",
  );
  expect(sessionStorage.getItem("ai-tarot-visitor")).toBe("test-token");
});

test("network retry uses the same draw key and disables repeated submission", async () => {
  sessionStorage.setItem("ai-tarot-visitor", "test-token");
  fetchMock.mockResolvedValueOnce(ok(spreads));
  render(<NewReading />);
  const question = await screen.findByLabelText("问题");
  await userEvent.type(question, "我可以如何反思？");
  let fail!: (reason: Error) => void;
  fetchMock.mockReturnValueOnce(
    new Promise((_resolve, reject) => {
      fail = reject;
    }),
  );
  const button = screen.getByRole("button", { name: "创建一次新抽牌" });
  await userEvent.click(button);
  expect(
    (screen.getByRole("button", { name: "保存抽牌中…" }) as HTMLButtonElement)
      .disabled,
  ).toBe(true);
  fireEvent.submit(question.closest("form")!);
  expect(fetchMock).toHaveBeenCalledTimes(2);
  fail(new Error("连接中断"));
  await screen.findByRole("alert");
  fetchMock.mockResolvedValueOnce(ok(reading));
  await userEvent.click(screen.getByRole("button", { name: "创建一次新抽牌" }));
  expect(fetchMock.mock.calls[1][1].headers["Idempotency-Key"]).toBe(
    fetchMock.mock.calls[2][1].headers["Idempotency-Key"],
  );
  expect(JSON.parse(fetchMock.mock.calls[2][1].body).cards).toBeUndefined();
  await waitFor(() =>
    expect(window.location.hash).toBe("#/readings/saved-reading"),
  );
});

test("saved reading shows the correct art and orientation for each position", async () => {
  const magician = cards.find((card) => card.slug === "the-magician")!;
  fetchMock.mockResolvedValueOnce(
    ok({
      ...reading,
      cards: [
        ...reading.cards,
        {
          card_id: magician.id,
          name: magician.name_zh,
          position_index: 1,
          position_name: "行动建议",
          orientation: "upright",
          card_snapshot: magician,
        },
      ],
    }),
  );
  render(<ReadingDetail id={reading.id} />);
  expect(await screen.findByRole("heading", { name: "愚者" })).toBeTruthy();
  const reversed = screen.getByRole("img", { name: "愚者牌面（逆位）" });
  expect(reversed.getAttribute("src")).toBe("/card-art/i_082.jpg");
  expect(reversed.getAttribute("data-orientation")).toBe("reversed");
  const upright = screen.getByRole("img", { name: "魔术师牌面（正位）" });
  expect(upright.getAttribute("src")).toBe("/card-art/i_042.jpg");
  expect(upright.getAttribute("data-orientation")).toBe("upright");
  expect(screen.getByText("当前主题")).toBeTruthy();
  const meaning = screen.getByText(cardCopy(cards[0].slug, "reversed")!);
  expect(meaning.closest("details")?.open).toBe(false);
  await userEvent.click(screen.getAllByText("查看牌义")[0]);
  expect(meaning.closest("details")?.open).toBe(true);
  expect(screen.getByText(cardCopy(cards[0].slug, "reversed")!)).toBeTruthy();
  expect(
    screen.getByText(cards[0].reversed_meaning).closest("details")?.open,
  ).toBe(false);
});

test("AI failure retries interpretation on the saved reading without drawing", async () => {
  const refresh = vi.fn();
  fetchMock.mockResolvedValueOnce({
    ok: false,
    json: async () => ({ error: { message: "模型暂时不可用" } }),
  });
  render(
    <InterpretationPanel reading={reading as Reading} refresh={refresh} />,
  );
  expect(screen.getByText(/资料会离开本机/)).toBeTruthy();
  await userEvent.click(screen.getByRole("checkbox"));
  await userEvent.click(screen.getByRole("button", { name: "生成 AI 解读" }));
  expect((await screen.findByRole("alert")).textContent).toContain(
    "牌面与牌位不会改变",
  );
  fetchMock.mockResolvedValueOnce(ok({ status: "completed" }));
  await userEvent.click(
    screen.getByRole("button", { name: "保留原牌重试解读" }),
  );
  expect(refresh).toHaveBeenCalledTimes(1);
  expect(fetchMock.mock.calls.map((c) => c[0])).toEqual([
    "/api/v1/readings/saved-reading/interpret",
    "/api/v1/readings/saved-reading/interpret",
  ]);
  expect(JSON.parse(fetchMock.mock.calls[1][1].body)).toEqual({
    style: "detailed",
    include_sources: true,
  });
});

test("completed reading shows all sections and does not call the model", () => {
  const interpretation = {
    summary: "摘要",
    scope_note: "仅用于反思",
    card_interpretations: [
      {
        card_id: cards[0].id,
        position_index: 0,
        position_name: "当前主题",
        orientation: "reversed" as const,
        traditional_meaning: "Historical excerpt",
        contextual_interpretation: "背景解释",
        source_ids: ["actual-source"],
      },
    ],
    synthesis: "综合",
    possible_scenarios: [{ description: "可能方向", basis: "牌位依据" }],
    action_suggestions: ["建议"],
    reflection_questions: ["问题"],
    uncertainties: ["未知"],
  };
  render(
    <InterpretationPanel
      reading={
        {
          ...reading,
          status: "completed",
          interpretation,
          sources: [
            {
              source_id: "actual-source",
              card_id: cards[0].id,
              orientation: "reversed",
              excerpt: "Historical excerpt",
              content_version: "test-v1",
              chunk_id: "retrieved-chunk",
              reference: {
                url: "https://www.gutenberg.org/ebooks/43548",
                title: "Retrieved source",
                license: "Public domain in the USA",
                locator: "Part III",
              },
            },
            {
              source_id: "unrelated-source",
              card_id: cards[0].id,
              orientation: "upright",
              excerpt: "Other",
              content_version: "other",
              reference: {
                url: "https://example.test",
                title: "Not cited",
                license: "Test",
                locator: "Other",
              },
            },
          ],
        } as Reading
      }
      refresh={vi.fn()}
    />,
  );
  expect(screen.getByRole("heading", { name: "不确定性" })).toBeTruthy();
  expect(screen.getByText("Historical excerpt")).toBeTruthy();
  expect(screen.getByText("背景解释")).toBeTruthy();
  expect(
    screen.getByRole("link", { name: "查看历史资料" }).getAttribute("href"),
  ).toBe("https://www.gutenberg.org/ebooks/43548");
  expect(screen.getByText(/已检索知识切片/)).toBeTruthy();
  expect(screen.queryByText("Not cited")).toBeNull();
  expect(screen.queryByRole("button", { name: "生成 AI 解读" })).toBeNull();
  expect(fetchMock).not.toHaveBeenCalled();
});
