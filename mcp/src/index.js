/**
 * phedy MCP (mcp.phedy.ai) — Cloudflare Worker.
 *
 * 교수가 ChatGPT·Claude 에 한 번 등록하는 연결 주소. 하는 일은 GitHub 공개 저장소를 읽어 주는 것뿐이다:
 *   search_materials 재료 창고(room821/phedy-materials) 목록에서 찾기
 *   get_material     재료 하나의 고정 버전 주소와 쓰는 법
 * 재료를 더하면 phedy-materials 푸시만으로 반영되고, 이 코드는 바뀔 때만 다시 배포된다(저장소에 연결해 두면 푸시 때 자동).
 * 스킬의 지침·코드는 여기서 내주지 않는다 — 스킬 판에 들어 있다(ChatGPT 는 실행 때 코드를 받아 오는 스킬을 막는다).
 *
 * 전송은 Streamable HTTP 의 상태 없는 꼴: POST 하나에 JSON 응답 하나. 로그인 없음.
 */

const RAW = "https://raw.githubusercontent.com";
const MATERIALS_INDEX = `${RAW}/room821/phedy-materials/main/index.json`;
const CACHE_MS = 5 * 60 * 1000;
const MAX_INDEX_BYTES = 8_000_000; // 재료 목록(쓰는 법이 들어 있어 큼)
const MAX_BATCH = 20;
const SUPPORTED_VERSIONS = ["2025-06-18", "2025-03-26", "2024-11-05"];

const INSTRUCTIONS = [
  "phedy 재료 창고: 수업 시각 자료에 끼워 쓰는 재료(과학 실험 기구 명세·계산식·3D 해부 모형 등)를 찾아 준다.",
  "모양 자체가 정답인 주제(장기·뼈 등)를 시각 자료로 만들 때는 직접 그리기 전에 search_materials 로 찾고, 찾으면 get_material 로 주소와 쓰는 법을 받아 주소를 바꾸지 말고 그대로 쓴다.",
  "모형 항목의 notes_ko 는 그 모형의 쓰는 법이다. 읽고 그대로 따른다. 출처(credit)는 화면 아래에 작게 표기한다.",
  "찾지 못하면 판단에 필요한 교사 제공 자료나 외부 원출처를 확인한다. 검증 가능한 원리를 모식도로 그릴 때는 실물 모형과 구분한다.",
].join(" ");

const READ_ONLY = { readOnlyHint: true, destructiveHint: false, idempotentHint: true, openWorldHint: false };

const TOOLS = [
  {
    name: "search_materials",
    title: "수업 재료 찾기",
    description:
      "과학 실험은 science-kit 또는 기구명으로 찾는다. 해부·생리 수업용 시각 자료를 만들기 전에 먼저 부른다(심장·뼈대·소화·호흡·뇌·비뇨·눈 등 몸 구조가 나오면 직접 그리기 전에). 실측·근사·미지원 범위는 상세 응답에서 확인한다. 주제어로 찾는다(예: '배뇨', '콩팥', '심장 판막'). 결과는 id·제목·과목.",
    inputSchema: {
      type: "object",
      properties: { query: { type: "string", description: "기구명, 실험명, 재료 ID 또는 한국어 해부학 용어로 준다(영어 요청이면 옮겨서, 예: lungs -> 허파, nephron -> 네프론)" } },
      required: ["query"],
    },
    annotations: READ_ONLY,
  },
  {
    name: "get_material",
    title: "수업 재료 받기",
    description: "재료 하나의 파일 주소(jsDelivr 고정 버전), 함께 쓸 부품과 쓰는 법, 부위 이름, 출처·라이선스를 돌려준다.",
    inputSchema: {
      type: "object",
      properties: { id: { type: "string", description: "search_materials 가 준 id" } },
      required: ["id"],
    },
    annotations: READ_ONLY,
  },
];

// ---- GitHub 읽기(아이솔레이트 안 5분 캐시, 실패하면 직전 판) ----

const cache = new Map();

async function fetchText(url, maxBytes) {
  const hit = cache.get(url);
  if (hit && Date.now() - hit.at < CACHE_MS) return hit.text;
  try {
    const res = await fetch(url, { headers: { "User-Agent": "phedy-mcp" }, cf: { cacheTtl: 300 } });
    if (res.status === 404) return null;
    if (!res.ok) throw new Error(`status ${res.status}`);
    const text = await res.text();
    if (text.length > maxBytes) throw new Error("too large");
    cache.set(url, { at: Date.now(), text });
    return text;
  } catch (e) {
    if (hit) return hit.text;
    throw e;
  }
}

