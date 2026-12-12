import getpass
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from app.auth import hash_password  # noqa: E402

password = getpass.getpass("Dashboard password: ")
if len(password) < 12:
    sys.exit("Use at least 12 characters")
if getpass.getpass("Again: ") != password:
    sys.exit("Passwords do not match")
print(hash_password(password))