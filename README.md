# Job Application Tracker

Automatically logs job applications from Gmail confirmation emails into a Google
Sheet (source of truth) mirrored to a local `applications.xlsx`. Includes a manual
CLI logger and flags low-confidence captures with the review marker.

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
1. Create a blank Google Sheet, rename the first tab to **Applications**.
2. Copy its ID from the URL: `.../spreadsheets/d/<ID>/edit`.
3. Paste it into `config.yaml` under `sheet_id`.

### 5. Schedule capture every 6 hours
Run this from the project root so `%CD%` resolves correctly:
```powershell
schtasks /Create /TN "JobTracker" /SC HOURLY /MO 6 /ST 08:00 ^
  /TR "\"%CD%\.venv\Scripts\python.exe\" -m src.capture"
```
All paths in the code resolve relative to the project, so the task does not depend
on a working directory.

## Usage
- **Automatic:** runs every 6 hours; nothing to do.
- **Run capture now:** `python -m src.capture`
- **Log manually:** `python -m src.log`
- **Review:** open the Google Sheet or `applications.xlsx`; fix any flagged rows in the
  `Review?` column; update the `Status` column as applications progress. Capture only
  appends, so your edits are never overwritten.

## Tests
```powershell
pytest -v
```
