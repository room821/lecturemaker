// node --test mcp/test/*.test.mjs
import assert from "node:assert/strict";
import { test } from "node:test";

import worker from "../src/index.js";

const RAW = "https://raw.githubusercontent.com";
const INDEX = `${RAW}/room821/lecturemaker/main/skills.json`;
const FILES = {
  [INDEX]: JSON.stringify({
    skills: {
      "lecture-deck": { base: `${RAW}/room821/lecturemaker/main`, manifest: "skill-files.txt" },
      "lecture-sim": { base: `${RAW}/room821/lecturemaker/main/skills/lecture-sim`, manifest: "skill-files.txt" },
    },
  }),
  [`${RAW}/room821/lecturemaker/main/SKILL.md`]: "# deck guide",
  [`${RAW}/room821/lecturemaker/main/skills/lecture-sim/reference/craft.md`]: "# sim craft",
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
  assert.equal(out.result.serverInfo.name, "phedy");
  assert.match(out.result.instructions, /get_guide/);
});

test("tools carry explicit read-only annotations", async () => {
  const out = await rpc("tools/list", {});
  const names = out.result.tools.map((t) => t.name);
  assert.deepEqual(names, ["get_guide", "search_materials", "get_material"]);
  for (const t of out.result.tools) {
    assert.equal(t.annotations.readOnlyHint, true);
    assert.equal(t.annotations.destructiveHint, false);
    assert.equal(t.annotations.openWorldHint, false);
  }
});

test("get_guide reads SKILL.md via skills.json", async () => {
  stubFetch();
  const r = await call("get_guide", { skill: "lecture-deck" });
  assert.equal(r.isError, undefined);
  assert.match(r.content[0].text, /# deck guide/);
});

test("get_guide reads a reference file for the merged sim skill", async () => {
  stubFetch();
  const r = await call("get_guide", { skill: "lecture-sim", path: "reference/craft.md" });
  assert.match(r.content[0].text, /# sim craft/);
});

test("get_guide refuses scripts and traversal", async () => {
  stubFetch();
  for (const path of ["scripts/gate.py", "../SKILL.md", "reference/../x.md", "/etc/passwd"]) {
    const r = await call("get_guide", { skill: "lecture-deck", path });
    assert.equal(r.isError, true, path);
  }
});

test("get_guide with unknown skill is a tool error", async () => {
  stubFetch();
  const r = await call("get_guide", { skill: "other" });
  assert.equal(r.isError, true);
});

test("search_materials finds models, not parts", async () => {
  stubFetch();
  const r = await call("search_materials", { query: "심장" });
  const body = JSON.parse(r.content[0].text);
  assert.equal(body.status, "ok");
  assert.deepEqual(body.results.map((x) => x.id), ["heart-3d"]);
});

test("search_materials miss says to draw it", async () => {
  stubFetch();
  const body = JSON.parse((await call("search_materials", { query: "콩팥" })).content[0].text);
  assert.equal(body.status, "no_match");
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
