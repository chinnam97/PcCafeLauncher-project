<#
.SYNOPSIS
  Codex 를 MCP 서버로 실행/점검 (상호협의 연동용).

.DESCRIPTION
  Claude 데스크톱은 보통 이 서버를 config 의 command 로 직접 띄우므로 평소엔 이 스크립트가 필요 없다.
  이 스크립트는 (1) codex 설치/로그인 확인, (2) MCP Inspector 로 도구(codex, codex-reply) 노출을 눈으로 검증할 때 쓴다.

.USAGE
  powershell -ExecutionPolicy Bypass -File scripts\codex-mcp-server.ps1            # 서버만 실행(stdio)
  powershell -ExecutionPolicy Bypass -File scripts\codex-mcp-server.ps1 -Inspect   # Inspector 로 점검(npx 필요)
#>

[CmdletBinding()]
param([switch]$Inspect)
$ErrorActionPreference = 'Stop'
try { [Console]::OutputEncoding = [Text.UTF8Encoding]::new() } catch {}

if (-not (Get-Command codex -ErrorAction SilentlyContinue)) {
    Write-Host "[X] codex CLI 를 찾을 수 없습니다. 먼저 설치/로그인하세요." -ForegroundColor Red
    exit 1
}
Write-Host "[OK] codex: $(codex --version)" -ForegroundColor Green
Write-Host "[i] 인증은 %USERPROFILE%\.codex 의 ChatGPT 플랜 로그인을 공유합니다 (API 키 불필요)." -ForegroundColor Yellow

if ($Inspect) {
    Write-Host "MCP Inspector 로 codex/codex-reply 도구를 점검합니다 (브라우저가 열립니다)..." -ForegroundColor Cyan
    npx @modelcontextprotocol/inspector codex mcp-server
} else {
    Write-Host "Codex MCP 서버를 stdio 로 시작합니다. (Ctrl+C 로 종료)" -ForegroundColor Cyan
    codex mcp-server
}
