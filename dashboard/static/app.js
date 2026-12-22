'use strict';
// 화면에 넣는 글은 전부 텍스트 노드로 넣는다 (요약·goal·커밋 제목은 에이전트가 쓴 글이라 믿지 않는다).
const $ = id => document.getElementById(id);
const SVG = 'http://www.w3.org/2000/svg';

function make(el, attrs, kids) {
  for (const [k, v] of Object.entries(attrs || {})) {
    if (v === null || v === undefined || v === false) continue;
    if (k === 'class') el.setAttribute('class', v);
    else if (k.startsWith('on')) el.addEventListener(k.slice(2), v);
    else el.setAttribute(k, v === true ? '' : v);
  }
  for (const k of kids.flat(3)) if (k !== null && k !== undefined && k !== false) el.append(k.nodeType ? k : String(k));
  return el;
}
const h = (tag, attrs, ...kids) => make(document.createElement(tag), attrs, kids);
const s = (tag, attrs, ...kids) => make(document.createElementNS(SVG, tag), attrs, kids);
const fill = (el, ...kids) => { el.replaceChildren(...kids.flat(3).filter(k => k)); return el; };

const RUN = { running: '실행 중', approval: '승인 대기', waiting: '대기', stuck: '막힘', idle: '한가함' };
const STATUS = { open: '열림', claimed: '배정됨', running: '실행 중', waiting: '하위 요청 대기', needs_approval: '승인 대기',
  done: '완료', blocked: '막힘', failed: '실패', cancelled: '취소', unhandled: '담당 없음' };
const DEV = { '실사용': 'd-used', '개발 중': 'd-dev', '미개발': 'd-none' };
const EXTRA = { user: '사용자', codex: 'Codex', main: '메인', hub: '게시판', direct: '직접 작업(대화 세션)' };
const SPOKES = ['user', 'main', 'requirements', 'parts', 'mech', 'sch', 'pcb', 'bom', 'fw', 'codex'];
const CHILD = { 'sch-verify': 'sch', 'pcb-verify': 'pcb' };  // 한 에이전트 전용인 에이전트는 그 아래에 단다
// 시스템 색 순서 (초록·파랑·주황·보라·분홍·청록·남색·갈색이 앞 8개: git 가지 색으로 쓴다)
const COLORS = ['#30D158', '#0A84FF', '#FF9F0A', '#BF5AF2', '#FF375F', '#40C8E0', '#5E5CE6', '#AC8E68', '#FFD60A', '#63E6E2', '#8E8E93'];
const LIVE = ['open', 'claimed', 'running', 'waiting', 'needs_approval'];
const REDUCED = matchMedia('(prefers-reduced-motion: reduce)').matches;
const NARROW = matchMedia('(max-width: 599px)');  // 휴대폰·접은 폴드. style.css의 좁은 화면 기준과 같은 값
NARROW.addEventListener('change', () => S.state && renderFlow());  // 폴드를 펴고 접을 때 그림 배치를 바꾼다

const S = { project: null, state: null, raw: {}, agent: null, task: null, branch: '', paused: false };

const at = t => t ? String(t).slice(5, 16).replace('T', ' ') : '';
const usd = n => '$' + Number(n || 0).toFixed(2);
const sum = a => a.reduce((x, y) => x + y, 0);
const tok = n => n >= 1e9 ? (n / 1e9).toFixed(2) + 'B' : n >= 1e6 ? (n / 1e6).toFixed(1) + 'M' : n >= 1e3 ? (n / 1e3).toFixed(0) + 'K' : String(n);
const badge = (cls, text) => h('span', { class: 'badge ' + cls }, text);
const alias = k => ({ 'sch-pcb': 'sch' })[k] || k;  // 옛 이름
const nameOf = k => (S.state && (S.state.agents.find(a => a.key === k) || {}).name) || EXTRA[k] || k;

async function api(path) {
  const r = await fetch(path, { credentials: 'same-origin' });
  if (r.status === 401) { location.href = '/login'; throw new Error('login'); }
  if (r.status === 429) { location.href = '/login?e=3'; throw new Error('busy'); }  // 동시에 보는 IP 수 초과
  if (!r.ok) throw new Error(path + ' ' + r.status);
  return r.text();
}
// 내용이 그대로면 다시 그리지 않는다 (스크롤·포커스·애니메이션 유지).
async function load(key, path) {
  const text = await api(path);
  if (S.raw[key] === text) return null;
  S.raw[key] = text;
  return JSON.parse(text);
}

const tokLine = t => `입력 ${tok(t[0])} · 출력 ${tok(t[1])} · 캐시 쓰기 ${tok(t[2])} · 캐시 읽기 ${tok(t[3])}`;

