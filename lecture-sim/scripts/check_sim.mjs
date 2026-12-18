#!/usr/bin/env node
/**
 * 시각 자료 HTML 이 형식 사양(reference/format.md)에 맞는지 본다. 외부 패키지 없음.
 * 페디가 올릴 때 하는 깨짐 확인과 같은 항목을 같은 기준으로 알려 준다(막지 않음).
 *
 * Usage:
 *   node scripts/check_sim.mjs outputs/name.html            # 글만 읽는 검사
 *   node scripts/check_sim.mjs outputs/name.html --render   # + 브라우저로 1280×720, 1280×800, 390×844 에서 돌려 보기(playwright 있을 때)
 *   node scripts/check_sim.mjs outputs/name.html --render --shots out/shots   # + 각 화면을 처음·조작 뒤로 찍어 저장(눈으로 보고 고칠 때)
 *     재생 단추가 있으면 시계를 30분의 1초씩 넘기며 눌러 돌리고, 움직임을 0.5초마다 motion-NN.png 로 찍는다.
 *     시간 막대(range)가 있으면 그 빠르기를 매 장면 재서 갑자기 서거나 빨라지는 곳을 알린다(SIM-SPEED-JUMP).
 * 끝 코드: 꼭 지킬 것(blocker)이 있으면 1, 아니면 0.
 */
import fs from 'node:fs';
import path from 'node:path';
import { createHash } from 'node:crypto';
import { pathToFileURL } from 'node:url';

