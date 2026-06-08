# run_newsrun.ps1 — NewsRun Market & Rates automated daily run
#
# HOW TO USE
#   1. Edit $VenvPath below if your venv is not at %USERPROFILE%\.venv.
#   2. Set up Windows Task Scheduler to run this script at 16:32 KST on weekdays.
#      See PROTOCOL.md > Part 5 (English) or PROTOCOL_KO.md > Part 5 (한국어).
#
# TASK SCHEDULER ACTION
#   Program:   powershell.exe
#   Arguments: -ExecutionPolicy Bypass -File "C:\...\scripts\run_newsrun.ps1"
#
# 사용 방법
#   1. 아래 $VenvPath, $ProjectPath를 본인 경로로 수정합니다.
#   2. PROTOCOL_KO.md > Part 5를 참고하여 작업 스케줄러를 16:32 KST로 설정합니다.

# ── EDIT THESE TWO LINES / 아래 두 줄을 본인 경로로 수정하세요 ─────────────
$VenvPath    = "$env:USERPROFILE\.venv"
$ProjectPath = Split-Path $PSScriptRoot -Parent
# ────────────────────────────────────────────────────────────────────────────

# Load .env from project root (same file the Python pipeline reads)
$envFile = "$ProjectPath\.env"
if (Test-Path $envFile) {
    Get-Content $envFile | Where-Object { $_ -match '^\s*\w' } | ForEach-Object {
        $parts = $_ -split '=', 2
        if ($parts.Count -eq 2) {
            $k = $parts[0].Trim(); $v = $parts[1].Trim()
            if (-not [System.Environment]::GetEnvironmentVariable($k)) {
                [System.Environment]::SetEnvironmentVariable($k, $v)
            }
        }
    }
}

# ── FAILURE ALERT / 실패 알림 ────────────────────────────────────────────────
# Set NEWSRUN_ALERT_EMAIL in your .env file to receive an Outlook email on failure.
# .env 파일에 NEWSRUN_ALERT_EMAIL을 설정하면 실행 실패 시 이메일 알림을 받습니다.
$AlertTo = $env:NEWSRUN_ALERT_EMAIL
# ────────────────────────────────────────────────────────────────────────────

$LogDir  = "$ProjectPath\logs"
$Date    = Get-Date -Format "yyyyMMdd"
$LogFile = "$LogDir\newsrun_$Date.log"

if (-not (Test-Path $LogDir)) {
    New-Item -ItemType Directory -Path $LogDir | Out-Null
}

function Write-Log {
    param([string]$Message)
    $timestamp = Get-Date -Format "yyyy-MM-dd HH:mm:ss"
    $line = "[$timestamp] $Message"
    $line | Tee-Object -Append -FilePath $LogFile
}

function Send-FailureAlert {
    param([string]$Reason)
    if (-not $AlertTo) { return }
    try {
        $outlook = New-Object -ComObject Outlook.Application
        $mail    = $outlook.CreateItem(0)
        $mail.To      = $AlertTo
        $mail.Subject = "[NEWSRUN ALERT] Daily run failed — $Date"
        $mail.Body    = "The scheduled newsrun failed on $Date.`n`nReason: $Reason`n`nLog: $LogFile`n`nRe-run manually if needed:`n  newsrun --date today --open"
        $mail.Send()
        Write-Log "Failure alert sent to $AlertTo"
    } catch {
        Write-Log "WARNING: Could not send failure alert — $_"
    }
}

Write-Log "Starting daily run"

$newsrunExe = "$VenvPath\Scripts\newsrun.exe"

if (-not (Test-Path $newsrunExe)) {
    $msg = "newsrun.exe not found at $newsrunExe — check venv path and package install."
    Write-Log "ERROR: $msg"
    Send-FailureAlert $msg
    exit 1
}

& $newsrunExe --date today 2>&1 | Tee-Object -Append -FilePath $LogFile

if ($LASTEXITCODE -eq 0) {
    Write-Log "Completed successfully."
} else {
    $msg = "newsrun exited with code $LASTEXITCODE — check the Warnings sheet in the output workbook."
    Write-Log "FAILED: $msg"
    Send-FailureAlert $msg
}
