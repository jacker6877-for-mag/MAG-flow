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
const EXTRA = { user: '사용자', codex: 'Codex', main: '메인' };
const FLOW_ORDER = ['user', 'main', 'requirements', 'parts', 'mech', 'sch', 'sch-verify', 'pcb', 'pcb-verify', 'bom', 'fw', 'codex'];
const LANE = ['#22C55E', '#38BDF8', '#F59E0B', '#A78BFA', '#F472B6', '#FB923C', '#2DD4BF', '#E2E8F0'];
const LIVE = ['open', 'claimed', 'running', 'waiting', 'needs_approval'];

const S = { project: null, state: null, raw: {}, details: {}, pair: null, agent: 'parts', filter: '', gitScrolled: false };

const at = t => t ? String(t).slice(5, 16).replace('T', ' ') : '';
const usd = n => '$' + Number(n || 0).toFixed(2);
const badge = (cls, text) => h('span', { class: 'badge ' + cls }, text);
const nameOf = k => (S.state && (S.state.agents.find(a => a.key === k) || {}).name) || EXTRA[k] || k;

async function api(path) {
  const r = await fetch(path, { credentials: 'same-origin' });
  if (r.status === 401) { location.href = '/login'; throw new Error('login'); }
  if (!r.ok) throw new Error(path + ' ' + r.status);
  return r.text();
}
// 내용이 그대로면 다시 그리지 않는다 (스크롤·포커스 유지).
async function load(key, path) {
  const text = await api(path);
  if (S.raw[key] === text) return null;
  S.raw[key] = text;
  return JSON.parse(text);
}

/* ── 전체 탭 ───────────────────────────────────────── */
function renderAgents() {
  fill($('agents'), S.state.agents.map(a => h('a', { class: 'agent' + (a.dev === '미개발' ? ' off' : ''), href: '#/agent/' + a.key },
    h('div', { class: 'name' }, a.name, badge(DEV[a.dev], a.dev)),
    a.dev === '미개발' ? null : badge('s-' + a.run, RUN[a.run]),
    h('p', { class: 'sum' }, a.summary || (a.dev === '미개발' ? '아직 만들지 않은 에이전트' : '결과 없음')),
    h('div', { class: 'stat' }, `요청 ${a.requests}건` + (a.live ? ` · 진행 ${a.live}` : '') + ` · ${usd(a.cost)}` + (a.updated ? ` · ${at(a.updated)}` : '')))));
}

function selectPair(p) {
  S.pair = S.pair && p && S.pair.src === p.src && S.pair.dst === p.dst ? null : p;
  renderFlow(); renderList();
}