/* ── 에이전트 표 ─────────────────────────────────── */
function pickAgent(k, task) {
  S.agent = k; S.task = task || null;
  renderAgents(); renderFlow(); renderWork();
  $('work').scrollIntoView({ block: NARROW.matches ? 'start' : 'nearest' });
}

/* ── 감시(watch) 진행 표시: 값은 status.json 그대로, 계산은 watch.py가 한다 ─ */
const DELAY = { stage_over: '단계 지연', request_over: '요청 지연', silent: '무응답' };
const num = v => typeof v === 'number' && isFinite(v);
const mins = sec => Math.max(1, Math.round(sec / 60));
const watchOn = () => S.state && S.state.watch && !S.state.watch.stale;

function progressLine(p) {
  if (!p || !watchOn()) return null;
  const d = (Array.isArray(p.delayed) ? p.delayed : []).map(x => DELAY[x] || String(x));
  return h('span', { class: 'prog' },
    p.req_id ? h('span', { class: 'mono small' }, String(p.req_id)) : null,  // 옆 목표 글과 다른 요청일 수 있다
    h('span', { class: 'pname' }, `${p.stage_name || '단계 보고 없음'}${num(p.stage_no) && num(p.stage_total) && p.stage_total ? ` ${p.stage_no}/${p.stage_total}` : ''}`),
    num(p.pct) ? h('span', { class: 'bar', role: 'progressbar', 'aria-valuemin': 0, 'aria-valuemax': 100, 'aria-valuenow': p.pct, 'aria-label': '진행률' },
      h('span', { style: `width:${Math.max(0, Math.min(100, p.pct))}%` })) : null,
    num(p.pct) ? h('span', { class: 'mono small' }, p.pct + '%') : null,
    h('span', { class: 'muted small' }, num(p.eta) ? `남은 약 ${mins(p.eta)}분` : '예상 없음'),
    d.length ? badge('s-stuck', d.join(' · ')) : null);
}

function renderWatch() {
  const w = S.state.watch || { stale: true };
  const progs = watchOn() && Array.isArray(w.programs) ? w.programs : [];
  fill($('watch'),
    w.stale ? badge('s-idle', '감시 꺼짐') : null,
    !w.stale && w.watch_off ? badge('s-approval', 'watch 에이전트 꺼짐') : null,
    !w.stale && w.runner_off ? badge('s-approval', '실행기 꺼짐') : null,
    progs.map(g => h('span', { class: 'mono small prog-ext' }, !g.alive ? badge('s-stuck', '비정상 종료') : null,
      `${g.program} · ${num(g.elapsed) ? mins(g.elapsed) + '분' : '-'} · ${g.note || '보고 없음'}`)));
}

// 줄마다 이름·개발·동작, 그 아래에 작업 요약(진행 중이면 그 작업, 아니면 가장 최근 결과).
function renderAgents() {
  const live = k => S.state.requests.find(r => r.owner === k && LIVE.includes(r.status));  // 요청은 최신순
  fill($('agents'), S.state.agents.map(a => {
    const w = live(a.key);
    return h('button', { class: 'arow', 'aria-pressed': String(a.key === S.agent), onclick: () => pickAgent(a.key, w ? w.id : a.last_id) },
      h('span', { class: 'nm' }, a.name), badge(DEV[a.dev], a.dev), a.dev === '미개발' ? h('span') : badge('s-' + a.run, RUN[a.run]),
      h('span', { class: 'txt' }, w ? '진행 중 · ' + w.goal : a.summary || (a.dev === '미개발' ? '아직 만들지 않은 에이전트입니다.' : '아직 결과가 없습니다.')),
      progressLine(a.progress));
  }));
}

/* ── 에이전트 작업: 왼쪽 목록, 오른쪽 상세 ─────────── */
function renderWork() {
  const a = S.state.agents.find(x => x.key === S.agent);
  $('h-work').textContent = a ? `${a.name} 작업` : '에이전트 작업';
  if (!a) { S.raw.task = null; fill($('task')); return fill($('tasks'), h('p', { class: 'muted' }, '위 표나 흐름 그림에서 에이전트를 누르면 작업 목록이 나옵니다.')); }
  const items = [...S.state.requests.filter(r => r.owner === a.key),
    ...S.state.solo.filter(x => x.agent === a.key).map(x => ({ id: x.id, updated: x.created, status: x.status, goal: x.summary }))]
    .sort((p, q) => String(q.updated).localeCompare(String(p.updated)));
  if (!items.some(r => r.id === S.task)) S.task = items.length ? items[0].id : null;
  fill($('tasks'), items.length ? items.map(r => h('button', { class: 'row trow', 'aria-pressed': String(r.id === S.task), onclick: () => { S.task = r.id; renderWork(); if (NARROW.matches) $('task').scrollIntoView({ block: 'start' }); } },
    h('span', { class: 'mono' }, at(r.updated)), badge('s-' + r.status, STATUS[r.status] || r.status), h('span', { class: 'txt' }, r.goal || r.summary || r.id)))
    : h('p', { class: 'muted' }, '작업이 없습니다.'));
  renderTask().catch(console.error);
}

