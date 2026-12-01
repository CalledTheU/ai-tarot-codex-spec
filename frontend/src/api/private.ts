import { ApiError } from "./catalog";

const TOKEN_KEY = "ai-tarot-visitor";
export function visitorHeaders(): Record<string, string> {
  const token = sessionStorage.getItem(TOKEN_KEY);
  return token ? { Authorization: "Bearer " + token } : {};
}

let startingSession: Promise<void> | undefined;

async function ensureVisitor() {
  if (sessionStorage.getItem(TOKEN_KEY)) return;
  startingSession ??= request<{ access_token: string }>("/visitor-session")
    .then(({ access_token }) => sessionStorage.setItem(TOKEN_KEY, access_token))
    .finally(() => {
      startingSession = undefined;
    });
  await startingSession;
}
export async function request<T>(
  url: string,
  body?: unknown,
  key?: string,
): Promise<T> {
  if (key) await ensureVisitor();
  const headers = visitorHeaders();
  const response = await fetch("/api/v1" + url, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      ...headers,
      ...(key ? { "Idempotency-Key": key } : {}),
    },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  if (!response.ok) {
    const data = await response.json().catch(() => null);
    if (
      key &&
      response.status === 401 &&
      visitorHeaders().Authorization === headers.Authorization
    ) {
      sessionStorage.removeItem(TOKEN_KEY);
      throw new ApiError("访客会话已过期，请再次点击开始抽牌。");
    }
    throw new ApiError(data?.error?.message ?? "请求失败，请稍后重试。");
  }
  return response.json();
}

export type Reading = {
  id: string;
  question: string;
  category: string;
  background: string | null;
  status: "pending_interpretation" | "processing" | "completed" | "failed";
  spread: { name: string };
  cards: {
    card_id: string;
    name: string;
    position_index: number;
    position_name: string;
    orientation: "upright" | "reversed";
    card_snapshot: {
      slug?: string;
      content_version: string;
      upright_meaning: string;
      reversed_meaning: string;
      source_reference: {
        url: string;
        reversed_url?: string | null;
        title: string;
      };
    };
  }[];
  interpretation: Interpretation | null;
  sources?: {
    source_id: string;
    card_id: string;
    orientation: "upright" | "reversed";
    excerpt: string;
    content_version: string;
    chunk_id?: string;
    reference: { url: string; title: string; license: string; locator: string };
  }[];
};

export type Interpretation = {
  summary: string;
  scope_note: string;
  card_interpretations: {
    card_id: string;
    position_index: number;
    position_name: string;
    orientation: "upright" | "reversed";
    traditional_meaning: string;
    contextual_interpretation: string;
    source_ids: string[];
  }[];
  synthesis: string;
  possible_scenarios: { description: string; basis: string }[];
  action_suggestions: string[];
  reflection_questions: string[];
  uncertainties: string[];
};