function renderFlow() {
  const pairs = S.state.pairs;
  const keys = [...new Set(pairs.flatMap(p => [p.src, p.dst]))]
    .sort((a, b) => (FLOW_ORDER.indexOf(a) + 99) % 99 - (FLOW_ORDER.indexOf(b) + 99) % 99);
  if (!keys.length) { fill($('flow'), h('p', { class: 'muted' }, '아직 요청이 없습니다.')); fill($('pairs')); return; }
  const step = 118, W = Math.max(640, keys.length * step + 20), mid = 150, H = 300;
  const x = k => 70 + keys.indexOf(k) * step;
  const isSel = p => S.pair && S.pair.src === p.src && S.pair.dst === p.dst;
  const svg = s('svg', { viewBox: `0 0 ${W} ${H}`, width: W, height: H, role: 'img', 'aria-label': '에이전트 사이 요청 흐름' },
    s('defs', null, s('marker', { id: 'arr', viewBox: '0 0 10 10', refX: 9, refY: 5, markerWidth: 5, markerHeight: 5, orient: 'auto-start-reverse' },
      s('path', { d: 'M0 0L10 5L0 10z', fill: 'context-stroke' }))));
  for (const p of pairs) {
    const a = x(p.src), b = x(p.dst), up = a <= b, dir = up ? -1 : 1, y0 = mid + dir * 17;
    const lift = p.src === p.dst ? 60 : 34 + 20 * Math.abs(keys.indexOf(p.src) - keys.indexOf(p.dst));
    const d = p.src === p.dst
      ? `M${a - 18} ${y0}C${a - 40} ${y0 - lift} ${a + 40} ${y0 - lift} ${a + 18} ${y0}`
      : `M${a + (up ? 12 : -12)} ${y0}Q${(a + b) / 2} ${y0 + dir * lift} ${b + (up ? -12 : 12)} ${y0}`;
    svg.append(
      s('path', { class: 'edge' + (p.live ? ' live' : '') + (isSel(p) ? ' sel' : ''), d, 'stroke-width': (1 + Math.min(2.5, Math.log2(p.count + 1) / 2)).toFixed(1),
        'marker-end': 'url(#arr)', onclick: () => selectPair(p) },
        s('title', null, `${nameOf(p.src)} → ${nameOf(p.dst)}: ${p.count}건 (${p.topics.join(', ')})`)),
      s('text', { class: 'cnt', x: (a + b) / 2, y: y0 + dir * (lift * (p.src === p.dst ? .75 : .5) + 4) + (up ? 0 : 10), 'text-anchor': 'middle' }, p.count));
  }
  for (const k of keys) {
    svg.append(s('g', { class: 'node' }, s('rect', { x: x(k) - 50, y: mid - 17, width: 100, height: 34, rx: 6 }),
      s('text', { x: x(k), y: mid + 4, 'text-anchor': 'middle' }, nameOf(k))));
  }
  fill($('flow'), svg);
  fill($('pairs'), pairs.slice().sort((p, q) => q.count - p.count).map(p => h('button', { 'aria-pressed': String(!!isSel(p)), onclick: () => selectPair(p) },
    `${nameOf(p.src)} → ${nameOf(p.dst)} ${p.count}` + (p.live ? ` (진행 ${p.live})` : ''))));
}

const reqRow = r => h('button', { class: 'row', onclick: () => openReq(r.id) },
  h('span', { class: 'mono' }, at(r.updated)), h('span', { class: 'mono' }, r.id), h('span', { class: 'hide-s' }, r.topic || ''),
  badge('s-' + r.status, STATUS[r.status] || r.status), h('span', { class: 'txt' }, r.summary || r.goal));

function renderList() {
  if (S.pair) {
    const rows = S.state.requests.filter(r => r.from === S.pair.src && r.owner === S.pair.dst);
    $('list-title').textContent = `${nameOf(S.pair.src)} → ${nameOf(S.pair.dst)} 요청 ${rows.length}건`;
    return fill($('list'), rows.map(reqRow));
  }
  $('list-title').textContent = '최근 사건';
  fill($('list'), S.state.events.length ? S.state.events.map(e => h('button', { class: 'row', onclick: () => openReq(e.id) },
    h('span', { class: 'mono' }, at(e.at)), h('span', { class: 'mono' }, e.id), h('span', { class: 'hide-s' }, e.topic || ''),
    badge('s-' + e.to, STATUS[e.to] || e.to), h('span', { class: 'txt' }, e.detail || (e.from ? `${STATUS[e.from] || e.from} → ${STATUS[e.to] || e.to}` : '새 요청'))))
    : h('p', { class: 'muted' }, '사건이 없습니다.'));
}

