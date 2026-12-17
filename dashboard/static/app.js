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
const COLORS = ['#22C55E', '#38BDF8', '#F59E0B', '#A78BFA', '#F472B6', '#FB923C', '#2DD4BF', '#E2E8F0', '#FACC15', '#818CF8', '#94A3B8'];
const LIVE = ['open', 'claimed', 'running', 'waiting', 'needs_approval'];
const REDUCED = matchMedia('(prefers-reduced-motion: reduce)').matches;

const S = { project: null, state: null, raw: {}, details: {}, pair: null, agent: 'parts', filter: '', branch: '', paused: false };

const at = t => t ? String(t).slice(5, 16).replace('T', ' ') : '';
const usd = n => '$' + Number(n || 0).toFixed(2);
const sum = a => a.reduce((x, y) => x + y, 0);
const tok = n => n >= 1e9 ? (n / 1e9).toFixed(2) + 'B' : n >= 1e6 ? (n / 1e6).toFixed(1) + 'M' : n >= 1e3 ? (n / 1e3).toFixed(0) + 'K' : String(n);
const badge = (cls, text) => h('span', { class: 'badge ' + cls }, text);
const nameOf = k => (S.state && (S.state.agents.find(a => a.key === k) || {}).name) || EXTRA[k] || k;

async function api(path) {
  const r = await fetch(path, { credentials: 'same-origin' });
  if (r.status === 401) { location.href = '/login'; throw new Error('login'); }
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

const reqRow = r => h('button', { class: 'row', onclick: () => openReq(r.id) },
  h('span', { class: 'mono' }, at(r.updated)), h('span', { class: 'mono' }, r.id), h('span', { class: 'hide-s' }, r.topic || ''),
  badge('s-' + r.status, STATUS[r.status] || r.status), h('span', { class: 'txt' }, r.summary || r.goal));
const tokLine = t => `입력 ${tok(t[0])} · 출력 ${tok(t[1])} · 캐시 쓰기 ${tok(t[2])} · 캐시 읽기 ${tok(t[3])}`;

/* ── 에이전트 탭 줄 + 펼친 요약 ─────────────────────── */
function renderAgents() {
  const agents = S.state.agents, a = agents.find(x => x.key === S.agent) || agents[0];
  fill($('agent-tabs'), agents.map(x => h('button', { role: 'tab', id: 'at-' + x.key, class: 'atab' + (x.dev === '미개발' ? ' off' : ''),
    'aria-selected': String(x.key === a.key), 'aria-controls': 'agent-panel', onclick: () => { S.agent = x.key; renderAgents(); renderFlow(); } },
    h('span', { class: 'nm' }, x.name),
    x.dev === '미개발' ? badge('d-none', '미개발') : badge('s-' + x.run, RUN[x.run]),
    h('span', { class: 'mono tk' }, sum(x.tok) ? tok(sum(x.tok)) + ' 토큰' : '토큰 0'))));
  const mine = S.state.requests.filter(r => r.owner === a.key).slice(0, 5);
  $('agent-panel').setAttribute('aria-labelledby', 'at-' + a.key);
  fill($('agent-panel'),
    h('div', { class: 'head' }, h('h3', null, a.name), badge(DEV[a.dev], a.dev), a.dev === '미개발' ? null : badge('s-' + a.run, RUN[a.run]),
      h('a', { class: 'more', href: '#/agent/' + a.key }, '세부 보기')),
    h('p', { class: 'pre' }, a.summary || (a.dev === '미개발' ? '아직 만들지 않은 에이전트입니다.' : '아직 결과가 없습니다.')),
    h('dl', { class: 'kv' },
      h('dt', null, '요청'), h('dd', null, `${a.requests}건` + (a.live ? ` (진행 ${a.live})` : '')),
      h('dt', null, '비용'), h('dd', { class: 'mono' }, usd(a.cost)),
      h('dt', null, '토큰'), h('dd', { class: 'mono' }, `${tok(sum(a.tok))} — ${tokLine(a.tok)}`)),
    mine.length ? [h('h3', null, '최근 요청'), h('div', { class: 'rows' }, mine.map(reqRow))] : null);
}

/* ── 데이터 흐름: 스타 토폴로지 ─────────────────────── */
function selectPair(p) {
  S.pair = S.pair && p && S.pair.src === p.src && S.pair.dst === p.dst ? null : p;
  renderFlow(); renderList();
}

function renderFlow() {
  const W = 720, H = 680, cx = W / 2, cy = H / 2, R1 = 178, R2 = 292, pos = { hub: [cx, cy] }, ang = {};
  SPOKES.forEach((k, i) => { ang[k] = -Math.PI / 2 + i * 2 * Math.PI / SPOKES.length; pos[k] = [cx + R1 * Math.cos(ang[k]), cy + R1 * Math.sin(ang[k])]; });
  for (const [c, p] of Object.entries(CHILD)) pos[c] = [cx + R2 * Math.cos(ang[p]), cy + R2 * Math.sin(ang[p])];
  const up = k => CHILD[k] ? [pos[k], pos[CHILD[k]], pos.hub] : [pos[k], pos.hub];  // 노드에서 게시판까지
  const route = p => CHILD[p.src] === p.dst || CHILD[p.dst] === p.src ? [pos[p.src], pos[p.dst]]
    : [...up(p.src), ...up(p.dst).reverse().slice(1)];
  const pairs = S.state.pairs.filter(p => pos[p.src] && pos[p.dst]);
  const inn = {}, out = {};
  for (const p of pairs) { out[p.src] = (out[p.src] || 0) + p.count; inn[p.dst] = (inn[p.dst] || 0) + p.count; }
  const agent = k => S.state.agents.find(a => a.key === k);
  const isSel = p => S.pair && S.pair.src === p.src && S.pair.dst === p.dst;
  const pick = k => { S.agent = k; renderAgents(); renderFlow(); };

  const svg = s('svg', { id: 'flow-svg', viewBox: `0 0 ${W} ${H}`, width: W, height: H, role: 'img', 'aria-label': '게시판을 가운데 둔 에이전트 요청 흐름' });
  for (const k of Object.keys(pos)) {
    if (k === 'hub') continue;
    const to = pos[CHILD[k] || 'hub'], busy = inn[k] || out[k];
    svg.append(s('line', { class: 'spoke' + (busy ? ' on' : ''), x1: pos[k][0], y1: pos[k][1], x2: to[0], y2: to[1] }));
  }
  if (S.pair && pos[S.pair.src] && pos[S.pair.dst]) svg.append(s('polyline', { class: 'route', points: route(S.pair).map(q => q.join(',')).join(' ') }));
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
      onclick: a ? () => pick(k) : null,
      onkeydown: a ? e => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); pick(k); } } : null },
      hub ? s('circle', { cx: x, cy: y, r: 44 }) : s('rect', { x: x - 50, y: y - 22, width: 100, height: 44, rx: 8 }),
      s('text', { x, y: y - (hub ? 0 : 3), 'text-anchor': 'middle', class: 'nm' }, nameOf(k)),
      hub ? s('text', { x, y: y + 16, 'text-anchor': 'middle', class: 'sub' }, `요청 ${S.state.requests.length}`)
        : s('text', { x, y: y + 13, 'text-anchor': 'middle', class: 'sub' }, a && a.dev === '미개발' ? '미개발' : `받음 ${inn[k] || 0} · 보냄 ${out[k] || 0}`)));
  }
  fill($('flow'), svg);
  if (S.paused) svg.pauseAnimations();
  fill($('pairs'), pairs.slice().sort((p, q) => q.count - p.count).map(p => h('button', { 'aria-pressed': String(!!isSel(p)), onclick: () => selectPair(p) },
    `${nameOf(p.src)} → ${nameOf(p.dst)} ${p.count}` + (p.live ? ` (진행 ${p.live})` : ''))));
}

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

