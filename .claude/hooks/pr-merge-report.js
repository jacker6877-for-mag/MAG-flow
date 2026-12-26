// PostToolUse hook: 한 세션에서 `gh pr merge`가 2번 이상 실행되면 에이전트별 완료 보고서 작성을 지시한다.
const fs = require('fs');
const os = require('os');
const path = require('path');

let input = '';
process.stdin.on('data', (d) => (input += d));
process.stdin.on('end', () => {
  let ev;
  try { ev = JSON.parse(input); } catch { return; }
  const cmd = (ev.tool_input && ev.tool_input.command) || '';
  const merges = (cmd.match(/\bgh\s+pr\s+merge\b/g) || []).length;
  if (!merges) return;

  const file = path.join(os.tmpdir(), `pr-merge-count-${String(ev.session_id || 'x').replace(/[^\w-]/g, '')}`);
  let count = 0;
  try { count = parseInt(fs.readFileSync(file, 'utf8'), 10) || 0; } catch {}
  count += merges;
  fs.writeFileSync(file, String(count));
  if (count < 2) return;

  process.stdout.write(JSON.stringify({
    hookSpecificOutput: {
      hookEventName: 'PostToolUse',
      additionalContext:
        `이 세션에서 PR ${count}개의 병합이 실행됐다. 요청된 병합을 모두 마친 뒤, 이 세션에서 병합한 PR마다 ` +
        `에이전트 완료 보고서를 docs/reports/<PR번호>-<브랜치>.md 로 쓴다(이미 있으면 건너뜀). ` +
        `자료는 그 PR의 커밋·diff와 claude-mem mem-search(프로젝트 "00. Claude Agents", 그 브랜치와 작업 기간으로 한정)만 쓴다. ` +
        `claude-mem:timeline-report는 프로젝트 전체를 읽으므로 실행하지 않는다. ` +
        `내용: 목표, 만든 것, 검증 결과(판정·수치), 실패했다 고친 것, 남은 한계. 한국어, 한 쪽 이내.`,
    },
  }));
});