function renderGit(g) {
  if (!g.commits.length) return fill($('git'), h('p', { class: 'muted' }, 'git 기록을 읽지 못했습니다.'));
  const dx = 20, dy = 30, X = c => 20 + c.x * dx, Y = c => 20 + c.lane * dy;
  const W = 40 + g.commits.length * dx, H = 10 + g.lanes * dy;
  const tip = {};  // 줄마다 가장 최근 브랜치 이름 (커밋은 최신순으로 온다)
  const by = new Map(g.commits.map(c => [c.h, c]));
  const svg = s('svg', { viewBox: `0 0 ${W} ${H}`, width: W, height: H, role: 'img', 'aria-label': 'git 커밋 그래프' });
  const dots = [];
  for (const c of g.commits) {
    c.p.forEach((ph, n) => {
      const p = by.get(ph);
      if (!p) return;
      const col = LANE[(n === 0 ? c.lane : p.lane) % LANE.length];
      const d = p.lane === c.lane ? `M${X(c)} ${Y(c)}L${X(p)} ${Y(p)}`
        : `M${X(c)} ${Y(c)}C${X(c) - dx / 2} ${Y(c)} ${X(c) - dx / 2} ${Y(p)} ${X(c) - dx} ${Y(p)}L${X(p)} ${Y(p)}`;
      svg.append(s('path', { class: 'link', d, stroke: col }));
    });
    const refs = c.refs.filter(r => !r.startsWith('tag: ') && !(r.startsWith('origin/') && c.refs.includes(r.slice(7))));
    const info = `${c.h.slice(0, 7)} · ${new Date(c.at * 1000).toLocaleString('ko-KR', { dateStyle: 'short', timeStyle: 'short' })} · ${c.s}` + (refs.length ? ` · [${refs.join(', ')}]` : '');
    const show = () => { $('git-info').textContent = info; };
    dots.push(s('circle', { class: 'commit', cx: X(c), cy: Y(c), r: c.p.length > 1 ? 4 : 5.5, fill: LANE[c.lane % LANE.length], tabindex: 0, onclick: show, onfocus: show }, s('title', null, info)));
    if (refs.length) {
      if (!(c.lane in tip)) tip[c.lane] = refs;
      dots.push(s('circle', { cx: X(c), cy: Y(c), r: 9, fill: 'none', stroke: LANE[c.lane % LANE.length] }));
    }
  }
  svg.append(...dots);
  fill($('git'), svg);
  fill($('git-lanes'), s('svg', { width: 132, height: H, 'aria-hidden': 'true' }, Object.entries(tip).map(([lane, refs]) => {
    const name = (refs.find(r => !r.startsWith('origin/')) || refs[0]) + (refs.length > 1 ? ` +${refs.length - 1}` : '');
    return s('text', { class: 'ref', x: 0, y: 24 + lane * dy, fill: LANE[lane % LANE.length] }, name.length > 18 ? name.slice(0, 17) + '…' : name, s('title', null, refs.join(', ')));
  })));
  if (!S.gitScrolled) { $('git-scroll').scrollLeft = W; S.gitScrolled = true; }
}

function renderUsage(u) {
  $('usage-btn').textContent = `사용량 오늘 ${usd(u.cost.today)} · 7일 ${usd(u.cost.week)}`;
  const tok = (label, v) => h('tr', null, h('th', null, label), v.map(n => h('td', { class: 'n' }, n.toLocaleString('ko-KR'))));
  fill($('usage'), h('div', { class: 'cols' },
    h('div', null, h('h3', null, '게시판 실행 비용'),
      h('table', null, [['오늘', u.cost.today], ['최근 7일', u.cost.week], ['누계', u.cost.total]].map(([k, v]) => h('tr', null, h('th', null, k), h('td', { class: 'n' }, usd(v)))))),
    h('div', null, h('h3', null, '에이전트별 누계'),
      h('table', null, u.by_agent.map(([k, v]) => h('tr', null, h('th', null, nameOf(k)), h('td', { class: 'n' }, usd(v)))))),
    h('div', null, h('h3', null, '이 저장소 세션 토큰'),
      h('table', null, h('tr', null, h('th'), ['입력', '출력', '캐시 쓰기', '캐시 읽기'].map(t => h('th', null, t))), tok('오늘', u.tokens.today), tok('최근 7일', u.tokens.week)))),
    h('p', { class: 'muted' }, '비용은 게시판이 실행한 에이전트(claude -p)만 셉니다. 요금제 한도(5시간·주간)는 표시하지 않습니다.'));
}

