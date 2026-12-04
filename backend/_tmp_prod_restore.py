from pathlib import Path
import re
import subprocess
import sys

dump = Path(__file__).with_name("admissionteam_backup.dump")
text = Path(
    r"C:\Users\HP\.cursor\projects\c-Users-HP-OneDrive-Documents-AdmissionTeam\terminals\223542.txt"
).read_text(encoding="utf-8", errors="replace")
match = re.search(r"postgresql://[^\s]+", text)
if not match:
    raise SystemExit("no url")
if not dump.exists():
    raise SystemExit("dump missing")

cmd = [
    r"C:\Program Files\PostgreSQL\18\bin\pg_restore.exe",
    "--no-owner",
    "--no-acl",
    "--clean",
    "--if-exists",
    "--dbname",
    match.group(0),
    str(dump),
]
print("starting restore", dump.name, dump.stat().st_size)
completed = subprocess.run(cmd, capture_output=True, text=True)
Path(__file__).with_name("_tmp_prod_restore.log").write_text(
    (completed.stdout or "") + "\n" + (completed.stderr or ""),
    encoding="utf-8",
    errors="replace",
)
print("exit", completed.returncode)
print("stderr_lines", len((completed.stderr or "").splitlines()))
sys.exit(0)