// 글을 줄바꿈과 문장 끝("다.")에서 문단으로 나눈다.
const paras = t => String(t || '').split(/\n+|(?<=다\.)\s+/).map(x => x.trim()).filter(Boolean).map(x => h('p', null, x));

// 실행 중인 요청의 단계별 소요: 이번 | 평소(중앙값). 감시가 꺼졌으면 안 보인다.
function stageTable(id) {
  const rows = watchOn() && S.state.watch.stage_table ? S.state.watch.stage_table[id] : null;
  if (!Array.isArray(rows) || !rows.length) return null;
  const t = v => num(v) ? mins(v) + '분' : '-';
  return [h('h3', null, '단계별 시간'), h('table', { class: 't' },
    h('tr', null, h('th', null, '단계'), h('th', null, '이번'), h('th', null, '평소(중앙값)')),
    rows.filter(r => r && typeof r === 'object').map(r => h('tr', null, h('td', null, r.name || r.stage), h('td', null, num(r.secs) && r.secs > 0 ? t(r.secs) : '-'), h('td', null, t(r.median)))))];
}

async function renderTask() {
  const id = S.task, box = $('task');
  if (!id) { S.raw.task = null; return fill(box, h('p', { class: 'muted' }, '작업이 없습니다.')); }
  let text;
  try { text = await api(`/api/request?project=${encodeURIComponent(S.project)}&id=${encodeURIComponent(id)}`); }
  catch (e) { return fill(box, h('p', { class: 'fail' }, '불러오지 못했습니다.')); }
  const key = id + text + JSON.stringify(watchOn() ? S.state.watch.stage_table[id] || null : null);  // 단계표도 바뀌면 다시 그린다
  if (id !== S.task || S.raw.task === key) return;  // 그사이 다른 작업을 골랐거나 내용이 그대로
  S.raw.task = key;
  const d = JSON.parse(text), r = d.request, last = d.results[d.results.length - 1];
  const cost = sum(d.events.map(e => typeof e.cost_usd === 'number' ? e.cost_usd : 0));
  // 사용자가 게시판에 남긴 답·수정 요청. 재시도의 뒷글은 직전 실패 보고라 뺀다.
  const fb = d.events.filter(e => e.agent === 'user' && e.from_status).map(e => {
    const m = String(e.detail || '').match(/^사용자 (답|수정 요청|재시도):\s*([\s\S]*)$/);
    return { at: e.at, kind: m ? m[1] : (e.detail || STATUS[e.to_status] || ''), body: m && m[1] !== '재시도' ? m[2] : '' };
  });
  const ask = r && r.status === 'needs_approval' && r.card && typeof r.card.question === 'string' ? r.card.question : '';
  const checks = last && Array.isArray(last.checks) ? last.checks : [];
  const arts = (last && Array.isArray(last.artifacts) ? last.artifacts : []).map((x, n) => ({ ...x, n })).filter(x => x.path)
    .sort((p, q) => !!q.view - !!p.view);  // 볼 수 있는 것 먼저
  const n = v => checks.filter(c => c.result === v).length;
  const card = x => {
    const kids = [h('strong', null, String(x.path).split(/[\\/]/).pop()), h('span', { class: 'muted small' }, (x.type || '파일') + (x.view ? ' · 누르면 보기' : ' · 미리보기 없음')),
      x.summary ? h('span', { class: 'txt' }, x.summary) : null];
    return x.view ? h('button', { class: 'art', title: x.path, onclick: () => openArt(id, x) }, kids) : h('div', { class: 'art off', title: x.path }, kids);
  };
  fill(box,
    h('h3', null, `최종 결과물 ${arts.length}개`),
    arts.length ? h('div', { class: 'arts' }, arts.map(card)) : h('p', { class: 'muted' }, '결과물이 없습니다.'),
    h('h3', null, '작업명'),
    paras(r ? r.goal : id),
    h('p', { class: 'muted mono small' }, r ? `${id} · ${r.topic || ''} · 올린 쪽 ${nameOf(alias(r.from))} · ${at(r.created)} · 실행 ${r.runs || 0}회 · ${usd(cost)}` : id),
    h('h3', null, '나의 피드백'),
    fb.length ? fb.map(f => h('div', { class: 'fb' }, h('p', { class: 'muted mono small' }, `${at(f.at)} · ${f.kind}`), paras(f.body))) : h('p', { class: 'muted' }, '남긴 피드백이 없습니다.'),
    ask ? h('div', { class: 'fb wait' }, h('p', { class: 'muted small' }, '답을 기다리는 질문'), paras(ask)) : null,
    stageTable(id),
    h('h3', null, '에이전트 작업 내용'),
    last || (r && r.detail) ? paras(last ? last.summary : r.detail) : h('p', { class: 'muted' }, '아직 결과가 없습니다.'),
    checks.length || arts.length ? h('p', { class: 'muted small' }, `검사 통과 ${n('pass')} · 실패 ${n('fail')} · 전체 ${checks.length} · 산출물 ${arts.length}개`) : null,
    h('p', null, h('button', { class: 'ghost small', onclick: () => openReq(id) }, '검사·산출물·이력 전체 보기')));
}

