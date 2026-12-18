import { searchMaterials } from "../src/index.js";
// node --test mcp/test/*.test.mjs
import assert from "node:assert/strict";
import { test } from "node:test";

import worker from "../src/index.js";

const RAW = "https://raw.githubusercontent.com";
const FILES = {
  [`${RAW}/room821/phedy-materials/main/index.json`]: JSON.stringify({
    version: 1,
    cdn_base: "https://cdn.jsdelivr.net/npm/phedy-materials",
    materials: [
      { id: "heart-3d", kind: "model3d", ref: "1.4.0", title_ko: "심장", keywords: ["심장", "판막"], files: { model: "models/heart.glb.js" }, use_with: "viewer", notes_ko: "쓰는 법", license: "CC BY 4.0" },
      { id: "viewer", kind: "part", ref: "1.4.0", title_ko: "보기 부품", keywords: ["심장"], files: { js: "parts/viewer.js" } },
    ],
  }),
};

function env(over = {}) {
  return { CHALLENGE_TOKEN: "tok123", ...over };
}

function stubFetch() {
  const calls = [];
  globalThis.fetch = async (url) => {
    calls.push(String(url));
    const body = FILES[String(url)];
    return body === undefined ? new Response("nope", { status: 404 }) : new Response(body, { status: 200 });
  };
  return calls;
}

async function rpc(method, params, id = 1) {
  const res = await worker.fetch(
    new Request("https://mcp.phedy.ai/mcp", { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ jsonrpc: "2.0", id, method, params }) }),
    env(),
  );
  return res.json();
}

async function call(name, args) {
  const out = await rpc("tools/call", { name, arguments: args });
  return out.result;
}

test("domain challenge returns the token as plain text", async () => {
  const res = await worker.fetch(new Request("https://mcp.phedy.ai/.well-known/openai-apps-challenge"), env());
  assert.equal(res.status, 200);
  assert.equal(await res.text(), "tok123");
  assert.match(res.headers.get("content-type"), /text\/plain/);
});

test("challenge without a configured token is 404", async () => {
  const res = await worker.fetch(new Request("https://mcp.phedy.ai/.well-known/openai-apps-challenge"), env({ CHALLENGE_TOKEN: "" }));
  assert.equal(res.status, 404);
});

test("initialize answers with server info and instructions", async () => {
  stubFetch();
  const out = await rpc("initialize", { protocolVersion: "2025-06-18" });
  assert.equal(out.result.protocolVersion, "2025-06-18");
  assert.deepEqual(out.result.serverInfo, { name: "phedy", version: "1.1.3" });
  assert.match(out.result.instructions, /search_materials/);
});

test("tools carry explicit read-only annotations", async () => {
  const out = await rpc("tools/list", {});
  const names = out.result.tools.map((t) => t.name);
  assert.deepEqual(names, ["search_materials", "get_material"]);
  for (const t of out.result.tools) {
    assert.equal(t.annotations.readOnlyHint, true);
    assert.equal(t.annotations.destructiveHint, false);
    assert.equal(t.annotations.openWorldHint, false);
  }
});

test("search_materials finds models, not parts", async () => {
  stubFetch();
  const r = await call("search_materials", { query: "심장" });
  const body = JSON.parse(r.content[0].text);
  assert.equal(body.status, "ok");
  assert.deepEqual(body.results.map((x) => x.id), ["heart-3d"]);
});

test("search_materials miss routes primary sources and explanatory models", async () => {
  stubFetch();
  const body = JSON.parse((await call("search_materials", { query: "콩팥" })).content[0].text);
  assert.equal(body.status, "no_match");
  assert.match(body.hint, /외부 원출처/);
  assert.match(body.hint, /계산 모형/);
});

test("get_material builds pinned jsDelivr urls with its part", async () => {
  stubFetch();
  const body = JSON.parse((await call("get_material", { id: "heart-3d" })).content[0].text);
  assert.equal(body.urls.model, "https://cdn.jsdelivr.net/npm/phedy-materials@1.4.0/models/heart.glb.js");
  assert.equal(body.useWith.id, "viewer");
  assert.equal(body.notes_ko, "쓰는 법");
});

test("unknown method is -32601, notifications get 202, bad json is 400", async () => {
  assert.equal((await rpc("nope", {})).error.code, -32601);
  const n = await worker.fetch(new Request("https://mcp.phedy.ai/mcp", { method: "POST", body: JSON.stringify({ jsonrpc: "2.0", method: "notifications/initialized" }) }), env());
  assert.equal(n.status, 202);
  const b = await worker.fetch(new Request("https://mcp.phedy.ai/mcp", { method: "POST", body: "{" }), env());
  assert.equal(b.status, 400);
});

test("GET on /mcp is 405 and other paths are 404", async () => {
  assert.equal((await worker.fetch(new Request("https://mcp.phedy.ai/mcp"), env())).status, 405);
  assert.equal((await worker.fetch(new Request("https://mcp.phedy.ai/zzz"), env())).status, 404);
});

test("industrial history phrase does not match unrelated anatomy", () => {
  const catalog = {
    materials: [{
      id: "conduction",
      kind: "model3d",
      title_ko: "굴심방결절",
      parts_ko: ["굴심방결절"],
    }, {
      id: "digestive",
      kind: "model3d",
      title_ko: "소화계통",
      keywords: ["공장"],
    }],
  };
  assert.deepEqual(searchMaterials(catalog, "루이스 하인 굴 통조림 공장 사료"), []);
  assert.equal(searchMaterials(catalog, "굴")[0].id, "conduction");
  assert.equal(searchMaterials(catalog, "소화계통 공장")[0].id, "digestive");
});

test("GitHub-distributed viewer keeps the main model pinned to npm", async () => {
  const { materialDetail } = await import("../src/index.js");
  const catalog = {
    cdn_base: "https://cdn.jsdelivr.net/npm/phedy-materials",
    materials: [
      { id: "kidney", ref: "1.14.0", files: { model: "kidney.js" }, use_with: "viewer" },
      { id: "viewer", ref: "viewer-1.16.2", distribution: "github", files: { module: "viewer.js" } },
    ],
  };
  const detail = materialDetail(catalog, "kidney");
  assert.equal(detail.urls.model, "https://cdn.jsdelivr.net/npm/phedy-materials@1.14.0/kidney.js");
  assert.equal(detail.useWith.urls.module, "https://cdn.jsdelivr.net/gh/room821/phedy-materials@viewer-1.16.2/viewer.js");
});
