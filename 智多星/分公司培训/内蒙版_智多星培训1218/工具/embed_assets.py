import base64
import re
from pathlib import Path

root = Path(__file__).resolve().parent.parent
html_path = root / "演示稿" / "内蒙版_演示稿.html"
asset_dir = root / "素材"

html = html_path.read_text(encoding="utf-8")
names = sorted(set(re.findall(r"\.\./素材/([^\"')]+)", html)))
print("referenced:", len(names))

for name in names:
    path = asset_dir / name
    mime = "image/png"
    b64 = base64.b64encode(path.read_bytes()).decode("ascii")
    uri = f"data:{mime};base64,{b64}"
    html = html.replace(f"../素材/{name}", uri)
    print("embedded", name, f"{path.stat().st_size // 1024}KB")

html_path.write_text(html, encoding="utf-8")
print("done, html size:", html_path.stat().st_size // 1024, "KB")