/* ── 데이터 흐름: 스타 토폴로지 ─────────────────────── */
function renderFlow() {
  const narrow = NARROW.matches, pos = { hub: null }, ang = {};
  let W = 720, H = 680;
  if (narrow) {  // 좁은 화면: 게시판을 가운데 두고 양쪽 세로 두 줄. 검증 에이전트는 담당 에이전트 바로 아래
    const order = SPOKES.flatMap(k => [k, ...Object.keys(CHILD).filter(c => CHILD[c] === k)]);
    let n = Math.ceil(order.length / 2);
    if (CHILD[order[n]]) n++;  // 담당과 검증이 서로 다른 줄로 갈리지 않게
    W = 340; H = Math.max(n, order.length - n) * 58 + 14;
    order.forEach((k, i) => { pos[k] = i < n ? [54, 36 + i * 58] : [W - 54, 36 + (i - n) * 58]; });
  } else {
    const R1 = 178, R2 = 292;
    SPOKES.forEach((k, i) => { ang[k] = -Math.PI / 2 + i * 2 * Math.PI / SPOKES.length; pos[k] = [W / 2 + R1 * Math.cos(ang[k]), H / 2 + R1 * Math.sin(ang[k])]; });
    for (const [c, p] of Object.entries(CHILD)) pos[c] = [W / 2 + R2 * Math.cos(ang[p]), H / 2 + R2 * Math.sin(ang[p])];
  }
  pos.hub = [W / 2, H / 2];
  const up = k => CHILD[k] ? [pos[k], pos[CHILD[k]], pos.hub] : [pos[k], pos.hub];  // 노드에서 게시판까지
  const route = p => CHILD[p.src] === p.dst || CHILD[p.dst] === p.src ? [pos[p.src], pos[p.dst]]
    : [...up(p.src), ...up(p.dst).reverse().slice(1)];
  const pairs = S.state.pairs.filter(p => pos[p.src] && pos[p.dst]);
  const inn = {}, out = {};
  for (const p of pairs) { out[p.src] = (out[p.src] || 0) + p.count; inn[p.dst] = (inn[p.dst] || 0) + p.count; }
  const agent = k => S.state.agents.find(a => a.key === k);

  const svg = s('svg', { id: 'flow-svg', class: narrow ? 'narrow' : null, viewBox: `0 0 ${W} ${H}`, width: W, height: H, role: 'img', 'aria-label': '게시판을 가운데 둔 에이전트 요청 흐름' });
  for (const k of Object.keys(pos)) {
    if (k === 'hub') continue;
    const to = pos[CHILD[k] || 'hub'], busy = inn[k] || out[k];
    svg.append(s('line', { class: 'spoke' + (busy ? ' on' : ''), x1: pos[k][0], y1: pos[k][1], x2: to[0], y2: to[1] }));
  }
  if (!REDUCED) {
    pairs.slice().sort((p, q) => q.live - p.live || q.count - p.count).slice(0, 16).forEach((p, i) => {
      const pts = route(p), d = 'M' + pts.map(q => q.join(' ')).join('L');
      for (let j = 0; j < (p.live ? 3 : 1); j++) {
        svg.append(s('circle', { class: 'dot' + (p.live ? ' live' : ''), r: p.live ? 5 : 3.5 },
          s('animateMotion', { dur: (1.6 + 0.7 * pts.length).toFixed(1) + 's', begin: (-(i * 0.43 + j * 0.9)).toFixed(2) + 's', repeatCount: 'indefinite', path: d }),
          s('title', null, `${nameOf(p.src)} → ${nameOf(p.dst)} ${p.count}건`)));
      }
    });
  }
  for (const k of Object.keys(pos)) {
    const a = agent(k), [x, y] = pos[k], hub = k === 'hub';
    const cls = 'node' + (hub ? ' hub' : '') + (a ? (a.dev === '미개발' ? ' off' : ' s-' + a.run) : '') + (a && a.key === S.agent ? ' sel' : '');
    svg.append(s('g', { class: cls, tabindex: a ? 0 : null, role: a ? 'button' : null, 'aria-label': a ? `${a.name} 선택` : null,
      onclick: a ? () => pickAgent(k) : null,
      onkeydown: a ? e => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); pickAgent(k); } } : null },
      hub ? s('circle', { cx: x, cy: y, r: narrow ? 36 : 44 }) : s('rect', { x: x - 50, y: y - 22, width: 100, height: 44, rx: 8 }),
      s('text', { x, y: y - (hub ? 0 : 3), 'text-anchor': 'middle', class: 'nm' }, nameOf(k)),
      hub ? s('text', { x, y: y + 16, 'text-anchor': 'middle', class: 'sub' }, `요청 ${S.state.requests.length}`)
        : s('text', { x, y: y + 13, 'text-anchor': 'middle', class: 'sub' }, a && a.dev === '미개발' ? '미개발' : `받음 ${inn[k] || 0} · 보냄 ${out[k] || 0}`)));
  }
  fill($('flow'), svg);
  if (S.paused) svg.pauseAnimations();
}