async function fetchJson(url) {
  const text = await fetchText(url, MAX_INDEX_BYTES);
  return text === null ? null : JSON.parse(text);
}

// ---- 재료 ----

const norm = (s) => String(s).toLowerCase().replace(/\s+/g, "");

export function searchMaterials(catalog, query, limit = 5) {
  const tokens = String(query).split(/[\s,·/]+/).map(norm).filter(Boolean);
  // 공장 means both factory and jejunum in Korean.
  const industrialContext = /통조림|제조|산업|노동|작업장/.test(norm(query));
  const terms = industrialContext ? tokens.filter((term) => term !== "공장") : tokens;
  if (!terms.length) return [];
  const scored = [];
  for (const m of catalog.materials ?? []) {
    if (m.kind === "part") continue;
    if ((m.unsupported_parts_ko ?? []).some(name => norm(name) && norm(query).includes(norm(name)))) continue;
    const title = norm(`${m.title_ko ?? ""} ${m.title_en ?? ""}`);
    const keys = (m.keywords ?? []).map(norm);
    const parts = (m.parts_ko ?? []).map(norm);
    const subjects = (m.subject_ko ?? []).map(norm);
    let score = 0;
    for (const t of terms) {
      const partial = t.length >= 2 || terms.length === 1;
      if (norm(m.id) === t) score += 10;
      if (keys.some((k) => k === t)) score += 3;
      else if (keys.some((k) => (t.length >= 2 && k.includes(t)) || (partial && k.length >= 2 && t.includes(k)))) score += 2;
      if (partial && title.includes(t)) score += 2;
      if (partial && parts.some((p) => p.includes(t))) score += 1;
      if (subjects.some((s) => s === t)) score += 1;
    }
    const experiments=(m.experiments ?? []).map(e=>({
      id:e.id,tools:e.tools,name:e.name,
      weight:Math.max(0,...e.terms.map(norm).filter(k=>k && norm(query).includes(k)).map(k=>k.length))
    })).filter(e=>e.weight).sort((a,b)=>b.weight-a.weight);
    if(experiments.length) score+=12;
    if (score > 0) scored.push({ m, score, experiments });
  }
  return scored
    .sort((a, b) => b.score - a.score)
    .slice(0, limit)
    .map(({ m, experiments }) => ({ ...(experiments.length ? {experiments:experiments.map(({weight,...item})=>item)} : {}), id: m.id, kind: m.kind, title_ko: m.title_ko, subject_ko: m.subject_ko, parts_ko_sample: m.parts_ko?.slice(0, 8) }));
}

function urlsOf(catalog, m) {
  const base = m.distribution === "github"
    ? "https://cdn.jsdelivr.net/gh/room821/phedy-materials"
    : String(catalog.cdn_base).replace(/\/+$/, "");
  return Object.fromEntries(Object.entries(m.files ?? {}).map(([k, p]) => [k, `${base}@${m.ref}/${String(p).replace(/^\/+/, "")}`]));
}

export function materialDetail(catalog, id) {
  const m = (catalog.materials ?? []).find((x) => x.id === id);
  if (!m) return null;
  const part = m.use_with ? catalog.materials.find((x) => x.id === m.use_with) : undefined;
  return {
    id: m.id,
    kind: m.kind,
    title_ko: m.title_ko,
    urls: urlsOf(catalog, m),
    experiments: m.experiments,
    assets: m.assets,
    related: m.related?.map(id=>catalog.materials.find(x=>x.id===id)).filter(Boolean)
      .map(x=>({id:x.id,urls:urlsOf(catalog,x),approx_ko:x.approx_ko})) ,
    parts_ko: m.parts_ko,
    not_included_ko: m.not_included_ko,
    unsupported_parts_ko: m.unsupported_parts_ko,
    approx_ko: m.approx_ko,
    coords: m.coords,
    credit: m.credit,
    license: m.license,
    notes_ko: m.notes_ko,
    usage: m.usage,
    useWith: part ? { id: part.id, urls: urlsOf(catalog, part), usage: part.usage, notes_ko: part.notes_ko, credit: part.credit, license: part.license } : null,
  };
}