/* ── 에이전트 세부 탭 ──────────────────────────────── */
async function renderDetail(force) {
  const st = S.state, a = st.agents.find(x => x.key === S.agent) || st.agents[0];
  const d = await load('agent:' + a.key, '/api/agent?name=' + encodeURIComponent(a.key));
  if (d) S.details[a.key] = d; else if (!force && !S.detailDirty) return;
  S.detailDirty = false;
  const dev = S.details[a.key];
  if (!dev) return;
  const mine = st.requests.filter(r => r.owner === a.key);
  const shown = mine.filter(r => !S.filter || (S.filter === 'live' ? LIVE.includes(r.status) : S.filter === 'bad' ? ['blocked', 'failed', 'unhandled'].includes(r.status) : r.status === S.filter));
  const solo = st.solo.filter(x => x.agent === a.key);
  const pick = h('select', { id: 'filter', onchange: e => { S.filter = e.target.value; renderDetail(true); } },
    [['', '전체'], ['live', '진행 중'], ['done', '완료'], ['bad', '막힘·실패']].map(([v, t]) => h('option', { value: v, selected: S.filter === v }, t)));
  fill($('detail'),
    h('nav', { class: 'agent-pick', 'aria-label': '에이전트 선택' }, st.agents.map(x => h('a', { href: '#/agent/' + x.key, 'aria-current': x.key === a.key ? 'page' : null }, x.name))),
    h('div', { class: 'head' }, h('h2', null, a.name), badge(DEV[a.dev], a.dev), a.dev === '미개발' ? null : badge('s-' + a.run, RUN[a.run]),
      h('span', { class: 'muted mono' }, `요청 ${a.requests}건 · ${usd(a.cost)}`)),
    h('div', { class: 'grid2' },
      h('section', { class: 'card' }, h('h3', null, '개발 상황'),
        h('dl', { class: 'kv' },
          h('dt', null, '정의 파일'), h('dd', { class: 'mono' }, dev.has_def ? dev.def : '없음'),
          h('dt', null, '허용 도구'), h('dd', null, dev.tools ? `${dev.tools}개` : '등록 안 됨'),
          h('dt', null, '브랜치'), h('dd', { class: 'mono' }, dev.branch || '전용 브랜치 없음 (정의 파일 이력)')),
        h('h3', null, '최근 커밋'),
        dev.commits.length ? h('ul', { class: 'plain' }, dev.commits.map(c => h('li', null, h('span', { class: 'mono muted' }, `${c.h} ${c.at} `), c.s)))
          : h('p', { class: 'muted' }, '커밋이 없습니다.')),
      h('section', { class: 'card' }, h('h3', null, 'HANDOFF 기록'),
        dev.handoff.length ? h('ul', { class: 'plain' }, dev.handoff.slice().reverse().map(t => h('li', null, t))) : h('p', { class: 'muted' }, '관련 기록이 없습니다.'))),
    h('section', { class: 'card' },
      h('div', { class: 'head' }, h('h3', null, `동작 상황 · 요청 ${shown.length}건`), h('label', { class: 'sr', for: 'filter' }, '상태로 거르기'), pick),
      h('div', { class: 'rows' }, shown.length ? shown.map(reqRow) : h('p', { class: 'muted' }, '해당하는 요청이 없습니다.')),
      solo.length ? [h('h3', null, '게시판 밖 결과'), h('div', { class: 'rows' }, solo.map(x => h('button', { class: 'row', onclick: () => openReq(x.id) },
        h('span', { class: 'mono' }, at(x.created)), h('span', { class: 'mono' }, x.id), h('span', { class: 'hide-s' }), badge('s-' + x.status, STATUS[x.status] || x.status), h('span', { class: 'txt' }, x.summary))))] : null));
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
    Array.isArray(r.approvals) && r.approvals.length ? [h('h3', null, '승인 요청 (읽기 전용)'), json(r.approvals)] : null,
    r.usage ? h('p', { class: 'muted mono' }, JSON.stringify(r.usage)) : null);
}