export const ALLOWED = [
  'https://cdn.jsdelivr.net/npm/katex@0.16.11/dist/',
  'https://cdn.jsdelivr.net/gh/orioncactus/pretendard@v1.3.9/',
  'https://fonts.googleapis.com/css2?',
  'https://fonts.gstatic.com/',
  // 3D 재료(12-04): 페디 재료 부품·모형과 그 부품이 쓰는 three.js. 버전을 박은 주소만(아래 PINNED)
  'https://cdn.jsdelivr.net/npm/three@0.160.0/',
];
// 재료 꾸러미는 판이 오르므로 앞부분 대신 「숫자 버전을 박았는지」로 본다(@latest·버전 없음은 목록 밖)
const PINNED = [/^https:\/\/cdn\.jsdelivr\.net\/npm\/phedy-materials@\d+\.\d+\.\d+\//];
const allowed = (u) => ALLOWED.some((p) => u.startsWith(p)) || PINNED.some((re) => re.test(u));
const usesMaterial = (html) => /https:\/\/cdn\.jsdelivr\.net\/npm\/phedy-materials@\d+\.\d+\.\d+\//.test(html);

const NET = [[/\bfetch\s*\(/, 'fetch'], [/\bXMLHttpRequest\b/, 'XMLHttpRequest'], [/\bnew\s+WebSocket\b/, 'WebSocket'], [/\bEventSource\b/, 'EventSource'],
  [/\bsendBeacon\s*\(/, 'sendBeacon'], [/\bimport\s*\(/, '동적 import'], [/\bnavigator\.serviceWorker\b/, 'serviceWorker'], [/\bnew\s+Worker\s*\(/, 'Worker']];
const SVG_NAMES = { orientation: 'orient', strokeWidth: 'stroke-width', textAnchor: 'text-anchor', fontSize: 'font-size', fontWeight: 'font-weight', fillOpacity: 'fill-opacity',
  strokeOpacity: 'stroke-opacity', strokeDasharray: 'stroke-dasharray', strokeLinecap: 'stroke-linecap', markerEnd: 'marker-end', markerStart: 'marker-start', dominantBaseline: 'dominant-baseline' };
const EMOJI = /\p{Emoji_Presentation}|\p{Extended_Pictographic}️/u;

export function staticSimFindings(html) {
  const f = [];
  const add = (level, id, message) => f.push({ level, id, message });
  const urls = [
    ...[...html.matchAll(/\b(?:src|href|action|poster|data)\s*=\s*["']?\s*((?:https?:)?\/\/[^"'\s>]+)/gi)].map((m) => m[1]),
    ...[...html.matchAll(/@import\s+(?:url\()?["']?((?:https?:)?\/\/[^"')\s]+)/gi)].map((m) => m[1]),
    ...[...html.matchAll(/url\(\s*["']?((?:https?:)?\/\/[^"')\s]+)/gi)].map((m) => m[1]),
    ...[...html.matchAll(/\bimport\s+(?:[^"';]+\s+from\s+)?["']((?:https?:)?\/\/[^"']+)/gi)].map((m) => m[1]),
  ];
  for (const u of new Set(urls)) if (!allowed(u)) add('blocker', 'SIM-EXT', `허용 목록 밖 바깥 주소: ${u.slice(0, 100)} — 학생 화면에서 막혀요. 파일 안에 넣거나 직접 그려요.`);
  for (const [re, what] of NET) if (re.test(html)) add('blocker', 'SIM-NET', `${what} 로 바깥에 나가려 해요 — 학생 화면에서 막혀요. 값은 코드 안에.`);
  // 재료 줄: 무엇을 바탕으로 썼는지(또는 왜 못 썼는지)를 맨 위 주석에 남겨야 한다. 찾아보지 않고 지어 그리는 것을 막는다
  if (!/<!--[\s\S]*?재료\s*:/.test(html.slice(0, 20000))) add('blocker', 'SIM-MATERIAL', 'HTML 맨 위 주석에 「재료:」 줄이 없어요 — 쓴 그림과 출처(강의 자료 n쪽, 받은 그림·라이선스), 찾은 검색어, 못 찾았으면 그 까닭을 적어요.');
  // 재료 줄이 「바탕」·그림 파일을 말하는데 파일 안에 그림이 하나도 없으면, 쓰지 않은 재료를 쓴 것처럼 적은 것이다
  const matLine = (html.slice(0, 20000).match(/<!--[\s\S]*?재료\s*:([\s\S]*?)-->/) || [])[1] || '';
  if (/바탕|\.(?:webp|png|jpe?g)\b|found\d/i.test(matLine) && !/<(?:img|image)\b[^>]*(?:src|href)\s*=\s*["']data:image/i.test(html) && !/["'`]data:image\//.test(html) && !usesMaterial(html))
    add('blocker', 'SIM-MATERIAL-UNUSED', '「재료:」 줄은 그림을 바탕으로 썼다는데 파일 안에 그림이 없어요 — 그 그림을 실제로 깔거나(imageBase), 구성을 따라 다시 그렸다면 「구성을 따라 코드로 다시 그림」과 요소를 적어요.');
  const observationMode = html.match(/<!--\s*관찰 방식\s*:\s*(구조·비교|과정)\s*-->/)?.[1];
  if (usesMaterial(html) && /model-viewer\/v[4-9]/.test(html)) {
    if (!observationMode)
      add('warning', 'SIM-3D-PURPOSE', '관찰 방식이 없어요. 구조·비교면 공간 관계가 읽히는 시점을 정하고, 과정이면 실제 변화를 보여 주세요.');
    else if (observationMode === '과정' && !/\.heartCycle\s*\(|\.pulse\s*\(|\.flow\s*\(|\.setProgress\s*\(/.test(html))
      add('warning', 'SIM-3D-STATIC', '과정 자료의 3D에서 재료와 도식의 시간 변화를 확인할 수 없어요.');
  }
  // 파일 밖 그림: 상대 주소로 남은 그림은 페디에 한 파일로 올리면 깨진다(속성이든 스크립트 문자열이든)
  const localImgs = new Set([...html.matchAll(/["'`]((?!data:|https?:|\/\/)[\w./-]+\.(?:png|jpe?g|webp|gif))["'`]/gi)].map((m) => m[1]));
  if (localImgs.size) add('blocker', 'SIM-LOCAL-ASSET', `그림이 파일 밖에 있어요(${[...localImgs].slice(0, 3).join(', ')}) — python3 tools/inline_assets.py 결과.html 을 돌려 파일 안에 넣어요.`);
  // 넣어 둔 그림을 숨겨 두고 따로 그린 경우: 재료를 「참고」로만 숨기면 재료를 쓴 것이 아니다
  for (const m of html.matchAll(/<(?:img|image)\b[^>]*\b(?:class|id)="([^"]+)"[^>]*(?:src|href)="data:image/gi)) {
    for (const name of m[1].split(/\s+/)) {
      const re = new RegExp(`[.#]${name.replace(/[-]/g, '\\-')}\\s*\\{[^}]*(?:display\\s*:\\s*none|visibility\\s*:\\s*hidden|opacity\\s*:\\s*0(?![.\\d]))`, 'i');
      if (re.test(html)) add('blocker', 'SIM-HIDDEN-ASSET', `넣어 둔 그림(${name})을 숨겨 놓았어요 — 재료는 무대의 바탕으로 보여야 해요. 숨긴 채 따로 그리지 말고 그 그림 위에 겹쳐요.`);
    }
  }
  // 파일 안 스크립트 문법: 하나라도 틀리면 학생 화면이 통째로 빈다. 브라우저 없이도 잡는다
  for (const m of html.matchAll(/<script(?![^>]*\bsrc=)(?![^>]*type=["'](?:module|application\/json|text\/template)["'])[^>]*>([\s\S]*?)<\/script>/gi)) {
    try {
      if (/^<script\b[^>]*\btype=["']importmap["']/i.test(m[0])) {
        const map = JSON.parse(m[1]);
        for (const entries of [map.imports, ...Object.values(map.scopes ?? {})]) {
          for (const url of Object.values(entries ?? {})) {
            if (typeof url === 'string' && /^(https?:)?\/\//.test(url) && !allowed(url))
              add('blocker', 'SIM-EXT', `허용 목록 밖 importmap 주소: ${url.slice(0, 100)}`);
          }
        }
      } else new Function(m[1]);
    }
    catch (e) {
      const before = html.slice(0, m.index).split('\n').length;
      add('blocker', 'SIM-SYNTAX', `스크립트 문법 오류(${before}번째 줄의 <script>): ${e.message} — 이대로면 화면이 그려지지 않아요.`);
    }
  }
  for (const tag of html.match(/<(?:svg|marker|path|line|polyline|polygon|rect|circle|ellipse|text|tspan|g)\b[^>]*>/g) ?? []) {
    for (const m of tag.matchAll(/\s([A-Za-z_]+)\s*=/g)) if (Object.hasOwn(SVG_NAMES, m[1])) add('warning', 'SIM-SVG', `SVG 속성 「${m[1]}」은 없는 이름 — 「${SVG_NAMES[m[1]]}」.`);
  }
  for (const m of html.matchAll(/setAttribute(?:NS)?\(\s*(?:null\s*,\s*)?["'`]([A-Za-z_-]+)["'`]/g)) if (Object.hasOwn(SVG_NAMES, m[1])) add('warning', 'SIM-SVG', `SVG 속성 「${m[1]}」은 없는 이름 — 「${SVG_NAMES[m[1]]}」.`);
  if (/\b(?:alert|confirm|prompt)\s*\(/.test(html)) add('warning', 'SIM-BOX', 'alert/confirm/prompt 는 학생 화면 틀에서 안 떠요 — 화면 안 글로.');
  if (/\bwindow\.open\s*\(/.test(html)) add('warning', 'SIM-BOX', 'window.open 은 학생 화면 틀에서 안 열려요.');
  const visible = html.replace(/<script[\s\S]*?<\/script>/gi, ' ').replace(/<style[\s\S]*?<\/style>/gi, ' ').replace(/<[^>]+>/g, ' ');
  if (/<h1\b[^>]*>\s*개념 이름\s*<\/h1>/iu.test(html) || visible.includes('무엇을 보거나 움직여 보라는 해요체 한 문장.')) {
    add('blocker', 'SIM-PLACEHOLDER', '시작 파일의 예시 제목이나 안내가 남았어요. 실제 수업 화면 문구로 바꿔요.');
  }
  const emo = EMOJI.exec(visible)?.[0];
  if (emo) add('warning', 'TXT-3', `이모지 「${emo}」 — 글이나 도형으로.`);
  if (/linear-gradient|radial-gradient/.test(html)) add('warning', 'AI-2', '그라데이션이 있어요 — 데이터를 나타내는 것이 아니면 빼요.');
  if (/shadowBlur\s*=\s*(?:[2-9]\d|1\d)/.test(html)) add('warning', 'AI-2', '캔버스 빛 번짐(shadowBlur)이 커요 — 네온 효과는 빼요.');
  // 문구: 화면에 보이는 글과 스크립트 안 한글 글자열
  const jsText = [...html.matchAll(/<script[\s\S]*?<\/script>/gi)].flatMap((m) => [...m[0].matchAll(/(['"`])((?:(?!\1)[^\\\n]|\\.)*[가-힣](?:(?!\1)[^\\\n]|\\.)*)\1/g)].map((x) => x[2]));
  for (const w of wordingFindings([visible, ...jsText].join('\n'))) add('warning', w.id, w.message);
  return f;
}

// AI 티 나는 말투. 걸리면 해요체 한 문장이나 명사구로 다시 쓴다.
export function wordingFindings(text) {
  text = text.replace(/[^\n.]*(licensed under|Creative Commons|CC BY|CC0)[^\n]*/gi, ' '); // 라이선스 표기는 원문 그대로 둔다
  const out = [], seen = new Set();
  const hit = (id, re, msg) => { const m = text.match(re); if (m && !seen.has(id + m[0])) { seen.add(id + m[0]); out.push({ id, message: `「${m[0].trim().slice(0, 40)}」 — ${msg}` }); } };
  hit('TXT-ARROW', /\S+\s*→\s*\S+/, '「→」 화살표 안내예요. 「~하면 ~해요」처럼 문장으로.');
  hit('TXT-ONOFF', /(켜짐|꺼짐)/, '켜짐/꺼짐 글자 대신 스위치 모양으로 상태를 보여요.');
  hit('TXT-HYPE', /(완벽|한눈에|모든 것|쉽게 이해|놀라운|핵심 정리|마스터)/, '과장 문구예요. 다루는 것 이름 그대로.');
  hit('TXT-MD', /(\*\*[^*]+\*\*|^#{1,3}\s)/m, '마크다운 기호가 화면에 보여요.');
  return out;
}

// 찍은 화면을 실제로 보고 적었는지. 파일이 바뀌면 다시 보고 적어야 넘어간다.
export const LOOK_QUESTIONS = [
  '설계에서 예상한 첫 시선·행동·근거 위치와 PC 및 폰에서 실제로 읽힌 순서를 비교했나요? 차이가 원래 과제를 바꿨는지 적어요. 첫 화면에서 무엇이 실제로 먼저 보이나요? 제목·안내·조작부와 학습 근거의 위치·크기를 비교하고 어떤 순서로 읽히는지 적어요.',
  '답을 바꾸는 가장 작은 경계·색·글자가 어디에 있나요? PC와 휴대폰에서 주변의 유사한 부분과 구별하고 실제로 판독했나요? 그림 전체의 크기와 따로 평가해요. 수업의 판단 근거가 화면 어디에 있나요? 관찰할 부품, 축, 구절 또는 영역을 화면 속 위치로 짚고 원자료와 일치하는지 적어요. 축척·눈금·확대가 근거라면 최종 화면의 비율이나 확대에서 먼저 보이는 특징과 그 특징으로 내릴 판단을 적어요.',
  '직접 관찰한 사실과 그 사실로 설명할 관계는 무엇인가요? 둘을 연결하는 판독 규칙이나 단서가 화면의 어느 위치에, 어느 시점에 보이나요?',
  '넓은 화면과 휴대폰에서 각각 제목·그림·조작·해설의 비례, 글자와 색의 위계, 버튼의 역할과 상태를 직접 비교해요. 가장 먼저 고칠 디자인 문제와 그 위치를 적어요. 초안을 유지했다면 화면에서 확인한 근거를 적어요.',
  '1280×720과 폰 화면에서 조작 직후에도 함께 읽어야 할 근거가 같은 화면에 들어오나요? 번갈아 읽는 방식이라면 비교 위치와 기준이 유지되나요?',
  '위험 장면에서 어떤 틀린 이유로 같은 답을 얻을 수 있나요? 두 설명을 가르는 값·방향·위치를 짚고 자동으로 검사한 항목과 직접 확인한 캡처를 적어요. 화면을 바꿨다면 같은 조건에서 다시 본 결과를 적어요. 시나리오만 바꾼 경우 검사 보완이라고 적어요.',
  '재생 장면(motion-NN.png)을 순서대로 넘겨 보면 막히는 순간이 충분히 오래 보이나요? 갑자기 서거나 빨라지는 곳, 도식과 3D가 어긋나는 곳, 너무 빨라 못 보는 순간이 있나요? 움직임이 필요한 관계와 멈춰 볼 순간을 짚어요. 정지·비교를 택했다면 입력 뒤 저절로 일어나는 변화가 학습에 필요한지, 그 방식을 선택해도 어떤 근거가 남는지 적어요.',
];
export function lookGate(shotsDir, html, { requireEvidence = false, scene } = {}) {
  const details = scene?.coverage?.flatMap(entry => (entry.sourceDetails ?? []).map(detail => ({
    ...detail, at: entry.at,
  }))) ?? [];
  const manualStages = [...new Set(scene?.coverage?.filter(e => e.manualEvidence).map(e => e.at) ?? [])];
  const hash = createHash('sha256').update(html).digest('hex').slice(0, 12);
  const p = path.join(shotsDir, 'look.md');
  const template = () => [`# 찍은 화면 보고 적기`, `파일: ${hash}`, '',
    `이 폴더의 뷰포트 캡처(*-viewport.png)와 페이지 전체·재생 장면을 이미지 보는 도구로 열고(파일 이름만 보고 적지 않음) 아래에 답을 적어요. 「아니요」나 고칠 곳이 나오면 고치고 다시 찍어요.`, '',
    ...(requireEvidence ? ['근거 직접 확인: 미확인', '재설계 필요: 미판정', '학생 과제 수행: 미확인', '수업 사용: 보류', '변경 분류:', ...manualStages.flatMap(at => [`위험 ${at} 판독:`, `위험 ${at} PC:`, `위험 ${at} 폰:`]), ...details.flatMap(({ id }) => [`원본 ${id} PC 획:`, `원본 ${id} 폰 획:`]), '틀린 설명:', '타당한 설명:', '구별 조건과 두 예측:', '실제로 읽은 결과:', 'PC 캡처:', '폰 캡처:', ''] : []),
    ...LOOK_QUESTIONS.flatMap((q, i) => [`## ${i + 1}. ${q}`, '', '판정: 미검토', '답:', ''])].join('\n');
  if (!fs.existsSync(p)) { fs.writeFileSync(p, template()); return { level: 'blocker', id: 'SIM-LOOK', message: `${p} 를 만들었어요. 찍은 화면을 열어 보고 질문 ${LOOK_QUESTIONS.length}개에 답을 적은 뒤 다시 돌려요.` }; }
  const body = fs.readFileSync(p, 'utf8');
  if (!body.includes(`파일: ${hash}`) || LOOK_QUESTIONS.some((q, i) => !body.includes(`## ${i + 1}. ${q}\n`))) {
    const revision = createHash('sha256').update(body).digest('hex').slice(0, 12);
    fs.writeFileSync(path.join(shotsDir, `look-previous-${revision}.md`), body);
    fs.writeFileSync(p, template());
    return { level: 'blocker', id: 'SIM-LOOK', message: `파일이나 검토 질문이 바뀌어서 ${p} 를 새로 만들었어요. 이전 기록을 보존했어요. 새 화면으로 다시 적어요.` };
  }
  if (requireEvidence) {
    const header = body.split(/^## /m)[0];
    const field = name => header.split('\n').find(line => line.startsWith(name + ':'))?.slice(name.length + 1).trim();
    const captures = [['PC 캡처', '1280x720-'], ['폰 캡처', '390-']];
    const hasCaptures = captures.every(([label, prefix]) => {
      const file = field(label);
      return file?.startsWith(prefix) && /^[-\w]+-viewport\.png$/.test(file) && fs.existsSync(path.join(shotsDir, file));
    });
    const riskConfirmed = manualStages.every(at => {
      const suffix = at === 'first' ? '1-first' : `step-${at}`;
      return field(`위험 ${at} 판독`) && [['PC','1280x720'],['폰','390']].every(([device, prefix]) => {
        const name = `${prefix}-${suffix}-viewport.png`;
        return field(`위험 ${at} ${device}`) === name && fs.existsSync(path.join(shotsDir, name));
      });
    });
    const reviewFields = ['초안 유지', '검사 보완', '표시·구현 수정', '관찰 구성 재설계'];
    const observedDetails = ['PC', '폰'].every(device => {
      const values = details.map(({ id }) => field(`원본 ${id} ${device} 획`));
      return values.every(value => value?.length >= 10 && !/미확인|안 보|흐려|확인 불가/.test(value)) &&
        new Set(values).size === values.length;
    });
    if (!riskConfirmed || !observedDetails || field('학생 과제 수행') !== '완료' ||
        !['적합', '조건부 적합'].includes(field('수업 사용')) || !reviewFields.includes(field('변경 분류'))) {
      return { level: 'blocker', id: 'SIM-LOOK', message: '원래 학생 과제의 수행 및 사용 판정, 변경 분류와 각 직접 판독 장면의 PC·폰 캡처를 확인해요.' };
    }
    if (field('근거 직접 확인') !== '확인' || field('재설계 필요') !== '해결 또는 불필요' ||
        !['틀린 설명', '타당한 설명', '구별 조건과 두 예측', '실제로 읽은 결과'].every(field) || !hasCaptures) {
      return { level: 'blocker', id: 'SIM-LOOK', message: '두 설명의 예측, 실제 화면 근거와 PC·폰 캡처, 직접 확인 및 재설계 상태를 기록해요.' };
    }
  }
  const items = body.split(/^## /m).slice(1);
  const answers = items.map((section) => (section.split(/^답:/m)[1] || '').trim());
  const unresolved = items.flatMap((section, i) =>
    /^판정:[ 	]*합격[ 	]*$/m.test(section.split(/^답:/m)[0]) ? [] : [i + 1]);
  if (unresolved.length) return { level: 'blocker', id: 'SIM-LOOK', message: `${p} 의 ${unresolved.join(', ')}번 판정을 확인해요. 수정 필요, 확인 불가, 미검토는 합격 처리하지 않아요.` };
  const empty = answers.filter((a) => a.length < 15).length;
  if (answers.length < LOOK_QUESTIONS.length || empty) return { level: 'blocker', id: 'SIM-LOOK', message: `${p} 에 비었거나 너무 짧은 답이 ${empty || LOOK_QUESTIONS.length}개예요. 화면을 열어 보고 보이는 그대로 적어요.` };
  const uniqueAnswers = new Set(answers.map((answer) => answer.normalize('NFKC').replace(/\s+/gu, ' ').trim()));
  if (uniqueAnswers.size < answers.length) return { level: 'blocker', id: 'SIM-LOOK', message: `${p} 에 같은 답을 반복했어요. 각 질문에 해당하는 화면 근거를 적어요.` };
  return null;
}

async function captureScene(page, base) {
  await page.screenshot({ path: `${base}-viewport.png` });
  await page.screenshot({ path: `${base}.png`, fullPage: true });
}

// Author-specified classroom flow. Use browser input and visible evidence instead of invoking page internals.
async function verifyScene(page, scene, shot) {
  const options = { timeout: 2500 };
  function inViewport(box) {
    const viewport = page.viewportSize();
    return box && box.x >= 0 && box.y >= 0 &&
      box.x + box.width <= viewport.width + 1 && box.y + box.height <= viewport.height + 1;
  }

  function visibleText(locator) {
    return locator.evaluate(element => element instanceof SVGElement ? element.textContent : element.innerText, undefined, options);
  }

  async function quantity(locator, attribute) {
    let value;
    if (attribute) {
      value = await locator.evaluate((element, name) => {
        const { width, height } = element.getBoundingClientRect();
        // SVG measurement lines can have exactly one zero dimension even when drawn.
        if (!(width || height) || getComputedStyle(element).visibility !== 'visible') return null;
        return element.getAttribute(name);
      }, attribute, options);
    } else {
      await locator.waitFor({ ...options, state: 'visible' });
      value = await visibleText(locator);
    }
    const match = value?.replaceAll('−', '-').match(/[-+]?\d+(?:\.\d+)?(?:e[-+]?\d+)?/i);
    if (!match) throw new Error('수치가 보이지 않음');
    return Number(match[0]);
  }

  async function check(expect, retry = true) {
    const base = page.locator(expect.target);
    const target = expect.text === undefined ? base : base.filter({ hasText: expect.text });
    const number = expect.number;
    try {
      if (!number?.attribute || expect.text !== undefined) {
        await target.waitFor({ ...options, state: expect.hidden ? 'hidden' : 'visible' });
      }
      if (expect.text !== undefined && !(await visibleText(target)).includes(expect.text)) throw new Error('text');
      if (expect.inViewport && !inViewport(await target.boundingBox(options))) throw new Error('viewport');
      if (!number) return;
      const deadline = Date.now() + options.timeout;
      do {
        const actual = await quantity(base, number.attribute);
        const expected = number.other ? await quantity(page.locator(number.other), number.otherAttribute) : number.equals;
        if (Math.abs(actual - expected) <= (number.tolerance ?? 0)) return;
        if (!retry) break;
        await page.waitForTimeout(40);
      } while (Date.now() < deadline);
      throw new Error('number');
    } catch (error) {
      if (error.message === 'viewport') throw new Error(`「${expect.target}」 뷰포트 안에 온전히 보여야 함`);
      const requirement = number ? `의 수치가 ${number.other || number.equals}와 일치해야 함`
        : expect.hidden ? '숨겨져야 함' : expect.text !== undefined ? `「${expect.text}」이 보여야 함` : '보여야 함';
      throw new Error(`「${expect.target}」 ${requirement}`);
    }
  }
  async function checkTogether(expectations, retry = true) {
    const deadline = Date.now() + options.timeout;
    let failures;
    do {
      failures = await page.evaluate((items) => {
        function read(selector) {
          const element = document.querySelector(selector);
          const rect = element?.getBoundingClientRect();
          let closedDisclosure = false;
          for (let parent = element?.parentElement; parent; parent = parent.parentElement) {
            if (parent instanceof HTMLDetailsElement && !parent.open &&
                ![...parent.children].find(child => child.tagName === 'SUMMARY')?.contains(element)) {
              closedDisclosure = true;
              break;
            }
          }
          const visible = Boolean(!closedDisclosure && rect && (rect.width || rect.height) &&
            getComputedStyle(element).visibility === 'visible');
          const text = visible ? element.innerText ?? element.textContent : '';
          const fits = visible && rect.top >= 0 && rect.left >= 0 &&
            rect.right <= innerWidth + 1 && rect.bottom <= innerHeight + 1;
          return { element, visible, text, fits, rect };
        }
        function numberAt(record, attribute) {
          const value = attribute ? record.element?.getAttribute(attribute) : record.text;
          const match = record.visible && value?.replaceAll('−', '-').match(/[-+]?\d+(?:\.\d+)?(?:e[-+]?\d+)?/i);
          return match ? Number(match[0]) : NaN;
        }
        return items.flatMap(({target, hidden, inViewport, text, number, box, fillSide, visual}) => {
          const record = read(target);
          if (hidden) return record.visible ? [target] : [];
          if (!record.visible || (inViewport && !record.fits) ||
              (text !== undefined && !record.text.includes(text))) return [target];
          if (box) {
            const other = read(box.other);
            const reference = other.rect?.[box.metric];
            const actual = record.rect[box.metric];
            const isSize = box.metric === 'width' || box.metric === 'height';
            const value = isSize ? actual / reference : actual - reference;
            const expected = isSize ? box.ratio ?? 1 : 0;
            if (!other.visible || !Number.isFinite(value) ||
                Math.abs(value - expected) > (box.tolerance ?? (isSize ? 0.01 : 1))) {
              return [`${target} (${box.metric}: ${value.toFixed(3)}, 기대 ${expected}, 기준 ${box.other})`];
            }
          }
          if (fillSide) {
            const reference = read(fillSide.relativeTo);
            const shape = record.element;
            const transform = shape.getScreenCTM?.();
            if (!reference.visible || !shape.isPointInFill || !transform) return [target];
            const center = reference.rect.left + reference.rect.width / 2;
            const inverse = transform.inverse();
            let balance = 0;
            for (let row = 0; row < 24; row++) {
              for (let col = 0; col < 24; col++) {
                const x = record.rect.left + (col + 0.5) * record.rect.width / 24;
                const y = record.rect.top + (row + 0.5) * record.rect.height / 24;
                if (shape.isPointInFill(new DOMPoint(x, y).matrixTransform(inverse))) balance += Math.sign(x - center);
              }
            }
            if (Math.sign(balance) !== (fillSide.side === 'right' ? 1 : -1)) return [`${target} (채움 방향: 기대 ${fillSide.side})`];
          }
          if (visual) {
            const other = visual.other ? read(visual.other) : null;
            const failure = target + ' (화면 근거: ' + visual.kind + ')';
            if (visual.kind === 'boundsInside') {
              const a = record.rect, b = other?.rect, slack = visual.tolerance ?? 0;
              if (!other?.visible || a.left < b.left - slack || a.right > b.right + slack ||
                  a.top < b.top - slack || a.bottom > b.bottom + slack) return [failure];
            } else if (visual.kind === 'position') {
              if (!other?.visible) return [failure];
              const points = {
                above: [record.rect.bottom, other.rect.top],
                below: [other.rect.bottom, record.rect.top],
                left: [record.rect.right, other.rect.left],
                right: [other.rect.right, record.rect.left],
              };
              const [end, start] = points[visual.side];
              if (start - end < (visual.gap ?? 0)) return [failure];
            } else if (visual.kind === 'canvasContrast') {
              const canvas = record.element;
              const ctx = canvas.getContext?.('2d');
              if (!ctx || !canvas.width || !canvas.height) return [failure];
              function brightness([x,y]) {
                const px = Math.round(x * (canvas.width - 1)), py = Math.round(y * (canvas.height - 1));
                const [r,g,b,a] = ctx.getImageData(px,py,1,1).data;
                return a ? (0.2126*r+0.7152*g+0.0722*b)/255 : NaN;
              }
              if (!(brightness(visual.brighter) - brightness(visual.darker) >= visual.min)) return [failure];
            } else {
              const images = [record.element, other?.element];
              if (!images.every(img => img instanceof HTMLImageElement && img.complete && img.naturalWidth)) return [failure];
              const canvas = document.createElement('canvas');
              canvas.width = canvas.height = 24;
              const ctx = canvas.getContext('2d', {willReadFrequently:true});
              const pixels = images.map((img, i) => {
                const [x,y,w,h] = i === 1 && visual.crop ? visual.crop : [0,0,1,1];
                ctx.clearRect(0,0,24,24);
                ctx.drawImage(img,x*img.naturalWidth,y*img.naturalHeight,w*img.naturalWidth,h*img.naturalHeight,0,0,24,24);
                return ctx.getImageData(0,0,24,24).data;
              });
              let sum = 0;
              for (let i=0;i<pixels[0].length;i++) if (i % 4 !== 3) sum += Math.abs(pixels[0][i]-pixels[1][i]);
              const distance = sum/(24*24*3*255);
              if (visual.kind === 'imageDistinct' ? distance < visual.min : distance > visual.max) return [failure];
            }
          }
          if (!number) return [];
          const actual = numberAt(record, number.attribute);
          const expected = number.other ? numberAt(read(number.other), number.otherAttribute) : number.equals;
          return Math.abs(actual - expected) <= (number.tolerance ?? 0) ? [] : [target];
        });
      }, expectations);
      if (!failures.length) return;
      if (!retry || Date.now() >= deadline) break;
      await page.waitForTimeout(40);
    } while (true);
    throw new Error(`같은 화면 상태에서 기대 조건 불충족: ${failures.join(', ')}`);
  }

  if (scene.deterministicClock) await page.clock.install();
  if (scene.firstTogether) await checkTogether(scene.first);
  else for (const expect of scene.first) await check(expect);
  if (!scene.steps.length) return;
  const firstStep = scene.steps.find((step) => step.action !== 'observe');
  if (!firstStep) throw new Error('사용자가 시작할 실제 조작을 지정해요.');
  const first = page.locator(firstStep.target);
  await first.waitFor({ ...options, state: 'visible' });
  const box = await first.boundingBox(options);
  const viewport = page.viewportSize();
  if (!inViewport(box) && scene.evidenceMode !== 'source-detail') {
    throw new Error('첫 조작이 첫 화면 안에 온전히 보이지 않음');
  }
  for (const [index, step] of scene.steps.entries()) {
    if (step.action !== 'observe') {
      const target = page.locator(step.target);
      await target.waitFor({ ...options, state: 'visible' });
      if (step.action === 'press') await target.press(step.key, options);
      if (step.action === 'click') {
        if (step.point) {
          await target.scrollIntoViewIfNeeded(options);
          const box = await target.boundingBox(options);
          if (!box) throw new Error('선택 지점을 담은 화면 요소에 접근할 수 없어요.');
          const point = viewport.width < 500 ? step.phonePoint ?? step.point : step.point;
          const x = box.x + box.width * point[0];
          const y = box.y + box.height * point[1];
          const reachesTarget = await target.evaluate((element, position) =>
            element.contains(document.elementFromPoint(position.x, position.y)), { x, y });
          if (!reachesTarget) throw new Error('지정한 선택 위치가 화면 밖이거나 다른 요소에 가려졌어요.');
          if (viewport.width < 500) await page.touchscreen.tap(x, y);
          else await page.mouse.click(x, y);
        } else if (viewport.width < 500) await target.tap(options);
        else await target.click(options);
      }
      if (step.action === 'drag') await target.dragTo(page.locator(step.to), options);
    }
    if (step.waitMs) {
      if (scene.deterministicClock) await page.clock.runFor(step.waitMs);
      else await page.waitForTimeout(step.waitMs);
    }
    try {
      if (step.together) await checkTogether(step.expect, !step.waitMs);
      else for (const expect of step.expect) await check(expect, !step.waitMs);
    } catch (error) {
      if (shot) await captureScene(page, `${shot}-step-${index + 1}-failure`);
      throw error;
    }
    if (step.holdMs) {
      const deadline = Date.now() + step.holdMs;
      do {
        await page.waitForTimeout(Math.min(100, Math.max(0, deadline - Date.now())));
        if (step.together) await checkTogether(step.expect, false);
        else for (const expect of step.expect) await check(expect, false);
      } while (Date.now() < deadline);
    }
    if (shot) await captureScene(page, `${shot}-step-${index + 1}`);
  }
}

export function readScene(file, { requireCoverage = false, requireEvidence = false, plan } = {}) {
  const scene = JSON.parse(fs.readFileSync(file, 'utf8'));
  const validNumber = number => number && typeof number === 'object' &&
    ((Number.isFinite(number.equals) && number.other === undefined) ||
      (number.equals === undefined && typeof number.other === 'string' && number.other.trim())) &&
    (number.tolerance === undefined || (Number.isFinite(number.tolerance) && number.tolerance >= 0)) &&
    [number.attribute, number.otherAttribute].every(value => value === undefined || (typeof value === 'string' && value.trim()));
  const validBox = box => box && typeof box.other === 'string' && box.other.trim() &&
    ['width', 'height', 'top', 'left', 'bottom', 'right'].includes(box.metric) &&
    (box.ratio === undefined || (['width', 'height'].includes(box.metric) &&
      Number.isFinite(box.ratio) && box.ratio > 0)) &&
    (box.tolerance === undefined || (Number.isFinite(box.tolerance) && box.tolerance >= 0));
  const fraction = n => Number.isFinite(n) && n >= 0 && n <= 1;
  const point = p => Array.isArray(p) && p.length === 2 && p.every(fraction);
  const selector = value => typeof value === 'string' && value.trim();
  const validVisual = v => v && (
    (v.kind === 'boundsInside' && selector(v.other) && (v.tolerance === undefined || (Number.isFinite(v.tolerance) && v.tolerance >= 0))) ||
    (v.kind === 'position' && selector(v.other) && ['above','below','left','right'].includes(v.side) && (v.gap === undefined || Number.isFinite(v.gap))) ||
    (v.kind === 'canvasContrast' && point(v.brighter) && point(v.darker) && fraction(v.min) && v.min > 0) ||
    (v.kind === 'imageDistinct' && selector(v.other) && fraction(v.min) && v.min > 0) ||
    (v.kind === 'imageCrop' && selector(v.other) && fraction(v.max) && Array.isArray(v.crop) && v.crop.length === 4 &&
      v.crop.every(fraction) && v.crop[2] > 0 && v.crop[3] > 0 && v.crop[0]+v.crop[2] <= 1 && v.crop[1]+v.crop[3] <= 1));
  const targets = (list, together) => Array.isArray(list) && list.length > 0 && list.every(item =>
    typeof item?.target === 'string' && item.target.trim() &&
    (item.inViewport === undefined || (item.inViewport === true && !item.hidden)) &&
    (item.hidden === undefined || item.hidden === true) &&
    (item.text === undefined || (typeof item.text === 'string' && item.text.trim() && !item.hidden)) &&
    (item.number === undefined || (!item.hidden && validNumber(item.number))) &&
    (item.box === undefined || (together === true && !item.hidden && validBox(item.box))) &&
    (item.visual === undefined || (together === true && !item.hidden && validVisual(item.visual))) &&
    (item.fillSide === undefined || (together === true && !item.hidden &&
      ['left', 'right'].includes(item.fillSide?.side) && typeof item.fillSide.relativeTo === 'string' && item.fillSide.relativeTo.trim())));
  const steps = Array.isArray(scene?.steps) && scene.steps.every(step =>
    (step?.action === 'observe' ||
      (typeof step?.target === 'string' && step.target.trim() &&
        (step.action === 'click' || (step.action === 'press' && step.key) || (step.action === 'drag' && step.to)))) &&
    (step.point === undefined || (step.action === 'click' && point(step.point))) &&
    (step.phonePoint === undefined || (step.point && point(step.phonePoint))) &&
    targets(step.expect, step.together) && (step.together === undefined || step.together === true) &&
    (step.waitMs === undefined || (step.action === 'observe' && Number.isInteger(step.waitMs) && step.waitMs > 0 && step.waitMs <= 10000)) &&
    (step.holdMs === undefined || (Number.isInteger(step.holdMs) && step.holdMs > 0 && step.holdMs <= 10000)));
  if (typeof scene?.judgment !== 'string' || !scene.judgment.trim() || !targets(scene.first, scene.firstTogether) || scene.first.every(item => item.hidden) || !steps ||
      (scene.firstTogether !== undefined && scene.firstTogether !== true) ||
      (scene.motion !== undefined && scene.motion !== false && (typeof scene.motion !== 'string' || !scene.motion.trim())) ||
      (scene.deterministicClock !== undefined && typeof scene.deterministicClock !== 'boolean') ||
      (scene.motionRange !== undefined && (scene.motion === false || typeof scene.motionRange !== 'string' || !scene.motionRange.trim()))) {
    throw new Error('judgment, first, steps와 각 조작의 expect를 작성해요.');
  }
  if (requireCoverage || requireEvidence || scene.coverage !== undefined) {
    if (!Array.isArray(scene.coverage) || !scene.coverage.length ||
      !scene.coverage.some(entry => entry?.kind === 'representative') ||
      (scene.steps.length && !scene.coverage.some(entry => entry?.kind === 'risk'))) {
      throw new Error('coverage에 대표 장면과 조작 자료의 위험 장면을 기록해요.');
    }
    for (const entry of scene.coverage) {
      const state = entry?.at === 'first' ? scene.first :
        (Number.isInteger(entry?.at) && entry.at > 0 ? scene.steps[entry.at - 1]?.expect : undefined);
      if (!['representative', 'risk'].includes(entry?.kind) || !state ||
        typeof entry.observation !== 'string' || !entry.observation.trim() ||
        !Array.isArray(entry.targets) || !entry.targets.length ||
        !entry.targets.every(target => state.some(item => item.target === target && !item.hidden))) {
        throw new Error('coverage 장면 번호와 화면 근거를 실제 first 또는 steps의 표시 기대값에 연결해요.');
      }
      if (entry.against !== undefined &&
          (entry.against === entry.at || (entry.against !== 'first' &&
            (!Number.isInteger(entry.against) || entry.against < 1 || entry.against > scene.steps.length)))) {
        throw new Error('대조 상태 against는 실제로 남아 있는 다른 단계 또는 first를 가리켜요.');
      }
      if (requireEvidence && entry.kind === 'risk' &&
          !(typeof entry.manualEvidence === 'string' && entry.manualEvidence.trim()) &&
          !entry.targets.some(target => state.some(item => item.target === target && (item.text || item.number || item.box || item.fillSide || item.visual)))) {
        throw new Error('위험 장면에 값·방향·위치·원문 기대값 또는 manualEvidence로 직접 판독할 근거를 지정해요.');
      }
      if (scene.steps.length && entry.kind === 'risk' && entry.at === 'first' &&
          !scene.coverage.some(candidate => candidate?.kind === 'representative' && candidate.at !== 'first')) {
        throw new Error('조작 자료에는 조작 후 대표 또는 위험 상태를 연결해요.');
      }
    }
  }
  if (scene.evidenceMode === 'cut-pick') {
    const picks = scene.steps.filter(step => step.point && step.expect.some(item => item.text));
    if (picks.length < 2 || new Set(picks.map(step => String(step.point))).size < 2 ||
        new Set(picks.map(step => String(step.phonePoint ?? step.point))).size < 2 ||
        new Set(picks.flatMap(step => step.expect.filter(item => item.text).map(item => item.text))).size < 2) {
      throw new Error('단면 직접 선택은 서로 다른 화면 위치와 기대 부위 이름을 두 개 이상 검증해요.');
    }
  } else if (scene.evidenceMode === 'source-detail') {
    const marks = (scene.coverage ?? []).flatMap(entry => (entry.sourceDetails ?? []).map(detail => ({ entry, detail })));
    if (marks.length < 2 || new Set(marks.map(({detail}) => detail?.id)).size !== marks.length ||
        new Set(marks.map(({detail}) => detail?.target)).size !== marks.length ||
        marks.some(({entry, detail}) => !entry.manualEvidence || typeof detail?.id !== 'string' ||
          !/^[\w-]+$/.test(detail.id) || !entry.targets.includes(detail.target))) {
      throw new Error('원본 세부 비교는 구역마다 고유 id와 화면 근거를 연결하고 직접 판독해요.');
    }
  } else if (scene.evidenceMode !== undefined) {
    throw new Error('evidenceMode는 cut-pick 또는 source-detail이에요.');
  }
  if (plan !== undefined) verifyObservationPlan(scene, plan);
  return scene;
}

function verifyObservationPlan(scene, plan) {
  const text = s => typeof s === 'string' && s.trim();
  const stages = [{ id: scene.firstState, expect: scene.first }, ...scene.steps.map(s => ({ ...s, id: s.state }))];
  const ids = stages.map(s => s.id).filter(x => x !== undefined);
  if (ids.some(x => !text(x)) || new Set(ids).size !== ids.length) throw new Error('장면의 state 이름은 중복될 수 없어요.');
  if (!Array.isArray(plan?.observations) || !plan.observations.length ||
      !plan.observations.some(o => o?.risk === true)) throw new Error('관찰 계획에 판단 근거와 위험 관찰을 지정해요.');
  for (const item of plan.observations) {
    if (!text(item?.relation) || !Array.isArray(item.states) || !item.states.length ||
        item.states.some(id => !text(id)) || new Set(item.states).size !== item.states.length) {
      throw new Error('관찰 계획에 관계와 서로 구별되는 상태 이름을 적어요.');
    }
    const selected = item.states.map(id => stages.findIndex(s => s.id === id));
    if (selected.some(i => i < 0) || selected.some((i, j) => j && i <= selected[j - 1])) {
      throw new Error('계획의 상태가 없거나 순서가 달라요: ' + item.states.join(', '));
    }
    if (item.risk && !scene.coverage?.some(c => c.kind === 'risk' &&
        selected.includes(c.at === 'first' ? 0 : c.at))) {
      throw new Error('계획에 기록한 위험 관찰을 coverage에 연결해요.');
    }
    for (const check of item.checks ?? []) {
      const { target, field, values } = check;
      if (!text(target) || !['action','text','number'].includes(field) || !Array.isArray(values) ||
          values.length !== selected.length || values.some(x => field === 'number' ? !Number.isFinite(x) : !text(x))) {
        throw new Error('관찰 계획의 checks에는 상태마다 검사할 조작·화면 기대값을 적어요.');
      }
      for (const [j,i] of selected.entries()) {
        const stage = stages[i];
        const matches = field === 'action'
          ? stage.action === values[j] && stage.target === target
          : stage.expect.some(e => e.target === target && (field === 'number' ? e.number?.equals : e.text) === values[j]);
        if (!matches) throw new Error('계획한 조작 또는 화면값이 빠졌거나 달라요: ' + item.states[j] + ' ' + target);
      }
    }
  }
}

/**
 * 페디 학생 화면처럼 돌려 본다: 허용 목록 밖 요청 막기, 저장소 접근은 오류(다른 출처 틀), 1280×720, 1280×800, 390×844.
 */
async function startBrowser(options) {
  const moduleId = process.env.PLAYWRIGHT_MODULE || 'playwright';
  let chromium;
  try {
    ({ chromium } = await import(moduleId));
  } catch (error) {
    const missing = error.code === 'ERR_MODULE_NOT_FOUND' || error.code === 'MODULE_NOT_FOUND';
    return { skipped: {
      id: 'SIM-BROWSER-MODULE',
      message: missing ? 'Playwright 모듈 또는 의존성을 찾지 못했어요.' : `Playwright를 불러오지 못했어요. ${error.message.split('\n')[0]}`
    } };
  }
  try {
    return { browser: await chromium.launch(options) };
  } catch (error) {
    const detail = error.message;
    if (/executable doesn.t exist|ENOENT/i.test(detail)) {
      return { skipped: { id: 'SIM-BROWSER-BINARY', message: 'Chromium 실행 파일을 찾지 못했어요.' } };
    }
    if (/permission denied|operation not permitted|EACCES|sandbox.*denied|bootstrap_check_in.*(?:denied|not permitted)/i.test(detail)) {
      return { skipped: { id: 'SIM-BROWSER-PERMISSION', message: 'Chromium 실행 또는 프로세스 연결 권한이 거부됐어요.' } };
    }
    return { skipped: { id: 'SIM-BROWSER-LAUNCH', message: `Chromium 시작에 실패했어요. ${detail.split('\n')[0]}` } };
  }
}

async function renderFindings(file, shotsDir, scene) {
  const { browser, skipped } = await startBrowser({ headless: true });
  if (skipped) return { skipped };
  const findings = [];
  try {
    for (const vp of [{ width: 1280, height: 720, name: '1280×720', shot: '1280x720' }, { width: 1280, height: 800, name: '1280×800' }, { width: 390, height: 844, name: '폰 390' }]) {
      const page = await browser.newPage({ viewport: { width: vp.width, height: vp.height }, hasTouch: Boolean(scene && vp.width < 500) });
      const errors = [], consoleErrors = [], blocked = [];
      page.on('pageerror', (e) => errors.push(e.message));
      page.on('console', (m) => { if (m.type() === 'error') consoleErrors.push(m.text()); });
      await page.route('**/*', (route) => {
        const u = route.request().url();
        if (u.startsWith('file:') || u.startsWith('data:') || u.startsWith('blob:') || allowed(u)) return route.continue();
        blocked.push(u); return route.abort();
      });
      await page.addInitScript(() => {
        const deny = () => { throw new DOMException('sandboxed', 'SecurityError'); };
        Object.defineProperty(window, 'localStorage', { get: deny });
        Object.defineProperty(window, 'sessionStorage', { get: deny });
      });
      try {
        await page.goto(pathToFileURL(file).href, { waitUntil: 'load', timeout: 30000 });
      } catch (error) {
        findings.push({ level: 'blocker', id: 'SIM-BROWSER-LOAD', message: `[${vp.name}] HTML을 열지 못했어요. ${error.message.split('\n')[0]}` });
        await page.close();
        continue;
      }
      await page.waitForTimeout(800);
      const first = await page.evaluate(() => {
        const vis = (el) => { const r = el.getBoundingClientRect(), cs = getComputedStyle(el); return r.width > 0 && r.height > 0 && cs.display !== 'none' && cs.visibility !== 'hidden'; };
        return { controls: [...document.querySelectorAll('button, input, select, textarea')].filter(vis).length, text: document.body.innerText };
      });
      if (first.controls > 6) findings.push({ level: 'warning', id: 'SIM-MANY', message: `[${vp.name}] 처음 화면에 조작 요소가 ${first.controls}개예요. 독립 설정과 같은 행동을 하는 반복 대상을 구분하고, 실제 화면에서 조작을 찾기 쉬운지 확인해요.` });
      for (const w of wordingFindings(first.text)) findings.push({ level: 'warning', id: w.id, message: `[${vp.name}] ${w.message}` });
      if (shotsDir) { fs.mkdirSync(shotsDir, { recursive: true }); await captureScene(page, `${shotsDir}/${vp.shot ?? vp.width}-1-first`); }
      if (scene) {
        try {
          if (first.controls && !scene.steps.length) throw new Error('첫 화면에 조작 요소가 있어요. 대표 조작과 결과를 steps에 적어요.');
          await verifyScene(page, scene, shotsDir && `${shotsDir}/${vp.shot ?? vp.width}`);
        }
        catch (error) { findings.push({ level: 'blocker', id: 'SIM-SCENE', message: `[${vp.name}] ${error.message.split('\n')[0]}` }); }
      } else {
        // 조작 하나씩 움직여 본다(range 는 끝값, select 는 다음 값, checkbox 는 뒤집기).
        await page.evaluate(() => {
          document.querySelectorAll('input[type=range]').forEach((el) => { el.value = el.max || '100'; el.dispatchEvent(new Event('input', { bubbles: true })); el.dispatchEvent(new Event('change', { bubbles: true })); });
          document.querySelectorAll('select').forEach((el) => { if (el.options.length > 1) { el.selectedIndex = (el.selectedIndex + 1) % el.options.length; el.dispatchEvent(new Event('change', { bubbles: true })); } });
          document.querySelectorAll('input[type=checkbox]').forEach((el) => el.click());
        });
      }
      await page.waitForTimeout(500);
      if (shotsDir) await captureScene(page, `${shotsDir}/${vp.shot ?? vp.width}-2-after`);
      const lay = await page.evaluate(() => {
        const W = window.innerWidth;
        const overflowX = document.documentElement.scrollWidth > W + 1;
        const cut = [];
        document.querySelectorAll('input, select, button, textarea').forEach((el) => {
          const r = el.getBoundingClientRect(); const cs = getComputedStyle(el);
          if (!r.width || cs.display === 'none' || cs.visibility === 'hidden') return;
          if (r.right > W + 1 || r.left < -1) cut.push(el.getAttribute('aria-label') || el.textContent?.trim() || el.id || el.tagName.toLowerCase());
        });
        const small = [];
        const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
        while (walker.nextNode()) {
          const el = walker.currentNode.parentElement; const t = walker.currentNode.textContent.trim();
          if (!t || !el) continue;
          const cs = getComputedStyle(el); if (cs.display === 'none' || cs.visibility === 'hidden' || !el.getClientRects().length) continue;
          if (parseFloat(cs.fontSize) < 10) small.push(t.slice(0, 20));
        }
        // SVG 글자는 viewBox 가 줄면 같이 작아진다: 그려진 높이로 잰다(글자 높이 ≈ 글꼴 크기 × 0.7)
        document.querySelectorAll('svg text').forEach((t) => { const h = t.getBoundingClientRect().height; if (h > 0 && h < 10 * 0.95 && t.textContent.trim()) small.push(`SVG ${t.textContent.trim().slice(0, 16)}`); });
        // 그려졌는지: 무대 안 캔버스·SVG 크기
        const drawn = [...document.querySelectorAll('canvas, svg, img, video')].some((el) => { const r = el.getBoundingClientRect(); return r.width > 50 && r.height > 50; });
        // 바탕색: html·body 모두 투명이면 어두운 화면(페디 다크, 브라우저 다크)에서 짙은 글이 안 보인다
        const clear = (el) => { const c = getComputedStyle(el).backgroundColor; return c === 'transparent' || /rgba\(.*,\s*0\)$/.test(c); };
        const noBg = clear(document.documentElement) && clear(document.body);
        return { overflowX, cut: [...new Set(cut)].slice(0, 5), small: small.slice(0, 5), drawn, noBg };
      });
      for (const e of errors.slice(0, 3)) findings.push({ level: 'blocker', id: 'SIM-RUN', message: `[${vp.name}] 실행 오류: ${e.slice(0, 160)}` });
      for (const e of consoleErrors.slice(0, 3)) findings.push({ level: 'warning', id: 'SIM-RUN', message: `[${vp.name}] 콘솔 오류: ${e.slice(0, 160)}` });
      for (const u of [...new Set(blocked)].slice(0, 3)) findings.push({ level: 'blocker', id: 'SIM-NET', message: `[${vp.name}] 막힌 요청: ${u.slice(0, 100)}` });
      if (lay.overflowX) findings.push({ level: 'warning', id: 'SIM-LAY', message: `[${vp.name}] 화면이 가로로 넘쳐요(학생이 옆으로 밀어야 보여요).` });
      for (const c of lay.cut) findings.push({ level: 'warning', id: 'SIM-LAY', message: `[${vp.name}] 조작 요소 「${c}」이 화면 밖으로 잘려요.` });
      if (vp.width < 500 && lay.small.length) findings.push({ level: 'warning', id: 'SIM-LAY', message: `[${vp.name}] 10px 보다 작은 글 ${lay.small.length}곳: ${lay.small.map((t) => `「${t}」`).join(' ')}` });
      if (vp.width > 500 && lay.noBg) findings.push({ level: 'warning', id: 'SIM-BG', message: '페이지 바탕색이 없어요(html·body 투명). 어두운 화면에서 글이 안 보여요. body 에 바탕색을 줘요.' });
      if (!lay.drawn && !first.text.trim()) findings.push({ level: 'warning', id: 'SIM-BLANK', message: `[${vp.name}] 읽을 글이나 충분한 크기의 그림을 찾지 못했어요.` });
      await page.close();
    }
    return { findings };
  } finally {
    await browser.close();
  }
}

// 재생을 눌러 움직임을 본다: 시계(performance.now·requestAnimationFrame)를 직접 넘겨 느린 컴퓨터에서도 고르게 찍는다
async function motionFindings(file, shotsDir, { seconds = 8, fps = 30, every = 0.5, trigger, motionRange = 'input[type=range]' } = {}) {
  const { browser, skipped } = await startBrowser({ headless: true, args: ['--enable-unsafe-swiftshader', '--use-gl=angle', '--use-angle=swiftshader', '--ignore-gpu-blocklist'] });
  if (skipped) return { skipped };
  const findings = [];
  try {
    const page = await browser.newPage({ viewport: { width: 1280, height: 800 } });
    await page.route('**/*', (route) => { const u = route.request().url(); return (u.startsWith('file:') || u.startsWith('data:') || u.startsWith('blob:') || allowed(u)) ? route.continue() : route.abort(); });
    await page.addInitScript(() => {
      const realNow = performance.now.bind(performance), realRaf = window.requestAnimationFrame.bind(window);
      let manual = false, t = 0, q = [];
      performance.now = () => (manual ? t : realNow());
      window.requestAnimationFrame = (cb) => { if (manual) { q.push(cb); return q.length; } return realRaf(cb); };
      window.__motionStart = () => { manual = true; t = realNow(); };
      window.__motionTick = (ms) => { t += ms; const cbs = q; q = []; cbs.forEach((cb) => { try { cb(t); } catch (e) { console.error(e); } }); };
    });
    try {
      await page.goto(pathToFileURL(file).href, { waitUntil: 'load', timeout: 30000 });
    } catch (error) {
      return { skipped: { id: 'SIM-BROWSER-LOAD', message: `재생 캡처에서 HTML을 열지 못했어요. ${error.message.split('\n')[0]}` } };
    }
    await page.waitForTimeout(6000);   // 3D 모형처럼 늦게 오는 것을 기다림
    const found = trigger ? await (async () => {
      await page.evaluate(() => { window.__motionStart(); window.__motionTick(16); });
      await page.locator(trigger).click({ timeout: 2500 });
      return true;
    })().catch(() => false) : await page.evaluate(() => {
      const b = [...document.querySelectorAll('button')].find((x) => /재생|play|▶|시작/i.test(x.textContent || x.getAttribute('aria-label') || ''));
      if (!b) return false;
      window.__motionStart(); window.__motionTick(16); b.click(); return true;
    });
    if (!found && trigger) return { findings: [{ level: 'blocker', id: 'SIM-SCENE', message: `움직임 시작 조작 「${trigger}」을 실행할 수 없어요.` }] };
    if (!found) return { findings, note: '재생 단추가 없어 움직임은 찍지 않음' };
    const readT = () => motionRange ? page.evaluate(selector => {
      const input = document.querySelector(selector);
      return input?.matches('input[type=range]')
        ? (Number(input.value) - Number(input.min || 0)) / ((Number(input.max || 100) - Number(input.min || 0)) || 1)
        : null;
    }, motionRange) : null;
    if (motionRange && trigger && (await readT()) === null && motionRange !== 'input[type=range]') {
      return { findings: [{ level: 'blocker', id: 'SIM-SCENE', message: `시간 막대 「${motionRange}」를 찾지 못했어요.` }] };
    }
    const speeds = [];
    let prev = await readT();
    const n = Math.round(seconds * fps), shotEvery = Math.max(1, Math.round(every * fps));
    for (let i = 1; i <= n; i++) {
      await page.evaluate((ms) => window.__motionTick(ms), 1000 / fps);
      const cur = await readT();
      if (cur != null && prev != null) { let d = cur - prev; if (d < -0.5) d += 1; speeds.push(d); }
      prev = cur;
      if (shotsDir && i % shotEvery === 0) await page.screenshot({ path: `${shotsDir}/motion-${String(i / shotEvery).padStart(2, '0')}.png` });
    }
    // 한 장면 사이에 빠르기가 3배 넘게 바뀌면 툭 끊겨 보인다(서서히 바꾸면 장면마다 조금씩)
    let jumps = 0;
    for (let i = 1; i < speeds.length; i++) {
      const a = speeds[i - 1], b = speeds[i];
      if (a > 1e-4 && b > 1e-4 && Math.max(a, b) / Math.min(a, b) > 3) jumps++;
    }
    if (jumps) findings.push({ level: 'warning', id: 'SIM-SPEED-JUMP', message: `재생 중 빠르기가 한 장면 사이에 3배 넘게 바뀌는 곳이 ${jumps}번 있어요. 느린 구간은 앞뒤로 서서히 바꿔요(빠르기를 코사인으로 1 → 0.25 → 1).` });
    const still = speeds.length > 10 && speeds.every((d) => Math.abs(d) < 1e-6);
    if (still) findings.push({ level: 'warning', id: 'SIM-SPEED-JUMP', message: '재생을 눌렀는데 시간 막대가 움직이지 않아요.' });
    return { findings, frames: Math.floor(n / shotEvery) };
  } finally { await browser.close(); }
}

async function main() {
  const file = process.argv[2];
  if (!file) { console.error('Usage: node scripts/check_sim.mjs <sim.html> [--render] [--shots <폴더>] [--scene <설계 검증 JSON>] [--require-evidence]'); process.exit(2); }
  const si = process.argv.indexOf('--shots');
  const shotsRoot = si > 0 ? process.argv[si + 1] : null;
  const html = fs.readFileSync(file, 'utf8');
  const findings = staticSimFindings(html);
  const sceneIndex = process.argv.indexOf('--scene');
  const requireEvidence = process.argv.includes('--require-evidence');
  const requireCoverage = requireEvidence || process.argv.includes('--require-coverage');
  if (requireEvidence && (!shotsRoot || shotsRoot.startsWith('--'))) {
    console.error('--require-evidence에는 --shots 검토폴더가 필요해요.');
    process.exit(2);
  }
  if (requireCoverage && sceneIndex === -1) findings.push({ level: 'blocker', id: 'SIM-COVERAGE', message: '--require-coverage에는 --scene 검증 JSON이 필요해요.' });
  let scene, plan;
  const planIndex = process.argv.indexOf('--plan');
  if (planIndex !== -1 && sceneIndex === -1) throw new Error('--plan에는 --scene이 필요해요.');
  if (sceneIndex !== -1) {
    try {
      if (!process.argv.includes('--render')) throw new Error('--scene은 --render와 함께 사용해요.');
      if (planIndex !== -1) plan = JSON.parse(fs.readFileSync(process.argv[planIndex + 1], 'utf8'));
      scene = readScene(process.argv[sceneIndex + 1], { requireCoverage, requireEvidence, plan });
    } catch (error) {
      findings.push({ level: 'blocker', id: 'SIM-SCENE', message: error.message });
    }
  }
  const requiredMode = html.match(/<!--\s*핵심 근거:\s*(cut-pick|source-detail)\s*-->/)?.[1];
  if (requiredMode && (!requireEvidence || scene?.evidenceMode !== requiredMode)) {
    findings.push({ level: 'blocker', id: 'SIM-EVIDENCE-MODE',
      message: `핵심 근거 ${requiredMode}에는 같은 evidenceMode의 시나리오와 --require-evidence 화면 검수가 필요해요.` });
  }
  const input = JSON.stringify({ html, scene, plan, questions: LOOK_QUESTIONS, ...(requireEvidence ? { requireEvidence } : {}) });
  const revision = createHash('sha256').update(input).digest('hex');
  const shotsDir = shotsRoot && path.join(shotsRoot, revision);
  let automated;
  let visualReview;
  if (process.argv.includes('--render')) {
    if (shotsDir) {
      fs.mkdirSync(shotsDir, { recursive: true });
      fs.writeFileSync(path.join(shotsDir, 'inputs.json'), input);
    }
    if (scene && !scene.coverage) findings.push({ level: 'warning', id: 'SIM-COVERAGE', message: '이전 형식 시나리오예요. 대표·위험 상태 연결은 확인하지 않았어요.' });
    const r = await renderFindings(file, shotsDir, scene);
    const rendered = !r.skipped && !r.findings.some(f => f.id === 'SIM-BROWSER-LOAD');
    if (shotsDir && rendered) console.log(`화면을 찍어 ${shotsDir} 에 두었어요(1280×720·1280×800·390×844, 처음·조작 뒤). 열어 보고 학생 눈으로 고쳐요.`);
    if (r.skipped) findings.push({ level: 'blocker', ...r.skipped });
    else findings.push(...r.findings);
    if (rendered && scene?.motion !== false) {
      const m = await motionFindings(file, shotsDir, { trigger: scene?.motion, motionRange: scene?.motionRange ?? (requireEvidence ? null : undefined) });
      if (m.skipped) findings.push({ level: 'blocker', ...m.skipped });
      if (m.note) console.log(m.note); else if (m.frames && shotsDir) console.log(`재생해서 0.5초마다 ${m.frames}장을 ${shotsDir}/motion-NN.png 로 찍었어요. 순서대로 열어 움직임을 봐요.`);
      if (m.findings) findings.push(...m.findings);
    }
    automated = !rendered ? '미검증' : findings.some(f => f.level === 'blocker') ? '실패' : '통과';
    if (shotsDir && rendered) {
      const gate = lookGate(shotsDir, input, { requireEvidence, scene });
      visualReview = gate ? '미완료' : '기록 완료';
      if (gate) findings.push(gate);
    }
    console.log(`자동 실행 검사: ${automated} · 화면 검토: ${visualReview ?? '미검증'} · 수업 사용 적합: 별도 직접 판정`);
    if (shotsDir) {
      const htmlHash = createHash('sha256').update(html).digest('hex');
      const sceneHash = scene && createHash('sha256').update(JSON.stringify(scene)).digest('hex');
      const resultPath = path.join(shotsDir, 'result.json');
      const result = JSON.stringify({
        automated, visualReview, htmlHash, sceneHash,
        learningEvidence: scene?.coverage?.map(entry => {
          const items = (entry.at === 'first' ? scene.first : scene.steps[entry.at - 1].expect)
            .filter(item => entry.targets.includes(item.target));
          return { at: entry.at, against: entry.against, targets: items, manualEvidence: entry.manualEvidence };
        }),
        originalTask: requireEvidence && visualReview === '기록 완료' ? '직접 판정 기록 있음' : '확인되지 않음',
        classroomSuitability: '별도 직접 판정',
        findings,
      }, null, 2);
      if (fs.existsSync(resultPath)) {
        const previous = fs.readFileSync(resultPath, 'utf8');
        if (previous !== result) {
          const hash = createHash('sha256').update(previous).digest('hex');
          fs.writeFileSync(path.join(shotsDir, `result-previous-${hash}.json`), previous);
        }
      }
      fs.writeFileSync(resultPath, result);
    }
  }
  // 같은 문구 지적은 한 번만(글 검사와 브라우저 검사에서 겹침)
  const uniq = new Set();
  for (let i = findings.length - 1; i >= 0; i--) {
    const x = findings[i]; if (!x.id.startsWith('TXT-')) continue;
    const key = x.id + x.message.replace(/^\[[^\]]+\]\s*/, '');
    if (uniq.has(key)) findings.splice(i, 1); else uniq.add(key);
  }
  const blockers = findings.filter((x) => x.level === 'blocker');
  console.log(`꼭 고칠 것 ${blockers.length}, 살펴볼 것 ${findings.length - blockers.length}`);
  for (const x of findings) console.log(`${x.level === 'blocker' ? '[꼭]' : '[경고]'} ${x.id}: ${x.message}`);
  process.exit(blockers.length ? 1 : 0);
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) main();