async function materials(name, args) {
  let catalog;
  try {
    catalog = await fetchJson(MATERIALS_INDEX);
  } catch {
    catalog = null;
  }
  if (!catalog?.cdn_base || !Array.isArray(catalog.materials)) {
    return text("재료 목록을 지금 읽지 못했어요. 잠시 뒤 다시 시도하거나 직접 그려 주세요.", true);
  }
  if (name === "search_materials") {
    const q = String(args.query ?? "").trim().slice(0, 200);
    if (!q) return text("query 가 필요해요.", true);
    const hits = searchMaterials(catalog, q);
    if (!hits.length) {
      console.log(JSON.stringify({ event: "materials_search_miss", query: q }));
      return text({ status: "no_match", query: q, hint: "요청한 재료를 찾지 못했어요. 작품·사료·실측 자료가 관찰 근거라면 교사 제공 자료나 외부 원출처를 확인하세요. 검증 가능한 원리로 설명할 수 있는 경우에는 모식도나 계산 모형을 사용할 수 있어요." });
    }
    return text({ status: "ok", results: hits });
  }
  const id = String(args.id ?? "").trim().slice(0, 100);
  if (!id) return text("id 가 필요해요.", true);
  const detail = materialDetail(catalog, id);
  return detail ? text(detail) : text(`없는 재료 id: ${id}`, true);
}

// ---- JSON-RPC ----

const ok = (id, result) => ({ jsonrpc: "2.0", id, result });
const fail = (id, code, message) => ({ jsonrpc: "2.0", id, error: { code, message } });
function text(value, isError = false) {
  return { content: [{ type: "text", text: typeof value === "string" ? value : JSON.stringify(value, null, 1) }], ...(isError ? { isError: true } : {}) };
}

async function callTool(name, args) {
  if (name === "search_materials" || name === "get_material") return materials(name, args);
  return text(`없는 도구: ${name}`, true);
}

export async function handleMessage(msg) {
  if (!msg || typeof msg !== "object" || msg.jsonrpc !== "2.0" || typeof msg.method !== "string") return fail(null, -32600, "Invalid Request");
  const { id, method, params } = msg;
  if (id === undefined) return null;
  switch (method) {
    case "initialize": {
      const asked = params?.protocolVersion;
      return ok(id, {
        protocolVersion: SUPPORTED_VERSIONS.includes(asked) ? asked : SUPPORTED_VERSIONS[0],
        capabilities: { tools: {} },
        serverInfo: { name: "phedy", version: "1.1.3" },
        instructions: INSTRUCTIONS,
      });
    }
    case "ping":
      return ok(id, {});
    case "tools/list":
      return ok(id, { tools: TOOLS });
    case "tools/call": {
      if (!params || typeof params.name !== "string") return fail(id, -32602, "Invalid params");
      const args = params.arguments && typeof params.arguments === "object" ? params.arguments : {};
      return ok(id, await callTool(params.name, args));
    }
    default:
      return fail(id, -32601, "Method not found");
  }
}

const json = (body, status = 200) => new Response(JSON.stringify(body), { status, headers: { "content-type": "application/json" } });

export default {
  async fetch(request, env) {
    const url = new URL(request.url);

    if (url.pathname === "/.well-known/openai-apps-challenge") {
      const token = env?.CHALLENGE_TOKEN;
      return token ? new Response(token, { headers: { "content-type": "text/plain; charset=utf-8" } }) : new Response("not found", { status: 404 });
    }

    if (url.pathname !== "/mcp" && url.pathname !== "/") return new Response("not found", { status: 404 });
    if (request.method !== "POST") return json({ error: "이 연결은 POST 만 받아요." }, 405);

    let body;
    try {
      body = await request.json();
    } catch {
      return json(fail(null, -32700, "Parse error"), 400);
    }
    if (Array.isArray(body)) {
      if (!body.length || body.length > MAX_BATCH) return json(fail(null, -32600, "Invalid Request"), 400);
      const out = (await Promise.all(body.map(handleMessage))).filter(Boolean);
      return out.length ? json(out) : new Response(null, { status: 202 });
    }
    const res = await handleMessage(body);
    return res ? json(res) : new Response(null, { status: 202 });
  },
};
