<#
.SYNOPSIS
   Fix PostgreSQL‑18 service configuration, restart it, verify connectivity,
   delete the dummy school record, and run the BoardingEdu migration.

   Run this script **as Administrator** from the AdmissionTeam root folder:
   C:\Users\HP\OneDrive\Documents\AdmissionTeam
#>

# -------------------------------------------------
# 1️⃣ Identify the data directory the service uses
# -------------------------------------------------
Write-Host "`n=== 1️⃣ Identify PostgreSQL data directory ===`n" -ForegroundColor Cyan
$svcPath = (Get-ItemProperty -Path "HKLM:\SYSTEM\CurrentControlSet\Services\postgresql-x64-18" -Name ImagePath).ImagePath
Write-Host "Service ImagePath:`n$svcPath`n"
if ($svcPath -match '-D\s+\"?([^\"\\s]+)\"?') {
    $dataDir = $Matches[1]
    Write-Host "Detected data directory: $dataDir`n"
} else {
    Write-Error "Could not parse data directory from ImagePath. Abort."
    exit 1
}

# -------------------------------------------------
# 2️⃣ Ensure postgresql.conf has correct settings
# -------------------------------------------------
$confPath = Join-Path $dataDir "postgresql.conf"
Write-Host "`n=== 2️⃣ Edit postgresql.conf ===`n" -ForegroundColor Cyan
Write-Host "Opening $confPath for edit…"
notepad $confPath
# After closing Notepad, make sure the following lines are UNCOMMENTED:
#   listen_addresses = '*'
#   port = 5432

# -------------------------------------------------
# 3️⃣ Restart the PostgreSQL service
# -------------------------------------------------
Write-Host "`n=== 3️⃣ Restart PostgreSQL service ===`n" -ForegroundColor Cyan
Write-Host "Stopping service…" -NoNewline
net stop postgresql-x64-18 | Out-Null
Write-Host " ✅"
Write-Host "Starting service…" -NoNewline
net start postgresql-x64-18 | Out-Null
Write-Host " ✅"

# -------------------------------------------------
# 4️⃣ Verify the server is listening on 5432
# -------------------------------------------------
Write-Host "`n=== 4️⃣ Verify listening port ===`n" -ForegroundColor Cyan
$listen = netstat -ano | Select-String -Pattern ":5432.*LISTENING"
if ($listen) {
    Write-Host "Port 5432 is LISTENING:" -ForegroundColor Green
    $listen
} else {
    Write-Error "Port 5432 is NOT listening. Check previous steps (conf file, service restart, firewall)."
    exit 1
}

# -------------------------------------------------
# 5️⃣ Quick pg_isready sanity check
# -------------------------------------------------
Write-Host "`n=== 5️⃣ pg_isready sanity check ===`n" -ForegroundColor Cyan
$pgIsReady = & "C:\Program Files\PostgreSQL\18\bin\pg_isready.exe" -p 5432 -d admissionteam_db -U postgres 2>&1
Write-Host $pgIsReady
if ($pgIsReady -notmatch "accepting connections") {
    Write-Error "pg_isready failed – DB still unreachable."
    exit 1
}

# -------------------------------------------------
# 6️⃣ Delete dummy school record (if any)
# -------------------------------------------------
Write-Host "`n=== 6️⃣ Delete dummy school record ===`n" -ForegroundColor Cyan
$delCmd = @"
from apps.schools.models import School
dummy = School.objects.filter(school_name__icontains='dummy').first()
print('Deleted' if dummy and dummy.delete() else 'No dummy record found')
"@
& python .\backend\manage.py shell -c "$delCmd"

# -------------------------------------------------
# 7️⃣ Dry‑run the BoardingEdu import
# -------------------------------------------------
Write-Host "`n=== 7️⃣ Dry‑run import ===`n" -ForegroundColor Cyan
& python .\backend\manage.py import_boardingedu `
    --source-data "$(Resolve-Path .\boarding_schools.json)" `
    --dry-run `
    --print-json

# -------------------------------------------------
# 8️⃣ Real import (run after dry‑run is clean)
# -------------------------------------------------
Write-Host "`n=== 8️⃣ Real import ===`n" -ForegroundColor Cyan
& python .\backend\manage.py import_boardingedu `
    --source-data "$(Resolve-Path .\boarding_schools.json)" `
    --delete-dummy

# -------------------------------------------------
# 9️⃣ Open migration report (if created)
# -------------------------------------------------
$reportPath = Join-Path $env:USERPROFILE ".gemini\antigravity\brain\9e953510-fcd3-4c4b-9299-7db5d5f14e81\boardingedu_migration_report.md"
if (Test-Path $reportPath) {
    Write-Host "`n=== 9️⃣ Opening migration report ===`n" -ForegroundColor Cyan
    notepad $reportPath
} else {
    Write-Host "`nReport not found – it will be generated after a successful import."
}