function renderList() {
  fill($('list'), S.state.events.length ? S.state.events.map(e => h('button', { class: 'row', onclick: () => openReq(e.id) },
    h('span', { class: 'mono' }, at(e.at)), h('span', { class: 'mono' }, e.id), h('span', { class: 'hide-s' }, e.topic || ''),
    badge('s-' + e.to, STATUS[e.to] || e.to), h('span', { class: 'txt' }, e.detail || (e.from ? `${STATUS[e.from] || e.from} → ${STATUS[e.to] || e.to}` : '새 요청'))))
    : h('p', { class: 'muted' }, '사건이 없습니다.'));
}

/* ── 토큰 원형 그래프 ───────────────────────────────── */
function renderDonut(u) {
  const items = u.tok_agents, total = sum(items.map(x => x[1]));
  if (!total) return fill($('donut'), h('p', { class: 'muted' }, '토큰 기록이 없습니다.'));
  const svg = s('svg', { class: 'donut', viewBox: '0 0 42 42', role: 'img', 'aria-label': `전체 토큰 ${tok(total)}, 에이전트별 비중` },
    s('circle', { cx: 21, cy: 21, r: 15.915, fill: 'none', class: 'track', 'stroke-width': 6 }));
  let acc = 0;
  items.forEach(([k, v], i) => {
    const pct = v / total * 100, len = Math.max(pct - 0.4, 0.1);
    svg.append(s('circle', { cx: 21, cy: 21, r: 15.915, fill: 'none', stroke: COLORS[i % COLORS.length], 'stroke-width': 6,
      'stroke-dasharray': `${len.toFixed(2)} ${(100 - len).toFixed(2)}`, 'stroke-dashoffset': (25 - acc).toFixed(2) },
      s('title', null, `${nameOf(k)} ${tok(v)} (${pct.toFixed(1)}%)`)));
    acc += pct;
  });
  svg.append(s('text', { x: 21, y: 21, 'text-anchor': 'middle', class: 'big' }, tok(total)), s('text', { x: 21, y: 26, 'text-anchor': 'middle', class: 'small' }, '전체 토큰'));
  $('donut').title = `${tokLine(u.tokens.total)}. 이 PC에 남아 있는 이 저장소 세션 기록 기준이며 Codex는 들어 있지 않습니다.`;
  fill($('donut'), svg,
    h('table', { class: 'legend' }, items.map(([k, v], i) => h('tr', null,
      h('td', null, s('svg', { width: 9, height: 9, 'aria-hidden': 'true' }, s('rect', { width: 9, height: 9, rx: 2, fill: COLORS[i % COLORS.length] }))),
      h('td', null, k === 'direct' ? '직접 작업' : nameOf(k)), h('td', { class: 'n mono' }, (v / total * 100).toFixed(1) + '%')))));
}

function renderUsage(u) {
  $('usage-btn').textContent = `비용 오늘 ${usd(u.cost.today)} · 7일 ${usd(u.cost.week)}`;
  const row = (label, v) => h('tr', null, h('th', null, label), v.map(n => h('td', { class: 'n' }, n.toLocaleString('ko-KR'))));
  fill($('usage'), h('div', { class: 'cols' },
    h('div', null, h('h3', null, '게시판 실행 비용'),
      h('table', null, [['오늘', u.cost.today], ['최근 7일', u.cost.week], ['누계', u.cost.total]].map(([k, v]) => h('tr', null, h('th', null, k), h('td', { class: 'n' }, usd(v)))))),
    h('div', null, h('h3', null, '에이전트별 비용 누계'),
      h('table', null, u.by_agent.map(([k, v]) => h('tr', null, h('th', null, nameOf(k)), h('td', { class: 'n' }, usd(v)))))),
    h('div', null, h('h3', null, '이 저장소 세션 토큰'),
      h('table', null, h('tr', null, h('th'), ['입력', '출력', '캐시 쓰기', '캐시 읽기'].map(t => h('th', null, t))), row('오늘', u.tokens.today), row('최근 7일', u.tokens.week), row('전체', u.tokens.total)))),
    h('p', { class: 'muted' }, '비용은 게시판이 실행한 에이전트(claude -p)만 셉니다. 요금제 한도(5시간·주간)는 표시하지 않습니다.'));
  renderDonut(u);
}