/* ── 토큰 원형 그래프 ───────────────────────────────── */
function renderDonut(u) {
  const items = u.tok_agents, total = sum(items.map(x => x[1]));
  if (!total) return fill($('donut'), h('p', { class: 'muted' }, '토큰 기록이 없습니다.'));
  const svg = s('svg', { class: 'donut', viewBox: '0 0 42 42', role: 'img', 'aria-label': `전체 토큰 ${tok(total)}, 에이전트별 비중` },
    s('circle', { cx: 21, cy: 21, r: 15.915, fill: 'none', stroke: '#272F42', 'stroke-width': 6 }));
  let acc = 0;
  items.forEach(([k, v], i) => {
    const pct = v / total * 100, len = Math.max(pct - 0.4, 0.1);
    svg.append(s('circle', { cx: 21, cy: 21, r: 15.915, fill: 'none', stroke: COLORS[i % COLORS.length], 'stroke-width': 6,
      'stroke-dasharray': `${len.toFixed(2)} ${(100 - len).toFixed(2)}`, 'stroke-dashoffset': (25 - acc).toFixed(2) },
      s('title', null, `${nameOf(k)} ${tok(v)} (${pct.toFixed(1)}%)`)));
    acc += pct;
  });
  svg.append(s('text', { x: 21, y: 21, 'text-anchor': 'middle', class: 'big' }, tok(total)), s('text', { x: 21, y: 26, 'text-anchor': 'middle', class: 'small' }, '전체 토큰'));
  fill($('donut'), svg,
    h('table', { class: 't legend' }, items.map(([k, v], i) => h('tr', null,
      h('td', null, s('svg', { width: 12, height: 12, 'aria-hidden': 'true' }, s('rect', { width: 12, height: 12, rx: 3, fill: COLORS[i % COLORS.length] }))),
      h('td', null, nameOf(k)), h('td', { class: 'n mono' }, tok(v)), h('td', { class: 'n mono' }, (v / total * 100).toFixed(1) + '%')))),
    h('p', { class: 'muted small' }, `${tokLine(u.tokens.total)}. 이 PC에 남아 있는 이 저장소 세션 기록 기준이며 Codex는 들어 있지 않습니다.`));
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
  const done = [...mine.filter(r => r.status === 'done'), ...solo.slice().reverse().map(x => ({ id: x.id, updated: x.created, topic: '게시판 밖 결과', summary: x.summary }))].filter(r => r.summary).slice(0, 10);
  const counts = {};
  for (const r of mine) counts[r.status] = (counts[r.status] || 0) + 1;
  const pick = h('select', { id: 'filter', onchange: e => { S.filter = e.target.value; renderDetail(true); } },
    [['', '전체'], ['live', '진행 중'], ['done', '완료'], ['bad', '막힘·실패']].map(([v, t]) => h('option', { value: v, selected: S.filter === v }, t)));
  fill($('detail'),
    h('nav', { class: 'agent-pick', 'aria-label': '에이전트 선택' }, st.agents.map(x => h('a', { href: '#/agent/' + x.key, 'aria-current': x.key === a.key ? 'page' : null }, x.name))),
    h('div', { class: 'head' }, h('h2', null, a.name), badge(DEV[a.dev], a.dev), a.dev === '미개발' ? null : badge('s-' + a.run, RUN[a.run]),
      h('span', { class: 'muted mono' }, `요청 ${a.requests}건 · ${usd(a.cost)} · ${tok(sum(a.tok))} 토큰`)),
    h('div', { class: 'grid2' },
      h('section', { class: 'card' }, h('h3', null, '작업 결과 요약'),
        h('p', { class: 'badges' }, Object.entries(counts).map(([k, v]) => badge('s-' + k, `${STATUS[k] || k} ${v}`))),
        done.length ? h('ul', { class: 'plain results' }, done.map(r => h('li', null,
          h('button', { class: 'link mono', onclick: () => openReq(r.id) }, r.id), h('span', { class: 'muted mono' }, ` ${at(r.updated)} · ${r.topic || ''}`),
          h('p', { class: 'pre' }, r.summary))))
          : h('p', { class: 'muted' }, '완료된 결과가 없습니다.')),
      h('section', { class: 'card' }, h('h3', null, '개발 상황'),
        h('dl', { class: 'kv' },
          h('dt', null, '정의 파일'), h('dd', { class: 'mono' }, dev.has_def ? dev.def : '없음'),
          h('dt', null, '허용 도구'), h('dd', null, dev.tools ? `${dev.tools}개` : '등록 안 됨'),
          h('dt', null, '브랜치'), h('dd', { class: 'mono' }, dev.branch || '전용 브랜치 없음 (정의 파일 이력)')),
        h('h3', null, '최근 커밋'),
        dev.commits.length ? h('ul', { class: 'plain' }, dev.commits.map(c => h('li', null,
          h('button', { class: 'link mono', onclick: () => openCommit(c.h, dev.branch) }, c.h), h('span', { class: 'mono muted' }, ` ${c.at} `), c.s)))
          : h('p', { class: 'muted' }, '커밋이 없습니다.'))),
    h('section', { class: 'card' },
      h('div', { class: 'head' }, h('h3', null, `동작 상황 · 요청 ${shown.length}건`), h('label', { class: 'sr', for: 'filter' }, '상태로 거르기'), pick),
      h('div', { class: 'rows' }, shown.length ? shown.map(reqRow) : h('p', { class: 'muted' }, '해당하는 요청이 없습니다.'))));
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
  const m = location.hash.match(/^#\/agent(?:\/([\w-]+))?/);
  if (m && m[1]) S.agent = m[1];
  $('main').hidden = !!m; $('detail').hidden = !m;
  $('tab-main').toggleAttribute('aria-current', !m); $('tab-agent').toggleAttribute('aria-current', !!m);
  if (!S.state) return;
  if (m) renderDetail(true).catch(console.error); else { renderAgents(); renderFlow(); }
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
