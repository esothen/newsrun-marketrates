# PROTOCOL.md — Setup & Daily Operating Procedure

> **한국어 안내:** [PROTOCOL_KO.md](PROTOCOL_KO.md)

This document covers everything needed to install and operate the newsrun-market-rates pipeline from scratch. It assumes Windows 10/11 as the primary platform. A macOS section is provided at the end.

---

## Part 1 — First-time Setup (Windows)

### 1.1 Install Python

1. Go to **https://www.python.org/downloads/** and download the latest **Python 3.11+** installer (Windows installer, 64-bit).
2. Run the installer. **Check "Add Python to PATH"** on the first screen before clicking Install.
3. Verify the installation by opening a new PowerShell window and running:
   ```powershell
   python --version
   ```
   You should see `Python 3.11.x` or higher.

### 1.2 Clone the repository

If you have Git installed:
```powershell
cd "$env:USERPROFILE\Documents"
git clone https://github.com/esothen/newsrun-marketrates.git
cd newsrun-marketrates
```

If you do not have Git, download the ZIP from GitHub (Code → Download ZIP), extract it, and navigate into the folder in PowerShell.

### 1.3 Create a virtual environment

A virtual environment keeps this project's packages isolated from other Python projects on your machine.

```powershell
python -m venv "$env:USERPROFILE\.venv"
```

This creates the environment at `C:\Users\<YourName>\.venv`. You can choose any path you prefer.

### 1.4 Install the package

```powershell
& "$env:USERPROFILE\.venv\Scripts\pip.exe" install -e "C:\Users\$env:USERNAME\Documents\newsrun-marketrates"
```

This installs the `newsrun` command and all dependencies. The `-e` flag means edits to the source code take effect immediately without reinstalling.

Verify it installed correctly:
```powershell
& "$env:USERPROFILE\.venv\Scripts\newsrun.exe" --help
```

### 1.5 Get your API keys

You need two free API keys.

#### FRED API key (US Treasury rates)

1. Go to **https://fred.stlouisfed.org/docs/api/api_key.html**
2. Click **"Request an API Key"** and create a free account.
3. Once logged in, your API key is shown immediately. Copy it.

#### data.go.kr service key (KOSPI / KOSDAQ historical data)

1. Go to **https://www.data.go.kr** and create a free account (회원가입).
2. Search for **"금융위원회_지수시세정보"**.
3. Click the result, then click **"활용신청"** (Apply for use).
4. Fill in the usage purpose form (any description is fine) and submit.
5. Approval is instant. Go to **마이페이지 → 데이터 활용 → 개발계정** and copy your **일반 인증키 (Decoding)**.

> **Note:** The data.go.kr key is used only when running `--date <past-date>` for KOSPI/KOSDAQ backfill. Same-day runs work without it (KOFIA FreeSIS is used instead).

### 1.6 Configure environment variables

Copy `.env.example` to `.env` in the project root:

```powershell
copy "$env:USERPROFILE\Documents\newsrun-marketrates\.env.example" "$env:USERPROFILE\Documents\newsrun-marketrates\.env"
```

Open `.env` in any text editor and fill in your values:

```
FRED_API_KEY=your_fred_key_here
DATA_GO_KR_SERVICE_KEY=your_data_go_kr_key_here
NEWSRUN_OUTPUT_DIR=C:\Users\<YourName>\Documents\newsrun-marketrates\output
NEWSRUN_RAW_DIR=C:\Users\<YourName>\Documents\newsrun-marketrates\raw
```

Replace `<YourName>` with your actual Windows username.

> The `.env` file is listed in `.gitignore` and will never be committed to GitHub. Your keys stay on your machine.

### 1.7 Verify the setup

Run a backfill test for a known past date:

```powershell
& "$env:USERPROFILE\.venv\Scripts\newsrun.exe" --date 2026-06-02 --open
```

Expected output:
```
NewsRun Market & Rates pipeline complete
Output workbook: ...\output\NewsRun_MarketRates_20260602.xlsx
Rows: 16
Statuses: OK=3, STALE=13
```

The STALE statuses are expected for a past date — they indicate historical data, not an error.

If you see `Rows: 16` and no `MISSING` entries, setup is complete.

---

## Part 2 — Daily Operation

### 2.1 Standard daily run

The automated Task Scheduler script runs at **16:32 KST**. At that time KOSPI/KOSDAQ, bond quotes, and FX are fully settled; financial bond rows (금융채 AAA) will use the **previous business day** and appear in the Warnings sheet — this is expected. For fully-settled financial bond data, run manually after **18:00 KST**:

