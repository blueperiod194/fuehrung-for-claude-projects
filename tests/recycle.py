"""Direct deletion receipt for one local fixture. Never accept an existing file as input."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"bin"))
from common import Order, save
from media import Media

order = Order(Path(sys.argv[1]).resolve())
order.recheck()
if order.stopped:
    raise SystemExit("stop")
media = Media(order.log)
with media.create(".txt") as (path, stream):
    stream.write(b"order kit C11 disposable file\n")
print(f"created {path} {media.created[path]}", flush=True)
order.recheck()
try:
    media.delete(path)
except Exception as exc:
    save(order.log/"delete-test.log", f"{path} {exc} exists={path.exists()}\n", "a")
    raise
line = f"{path} exists={path.exists()}\n"
save(order.log/"delete-test.log", line, "a")
print(line)
assert not path.exists()