/* ── git: 왼쪽 세로 트리, 오른쪽 날짜별 커밋 ────────── */
function branchNames(commits) {  // 커밋마다 속한 가지 이름 (최신순 입력). 첫 부모로 이름을 물려준다.
  const name = {};
  for (const c of commits) {
    const refs = c.refs.filter(r => !r.startsWith('tag: ')).map(r => r.replace(/^origin\//, ''));
    const main = refs.find(r => r === 'master' || r === 'main');
    if (main || !name[c.h]) name[c.h] = main || refs[0] || '이름 없는 가지';
    c.p.forEach((p, n) => {
      if (name[p]) return;
      const m = c.s.match(/from \S+?\/(\S+)/) || c.s.match(/Merge branch '([^']+)'/);
      name[p] = n === 0 ? name[c.h] : (m ? m[1] : '병합된 가지');
    });
  }
  return name;
}

function renderGit(g) {
  S.git = g;
  if (!g.commits.length) { fill($('git-tree')); return fill($('git-rows'), h('p', { class: 'muted' }, 'git 기록을 읽지 못했습니다.')); }
  const RH = 36, LW = 16, name = branchNames(g.commits), rows = [], rowOf = {};
  let day = '';
  for (const c of g.commits) {
    const d = new Date(c.at * 1000), key = d.toLocaleDateString('ko-KR', { year: 'numeric', month: '2-digit', day: '2-digit', weekday: 'short' });
    if (key !== day) { day = key; rows.push({ date: key }); }
    rowOf[c.h] = rows.length; c.time = d.toLocaleTimeString('ko-KR', { hour: '2-digit', minute: '2-digit', hour12: false });
    rows.push(c);
  }
  const X = c => 12 + c.lane * LW, Y = c => rowOf[c.h] * RH + RH / 2;
  const by = new Map(g.commits.map(c => [c.h, c]));
  const svg = s('svg', { width: 24 + g.lanes * LW, height: rows.length * RH, 'aria-hidden': 'true' });
  const dots = [];
  for (const c of g.commits) {
    c.p.forEach((ph, n) => {
      const p = by.get(ph);
      if (!p) return;
      const d = p.lane === c.lane ? `M${X(c)} ${Y(c)}L${X(p)} ${Y(p)}`
        : `M${X(c)} ${Y(c)}C${X(c)} ${Y(c) + RH / 2} ${X(p)} ${Y(c) + RH / 2} ${X(p)} ${Y(c) + RH}L${X(p)} ${Y(p)}`;
      svg.append(s('path', { class: 'link', d, stroke: COLORS[(n === 0 ? c.lane : p.lane) % 8] }));
    });
    dots.push(s('circle', { class: 'commit', cx: X(c), cy: Y(c), r: c.p.length > 1 ? 4 : 5.5, fill: COLORS[c.lane % 8], onclick: () => openCommit(c.h, name[c.h]) }));
  }
  svg.append(...dots);
  fill($('git-tree'), svg);
  const dim = c => S.branch && name[c.h] !== S.branch;
  fill($('git-rows'), rows.map(c => c.date ? h('div', { class: 'gdate' }, c.date)
    : h('button', { class: 'grow' + (dim(c) ? ' dim' : ''), onclick: () => openCommit(c.h, name[c.h]) },
      h('span', { class: 'gb' }, s('svg', { width: 10, height: 10, 'aria-hidden': 'true' }, s('circle', { cx: 5, cy: 5, r: 5, fill: COLORS[c.lane % 8] })), name[c.h]),
      h('span', { class: 'mono' }, c.time), h('span', { class: 'mono muted hide-s' }, c.h.slice(0, 7)), h('span', { class: 'txt' }, c.s))));
  const names = [...new Set(g.commits.map(c => name[c.h]))];
  fill($('git-branch'), h('option', { value: '' }, '모든 가지'), names.map(n => h('option', { value: n, selected: n === S.branch }, n)));
}

async function openCommit(sha, branch) {
  const dlg = $('req');
  fill(dlg, h('div', { class: 'dh' }, h('strong', { class: 'mono' }, '커밋 ' + sha.slice(0, 10)), h('button', { onclick: () => dlg.close() }, '닫기')), h('div', { class: 'db' }, h('p', { class: 'muted' }, '불러오는 중…')));
  if (!dlg.open) dlg.showModal();
  let c;
  try { c = JSON.parse(await api('/api/commit?h=' + encodeURIComponent(sha))); }
  catch (e) { return fill(dlg.querySelector('.db'), h('p', { class: 'fail' }, '불러오지 못했습니다.')); }
  const add = sum(c.groups.map(g => g.add)), del = sum(c.groups.map(g => g.del));
  fill(dlg.querySelector('.db'),
    h('h3', { class: 'ctitle' }, c.subject),
    h('dl', { class: 'kv' },
      h('dt', null, '가지'), h('dd', null, branch || ''),
      h('dt', null, '때'), h('dd', { class: 'mono' }, String(c.at).slice(0, 16).replace('T', ' ')),
      h('dt', null, '작성'), h('dd', null, c.author),
      h('dt', null, '종류'), h('dd', null, c.parents.length > 1 ? '병합 커밋 (첫 부모와 비교)' : '일반 커밋')),
    c.body ? h('section', null, h('h3', null, '설명'), h('p', { class: 'pre' }, c.body)) : null,
    h('section', null, h('h3', null, `작업 결과 요약 — 파일 ${c.file_count}개, +${add} −${del}`),
      c.groups.length ? h('table', { class: 't' }, h('tr', null, ['위치', '파일', '추가', '삭제'].map(t => h('th', null, t))),
        c.groups.map(g => h('tr', null, h('td', { class: 'mono' }, g.dir), h('td', { class: 'n' }, g.files), h('td', { class: 'n pass' }, '+' + g.add), h('td', { class: 'n fail' }, '−' + g.del))))
        : h('p', { class: 'muted' }, c.handoff ? '기록 문서(HANDOFF)만 바뀐 커밋입니다.' : '바뀐 파일이 없습니다.')),
    c.files.length ? h('details', null, h('summary', null, `바뀐 파일 ${c.file_count}개` + (c.file_count > c.files.length ? ` (앞 ${c.files.length}개만)` : '')),
      h('ul', { class: 'plain mono' }, c.files.map(f => h('li', null, `+${f.add} −${f.del}  ${f.path}`)))) : null);
}

// 결과물 바로 보기: 그림은 그대로, 문서·글은 틀 안에서 연다.
function openArt(id, x) {
  const dlg = $('req'), src = `/api/artifact?project=${encodeURIComponent(S.project)}&id=${encodeURIComponent(id)}&n=${x.n}`;
  fill(dlg, h('div', { class: 'dh' }, h('strong', { class: 'mono' }, x.path), h('button', { onclick: () => dlg.close() }, '닫기')),
    h('div', { class: 'db' }, x.summary ? h('p', { class: 'muted small' }, x.summary) : null,
      x.view === 'img' ? h('img', { class: 'artview', src, alt: x.summary || x.path })
        // 틀에 sandbox 속성을 달면 로그인 쿠키(SameSite=Strict)가 안 실려 빈 화면이 된다. 가두는 것은 서버 응답의 CSP sandbox가 한다.
        : h('iframe', { class: 'artview', src, title: x.path })));
  if (!dlg.open) dlg.showModal();
}

/* ── 요청 상세 ─────────────────────────────────────── */
const json = v => h('pre', { class: 'pre' }, JSON.stringify(v, null, 1));
const CHECK = { pass: 'pass', fail: 'fail', warn: 'warnc', warning: 'warnc' };

function resultBlock(r) {
  const checks = Array.isArray(r.checks) ? r.checks : [], arts = Array.isArray(r.artifacts) ? r.artifacts : [];
  return h('section', { class: 'card' },
    h('div', { class: 'head' }, h('h3', { class: 'mono' }, r.task_id || '결과'), r.status ? badge('s-' + r.status, STATUS[r.status] || r.status) : null),
    h('p', { class: 'pre' }, r.summary || ''),
    checks.length ? h('table', { class: 't' }, h('tr', null, ['검사', '등급', '결과', '내용'].map(t => h('th', null, t))),
      checks.map(c => h('tr', null, h('td', null, c.name || c.rule_id || ''), h('td', null, c.level || ''),
        h('td', { class: CHECK[c.result] || '' }, c.result || ''), h('td', null, c.detail || '')))) : null,
    arts.length ? [h('h3', null, `산출물 ${arts.length}개`), h('ul', { class: 'plain mono' }, arts.map(x => h('li', null, `${x.type || ''}  ${x.path || ''}`)))] : null,
    Array.isArray(r.approvals) && r.approvals.length ? [h('h3', null, '승인 요청 (읽기 전용)'), json(r.approvals)] : null);
}

async function openReq(id) {
  const dlg = $('req');
  fill(dlg, h('div', { class: 'dh' }, h('strong', { class: 'mono' }, id), h('button', { onclick: () => dlg.close() }, '닫기')), h('div', { class: 'db' }, h('p', { class: 'muted' }, '불러오는 중…')));
  if (!dlg.open) dlg.showModal();
  let d;
  try { d = JSON.parse(await api(`/api/request?project=${encodeURIComponent(S.project)}&id=${encodeURIComponent(id)}`)); }
  catch (e) { return fill(dlg.querySelector('.db'), h('p', { class: 'fail' }, '불러오지 못했습니다.')); }
  const r = d.request, cost = d.events.reduce((n, e) => n + (typeof e.cost_usd === 'number' ? e.cost_usd : 0), 0);
  const item = S.state.requests.find(x => x.id === id);
  fill(dlg.querySelector('.db'),
    r ? h('dl', { class: 'kv' },
      h('dt', null, '주제'), h('dd', { class: 'mono' }, r.topic || ''),
      h('dt', null, '올린 쪽'), h('dd', null, nameOf(r.from)),
      h('dt', null, '상태'), h('dd', null, badge('s-' + r.status, STATUS[r.status] || r.status)),
      h('dt', null, '상위 요청'), h('dd', { class: 'mono' }, r.parent ? h('button', { class: 'link mono', onclick: () => openReq(r.parent) }, r.parent) : '없음'),
      h('dt', null, '만든 때'), h('dd', { class: 'mono' }, at(r.created)),
      h('dt', null, '실행 · 비용'), h('dd', { class: 'mono' }, `${r.runs || 0}회 · ${usd(cost)}` + (item && sum(item.tok) ? ` · ${tok(sum(item.tok))} 토큰` : ''))) : null,
    r && r.goal ? h('section', null, h('h3', null, '요청 내용'), h('p', { class: 'pre' }, r.goal)) : null,
    r && r.card && LIVE.includes(r.status) ? h('section', null, h('h3', null, '승인 대기 질문 (읽기 전용)'), json(r.card)) : null,
    d.results.length ? d.results.slice().reverse().map(resultBlock)
      : (r && r.detail ? h('section', null, h('h3', null, '마지막 보고'), h('p', { class: 'pre' }, r.detail)) : h('p', { class: 'muted' }, '결과 파일이 없습니다.')),
    d.events.length ? h('details', null, h('summary', null, `사건 이력 ${d.events.length}건`),
      h('ul', { class: 'plain' }, d.events.map(e => h('li', null, h('span', { class: 'mono muted' }, at(e.at) + ' '),
        e.from_status ? `${STATUS[e.from_status] || e.from_status} → ${STATUS[e.to_status] || e.to_status}` : '새 요청', typeof e.cost_usd === 'number' ? ` · ${usd(e.cost_usd)}` : '')))) : null);
}

/* ── 갱신·이동 ─────────────────────────────────────── */
function route() {
  const git = location.hash.startsWith('#/git');
  $('main').hidden = git; $('gitview').hidden = !git;
  $('tab-main').toggleAttribute('aria-current', !git); $('tab-git').toggleAttribute('aria-current', git);
}

let tick = 0;
async function refresh() {
  if (document.hidden || !S.project) return;
  try {
    const st = await load('state', '/api/state?project=' + encodeURIComponent(S.project));
    if (st) { S.state = st; renderWatch(); renderAgents(); renderFlow(); renderList(); renderWork(); }
    if (tick++ % 6 === 0) {
      const [g, u] = await Promise.all([load('git', '/api/git'), load('usage', '/api/usage')]);
      if (g) renderGit(g);
      if (u) renderUsage(u);
    }
    $('updated').textContent = '갱신 ' + new Date().toLocaleTimeString('ko-KR');
  } catch (e) { $('updated').textContent = '갱신 실패 — 다시 시도 중'; }
}

async function start() {
  const p = JSON.parse(await api('/api/projects'));
  S.project = localStorage.getItem('project');
  if (!p.projects.includes(S.project)) S.project = p.default;
  fill($('project'), p.projects.map(n => h('option', { value: n, selected: n === S.project }, n)));
  $('project').addEventListener('change', e => { S.project = e.target.value; localStorage.setItem('project', S.project); S.raw = {}; tick = 0; refresh(); });
  $('usage-btn').addEventListener('click', () => { const u = $('usage'); u.hidden = !u.hidden; $('usage-btn').setAttribute('aria-expanded', String(!u.hidden)); });
  $('git-branch').addEventListener('change', e => { S.branch = e.target.value; if (S.git) renderGit(S.git); });
  if (REDUCED) $('flow-play').hidden = true;
  $('flow-play').addEventListener('click', e => {
    S.paused = !S.paused; e.target.textContent = S.paused ? '흐름 재생' : '흐름 멈춤';
    const svg = $('flow-svg'); if (svg) { if (S.paused) svg.pauseAnimations(); else svg.unpauseAnimations(); }
  });
  window.addEventListener('hashchange', route);
  document.addEventListener('visibilitychange', refresh);
  await refresh();
  route();
  setInterval(refresh, 10000);
}
start().catch(e => { $('updated').textContent = '시작 실패: ' + e.message; });
