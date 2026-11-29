# 이전 PC에서 실행: Claude Code 스킬·플러그인·MCP·설정을 zip 하나로 모은다.
# 사용법 (이전 PC PowerShell):
#   powershell -ExecutionPolicy Bypass -File export_claude_setup.ps1 [-ProjectDir "<00. Claude Agents 경로>"]
# 결과: 바탕화면\claude_setup_export_YYMMDD.zip
# 주의: MCP의 env 값(API 키·토큰)은 "***MASKED***"로 가린다. 키는 새 PC에서 직접 다시 넣는다.
param([string]$ProjectDir = "")

$ErrorActionPreference = "Continue"
$h = Join-Path $env:USERPROFILE ".claude"
$out = Join-Path $env:TEMP ("claude_setup_export_" + (Get-Date -Format "yyMMdd"))
if (Test-Path $out) { Remove-Item $out -Recurse -Force }
New-Item -ItemType Directory -Force $out | Out-Null

function Copy-IfExists($src, $dst) {
    if (Test-Path $src) {
        New-Item -ItemType Directory -Force (Split-Path $dst) | Out-Null
        Copy-Item $src $dst -Recurse -Force
        "  복사: $src"
    }
}

"[1] 사용자 설정"
foreach ($f in "settings.json", "settings.local.json", "CLAUDE.md", "keybindings.json") {
    Copy-IfExists (Join-Path $h $f) (Join-Path $out "user\$f")
}
foreach ($d in "skills", "agents", "commands", "output-styles", "hooks") {
    Copy-IfExists (Join-Path $h $d) (Join-Path $out "user\$d")
}

"[2] 플러그인 목록"
foreach ($f in "installed_plugins.json", "known_marketplaces.json", "config.json") {
    Copy-IfExists (Join-Path $h "plugins\$f") (Join-Path $out "plugins\$f")
}
if (Test-Path (Join-Path $h "plugins\marketplaces")) {
    (Get-ChildItem (Join-Path $h "plugins\marketplaces") -Directory | ForEach-Object Name) |
        Out-File (Join-Path $out "plugins\marketplace_dirs.txt") -Encoding utf8
}

"[3] MCP 서버 (~/.claude.json 에서 mcpServers만, env 값은 가림)"
$cj = Join-Path $env:USERPROFILE ".claude.json"
function Hide-Env($servers) {
    if ($null -eq $servers) { return $null }
    foreach ($s in $servers.PSObject.Properties) {
        foreach ($k in "env", "headers") {
            if ($s.Value.$k) { foreach ($e in $s.Value.$k.PSObject.Properties) { $e.Value = "***MASKED***" } }
        }
    }
    return $servers
}
if (Test-Path $cj) {
    $j = Get-Content $cj -Raw -Encoding utf8 | ConvertFrom-Json
    $mcp = [ordered]@{ user = (Hide-Env $j.mcpServers); projects = [ordered]@{} }
    if ($j.projects) {
        foreach ($p in $j.projects.PSObject.Properties) {
            if ($p.Value.mcpServers -and ($p.Value.mcpServers.PSObject.Properties | Measure-Object).Count -gt 0) {
                $mcp.projects[$p.Name] = Hide-Env $p.Value.mcpServers
            }
        }
    }
    $mcp | ConvertTo-Json -Depth 10 | Out-File (Join-Path $out "mcp_servers.json") -Encoding utf8
    "  저장: mcp_servers.json"
}

"[4] Claude Desktop 앱 MCP 설정 (있으면, env 값은 가림)"
$dc = Join-Path $env:APPDATA "Claude\claude_desktop_config.json"
if (Test-Path $dc) {
    $d = Get-Content $dc -Raw -Encoding utf8 | ConvertFrom-Json
    if ($d.mcpServers) { $d.mcpServers = Hide-Env $d.mcpServers }
    $d | ConvertTo-Json -Depth 10 | Out-File (Join-Path $out "claude_desktop_config.json") -Encoding utf8
    "  저장: claude_desktop_config.json"
}

"[5] 프로젝트 .claude 폴더 / .mcp.json"
if ($ProjectDir -and (Test-Path $ProjectDir)) {
    Copy-IfExists (Join-Path $ProjectDir ".claude") (Join-Path $out "project\.claude")
    Copy-IfExists (Join-Path $ProjectDir ".mcp.json") (Join-Path $out "project\.mcp.json")
}

"[6] 도구 버전"
$tools = foreach ($c in "claude", "node", "npm", "python", "uv", "git", "codex", "kicad-cli", "idf.py") {
    $p = (Get-Command $c -ErrorAction SilentlyContinue).Source
    "{0,-10} {1}" -f $c, $(if ($p) { $p } else { "(없음)" })
}
$tools | Out-File (Join-Path $out "tools.txt") -Encoding utf8
if (Get-Command claude -ErrorAction SilentlyContinue) {
    claude mcp list | Out-File (Join-Path $out "claude_mcp_list.txt") -Encoding utf8
    claude plugin list | Out-File (Join-Path $out "claude_plugin_list.txt") -Encoding utf8
}

$zip = Join-Path ([Environment]::GetFolderPath("Desktop")) ("claude_setup_export_" + (Get-Date -Format "yyMMdd") + ".zip")
Compress-Archive -Path "$out\*" -DestinationPath $zip -Force
""
"완료: $zip"
"이 zip을 새 PC의 '00. Claude Agents' 폴더에 넣어 주세요."
