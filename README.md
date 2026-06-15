# Job Application Tracker

Automatically logs job applications from Gmail confirmation emails into a Google
Sheet (source of truth) mirrored to a local `applications.xlsx`. Includes a manual
CLI logger and flags low-confidence captures with the review marker.

Each email is classified into a **Status**: `Applied`, `Incomplete` (started but not
submitted), `Message` (employer outreach), or `Applied (bulk)`. Follow-up emails are
detected too — a rejection / interview / offer updates the **Status** of the matching
application row (matched by company; rows with no company, e.g. Indeed, can't be
auto-matched). Job alerts, invitations, and marketing are ignored.

## One-time setup

### 1. Install
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

### 2. Google Cloud (Gmail + Sheets API)
1. Go to https://console.cloud.google.com/ -> create a project.
2. APIs & Services -> Enable APIs -> enable **Gmail API** and **Google Sheets API**.
3. APIs & Services -> OAuth consent screen -> External -> add yourself as a Test User.
4. Credentials -> Create Credentials -> OAuth client ID -> **Desktop app**.
5. Download the JSON, rename it to `credentials.json`, place it in this folder.

### 3. Authorize
```powershell
python -m src.auth
```
A browser opens - approve access. This creates `token.json` (cached, no more logins).

### 4. Create the Google Sheet
1. Copy the template: `cp config.example.yaml config.yaml` (config.yaml is gitignored).
2. Create a blank Google Sheet, rename the first tab to **Applications**.
3. Copy its ID from the URL: `.../spreadsheets/d/<ID>/edit`.
4. Paste it into `config.yaml` under `sheet_id`.

### 5. (Optional) Schedule capture every 6 hours
By default the tracker is **manual** — you run `python -m src.capture` whenever you
want. To instead run it automatically, register a Windows scheduled task that runs
silently (via `pythonw`) at 00:00, 06:00, 12:00, and 18:00, from the project root:
```powershell
$exe = "$PWD\.venv\Scripts\pythonw.exe"
$action = New-ScheduledTaskAction -Execute $exe -Argument "-m src.capture" -WorkingDirectory "$PWD"
$triggers = @(
  New-ScheduledTaskTrigger -Daily -At 6:00AM
  New-ScheduledTaskTrigger -Daily -At 12:00PM
  New-ScheduledTaskTrigger -Daily -At 6:00PM
  New-ScheduledTaskTrigger -Daily -At 12:00AM
)
$settings = New-ScheduledTaskSettingsSet -StartWhenAvailable
Register-ScheduledTask -TaskName "JobTracker" -Action $action -Trigger $triggers -Settings $settings -Force
```
`-WorkingDirectory` is required so `-m src.capture` can import the `src` package.
The task runs only while you're logged in.

- **Run it now (test):** `Start-ScheduledTask -TaskName "JobTracker"`
- **Check last result:** `Get-ScheduledTaskInfo -TaskName "JobTracker"` (LastTaskResult 0 = ok)
- **Remove it:** `Unregister-ScheduledTask -TaskName "JobTracker" -Confirm:$false`

## Usage
- **Check mail now (manual, default):** `python -m src.capture`
- **Log an application by hand:** `python -m src.log`
- **Automatic (optional):** set up the scheduled task in step 5 above.
- **Review:** open the Google Sheet or `applications.xlsx`; fix any flagged rows in the
  `Review?` column; update the `Status` column as applications progress. Capture only
  appends, so your edits are never overwritten.

## Tests
```powershell
pytest -v
```