async function openReq(id) {
  const dlg = $('req');
  fill(dlg, h('div', { class: 'dh' }, h('strong', { class: 'mono' }, id), h('button', { onclick: () => dlg.close() }, '닫기')), h('div', { class: 'db' }, h('p', { class: 'muted' }, '불러오는 중…')));
  if (!dlg.open) dlg.showModal();
  let d;
  try { d = JSON.parse(await api(`/api/request?project=${encodeURIComponent(S.project)}&id=${encodeURIComponent(id)}`)); }
  catch (e) { return fill(dlg.querySelector('.db'), h('p', { class: 'fail' }, '불러오지 못했습니다.')); }
  const r = d.request, cost = d.events.reduce((n, e) => n + (typeof e.cost_usd === 'number' ? e.cost_usd : 0), 0);
  fill(dlg.querySelector('.db'),
    r ? h('dl', { class: 'kv' },
      h('dt', null, '주제'), h('dd', { class: 'mono' }, r.topic || ''),
      h('dt', null, '올린 쪽'), h('dd', null, nameOf(r.from)),
      h('dt', null, '상태'), h('dd', null, badge('s-' + r.status, STATUS[r.status] || r.status)),
      h('dt', null, '상위 요청'), h('dd', { class: 'mono' }, r.parent ? h('a', { href: '#', onclick: e => { e.preventDefault(); openReq(r.parent); } }, r.parent) : '없음'),
      h('dt', null, '만든 때'), h('dd', { class: 'mono' }, at(r.created)),
      h('dt', null, '실행 · 비용'), h('dd', { class: 'mono' }, `${r.runs || 0}회 · ${usd(cost)}`)) : null,
    r && r.goal ? h('section', null, h('h3', null, '요청 내용'), h('p', { class: 'pre' }, r.goal)) : null,
    r && r.detail ? h('section', null, h('h3', null, '마지막 보고'), h('p', { class: 'pre' }, r.detail)) : null,
    r && r.card && LIVE.includes(r.status) ? h('section', null, h('h3', null, '승인 대기 질문 (읽기 전용)'), json(r.card)) : null,
    d.results.length ? d.results.slice().reverse().map(resultBlock) : h('p', { class: 'muted' }, '결과 파일이 없습니다.'),
    d.events.length ? h('details', null, h('summary', null, `사건 이력 ${d.events.length}건`),
      h('ul', { class: 'plain' }, d.events.map(e => h('li', null, h('span', { class: 'mono muted' }, at(e.at) + ' '), e.from_status ? `${STATUS[e.from_status] || e.from_status} → ${STATUS[e.to_status] || e.to_status}` : '새 요청', typeof e.cost_usd === 'number' ? ` · ${usd(e.cost_usd)}` : '')))) : null);
}

/* ── 갱신·이동 ─────────────────────────────────────── */
function route() {
  const m = location.hash.match(/^#\/agent(?:\/([\w-]+))?/);
  if (m && m[1]) S.agent = m[1];
  $('main').hidden = !!m; $('detail').hidden = !m;
  $('tab-main').toggleAttribute('aria-current', !m); $('tab-agent').toggleAttribute('aria-current', !!m);
  if (m && S.state) renderDetail(true).catch(console.error);
}

let tick = 0;
async function refresh() {
  if (document.hidden || !S.project) return;
  try {
    const st = await load('state', '/api/state?project=' + encodeURIComponent(S.project));
    if (st) { S.state = st; S.detailDirty = true; renderAgents(); renderFlow(); renderList(); }
    if (!$('detail').hidden) await renderDetail(false);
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
  $('project').addEventListener('change', e => { S.project = e.target.value; localStorage.setItem('project', S.project); S.raw = {}; S.pair = null; tick = 0; refresh(); });
  $('usage-btn').addEventListener('click', () => { const u = $('usage'); u.hidden = !u.hidden; $('usage-btn').setAttribute('aria-expanded', String(!u.hidden)); });
  window.addEventListener('hashchange', route);
  document.addEventListener('visibilitychange', refresh);
  await refresh();
  route();
  setInterval(refresh, 10000);
}
start().catch(e => { $('updated').textContent = '시작 실패: ' + e.message; });
