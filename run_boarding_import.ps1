# run_boarding_import.ps1
# -------------------------------------------------
# 1️⃣ Change to the project root (optional – you can also run
#    the script from any folder if you give the full path)
# -------------------------------------------------
Set-Location "C:\Users\HP\OneDrive\Documents\AdmissionTeam"

# -------------------------------------------------
# 2️⃣ Run the import in dry‑run mode and print JSON report
# -------------------------------------------------
python .\backend\manage.py import_boardingedu `
    --source-data (Resolve-Path .\boarding_schools.json) `
    --dry-run `
    --print-json

# -------------------------------------------------
# 3️⃣ If the dry‑run looks good, uncomment the next block
#    to perform the real import (removes dummy school first)
# -------------------------------------------------
# python .\backend\manage.py import_boardingedu `
#     --source-data (Resolve-Path .\boarding_schools.json) `
#     --delete-dummy