```powershell
& "$env:USERPROFILE\.venv\Scripts\newsrun.exe" --date today --open
```

**Expected output on a clean run:**
```
NewsRun Market & Rates pipeline complete
Rows: 16
Statuses: OK=16
Warnings: none
```

### 2.2 Timing reference

| Source | Data settles | Notes |
|---|---|---|
| KOSPI / KOSDAQ | 15:30 KST | Market close |
| KTB / Corp bond quotes | 16:30 KST | KOFIA final quote |
| Financial Bond AAA | 18:00 KST | KOFIA valuation |
| SMBS FX | 09:00 KST | Morning fix rate |
| FRED US Treasuries | ~06:30 KST next day | H.15 releases ~4:15 PM ET = ~06:15 KST |

The automated run at 16:32 is designed to capture all settled sources except financial bonds, which use the previous business day and are flagged in the Warnings sheet.

### 2.3 Reviewing the output

Open the workbook and check these three sheets:

1. **`Newsrun_Market&Rates`** — the formatted table. This is what goes into the newsrun document.
2. **`Warnings`** — any rows requiring human review. Check this every run.
3. **`RunSummary`** — quick sanity check. Total rows should be 16.

### 2.4 Understanding status codes

| Status | Meaning | Action |
|---|---|---|
| `OK` | Data is fresh and within normal movement range | None |
| `STALE` | Source date is earlier than expected | Normal on holidays and backfill runs. Investigate if unexpected. |
| `MISSING` | Value not found in source response | Check `raw/YYYYMMDD/` for the saved response. May need manual entry. |
| `MANUAL_CHECK` | Movement exceeds threshold (>5% equity, >30bp rate, >3% FX) | Verify against source website before using. |
| `SOURCE_ERROR` | Source request failed entirely | Check internet/VPN. Source website may be down. |

### 2.5 Copying into the newsrun document

The `Newsrun_Market&Rates` sheet is formatted to match the team's standard template. Copy the relevant cells directly into the newsrun document.

---

## Part 3 — Backfilling a Past Date

To retrieve data for a date you missed:

```powershell
& "$env:USERPROFILE\.venv\Scripts\newsrun.exe" --date 2026-06-02 --open
```

All 16 instruments support historical backfill:

| Source | Backfill behaviour |
|---|---|
| KOSPI / KOSDAQ | Fetches from data.go.kr (2020-01-01+) |
| KTB / Corp / Financial bonds | Fetches the specific date from KOFIA XML |
| SMBS FX | Fetches the specific date via tr_date param |
| FRED US Treasuries | Caps the series at observation_end = report date |

All backfill rows will show `STALE` status (the data is older than today — this is correct and expected).

---

## Part 4 — Troubleshooting

### The `newsrun` command is not found

The command needs your venv on PATH. Either:

- Call it with the full path: `& "$env:USERPROFILE\.venv\Scripts\newsrun.exe" --date today`
- Or add the venv Scripts folder to your PATH permanently.

### A source shows `SOURCE_ERROR`

1. Check your internet connection.
2. Check whether the source website is accessible manually (URLs in README).
3. If it's a timeout, try again — Korean financial sites occasionally have brief downtime.
4. Check `raw/YYYYMMDD/` — if a file exists, the request succeeded but parsing failed. Open it and compare to the expected format.

### A row shows `MISSING`

1. Open `raw/YYYYMMDD/` and find the relevant source file.
2. Open it and check whether the expected data is present.
3. If the raw file looks correct, the parser may have encountered an unexpected format change. Report to the pipeline maintainer.
4. Enter the value manually for today's newsrun if the deadline is approaching.

### FRED data is one day behind Korean data

This is expected and correct. FRED H.15 releases ~4:15 PM Eastern time covering the prior US business day. The `source_date` field in RawData records which date's data was used.

### data.go.kr key not working

- Confirm the key is the **일반 인증키 (Decoding)** version, not the Encoding version.
- Confirm there is no extra whitespace in your `.env` file.
- data.go.kr keys sometimes take a few minutes to activate after first issuance.

---

## Part 5 — Automated Scheduling (Windows Task Scheduler)

The `scripts/run_newsrun.ps1` script is designed for unattended daily execution.

### 5.1 Edit the script

Open `scripts\run_newsrun.ps1` in a text editor and set your venv path:

```powershell
$VenvPath = "$env:USERPROFILE\.venv"
```

`$ProjectPath` is set automatically from the script's location — no need to edit it.

**Optional — failure alerting:** Add `NEWSRUN_ALERT_EMAIL` to your `.env` file to receive an Outlook email whenever the scheduled run fails. The script reads this automatically from `.env` at runtime.

```
NEWSRUN_ALERT_EMAIL=you@firm.com
```

This uses your existing Outlook installation (no SMTP credentials needed). Outlook must be running at the time the task fires.

### 5.2 Create the scheduled task

1. Open **Task Scheduler** (search in Start menu).
2. Click **"Create Basic Task…"** in the right panel.
3. **Name:** `NewsRun Market & Rates`
4. **Trigger:** Daily
5. **Start time:** `16:32:00` — ensure your system clock is set to KST (UTC+9).
6. **Action:** Start a program
   - **Program:** `powershell.exe`
   - **Arguments:** `-ExecutionPolicy Bypass -File "C:\Users\<YourName>\Documents\newsrun-marketrates\scripts\run_newsrun.ps1"`
7. Click Finish.

### 5.3 Set it to run on weekdays only

After creating the task:

1. Find `NewsRun Market & Rates` in Task Scheduler Library, right-click → **Properties**.
2. Go to the **Triggers** tab, select the trigger, click **Edit**.
3. Under **Advanced settings**, check **"Repeat task every"** — leave unchecked.
4. In the **Weekly** section (change from Daily to Weekly if needed): check Mon–Fri only.

### 5.4 Run as the correct user

Under **General** tab → **Security options**, ensure it is set to **"Run only when user is logged on"** (simplest option — the task runs in your session with access to your `.env` file and venv).

### 5.5 Check run logs

After a scheduled run, logs are written to `logs\newsrun_YYYYMMDD.log` in the project folder.

---

## Part 6 — macOS Setup

The pipeline works on macOS with minor differences.

### 6.1 Install Python

Option A — Homebrew (recommended):
```bash
brew install python3
```

Option B — Download from python.org (same as Windows, choose the macOS package).

Verify:
```bash
python3 --version
```

### 6.2 Clone and set up

```bash
cd ~/Documents
git clone https://github.com/esothen/newsrun-marketrates.git
cd newsrun-marketrates

python3 -m venv ~/.venv
source ~/.venv/bin/activate
pip install -e .
```

### 6.3 Configure environment variables

macOS uses the same `.env` approach:

```bash
cp .env.example .env
# Edit .env with your preferred editor
nano .env
```

Fill in the same four values (use `/` path separators):
```
FRED_API_KEY=your_fred_key_here
DATA_GO_KR_SERVICE_KEY=your_data_go_kr_key_here
NEWSRUN_OUTPUT_DIR=/Users/<YourName>/Documents/newsrun-marketrates/output
NEWSRUN_RAW_DIR=/Users/<YourName>/Documents/newsrun-marketrates/raw
```

### 6.4 Run

With the venv active (`source ~/.venv/bin/activate`):
```bash
newsrun --date today
```

The `--open` flag is Windows-only (uses `os.startfile`). On macOS, open the output file manually:
```bash
open output/NewsRun_MarketRates_$(date +%Y%m%d).xlsx
```

### 6.5 Automated scheduling on macOS

Use **launchd** (macOS equivalent of Task Scheduler). Create a plist file at `~/Library/LaunchAgents/com.newsrun.daily.plist`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN"
  "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>Label</key>
  <string>com.newsrun.daily</string>
  <key>ProgramArguments</key>
  <array>
    <string>/Users/<YourName>/.venv/bin/newsrun</string>
    <string>--date</string>
    <string>today</string>
  </array>
  <key>StartCalendarInterval</key>
  <dict>
    <key>Hour</key>
    <integer>16</integer>
    <key>Minute</key>
    <integer>32</integer>
  </dict>
  <key>StandardOutPath</key>
  <string>/Users/<YourName>/Documents/newsrun-marketrates/logs/newsrun.log</string>
  <key>StandardErrorPath</key>
  <string>/Users/<YourName>/Documents/newsrun-marketrates/logs/newsrun_err.log</string>
</dict>
</plist>
```

Load it:
```bash
launchctl load ~/Library/LaunchAgents/com.newsrun.daily.plist
```

---

## Change log

| Date | Change |
|---|---|
| 2026-06-08 | Full rewrite — complete setup guide, macOS section, Task Scheduler |
| 2026-06-08 | Task Scheduler configured and live on primary machine (18:00 KST Mon–Fri) |
| 2026-06-08 | Schedule updated to 16:32 KST; added Outlook failure alerting ($AlertTo) |
