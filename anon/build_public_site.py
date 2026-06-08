# /// script
# requires-python = ">=3.11"
# ///
"""Build the public, anonymized connection-candidates site.

Injects the anonymized rows into filter/site/template.html (replacing the
/*__DATA__*/[] placeholder) and writes site/index.html for deploy. Strips the
internal `_sentence` audit field and any residual swapcard/linkedin links.
"""
import json, re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TEMPLATE = ROOT / "filter" / "site" / "template.html"
DATA = ROOT / "anon" / "anon_data.json"
OUT_DIR = ROOT / "site"
OUT = OUT_DIR / "index.html"

rows = json.load(open(DATA))
for r in rows:
    r.pop("_sentence", None)
    r["swapcard"] = ""
    r["linkedin"] = ""

# hard guard: no http(s) URLs anywhere in the published data
blob = json.dumps(rows, ensure_ascii=False)
urls = re.findall(r"https?://\S+", blob)
assert not urls, f"URLs leaked into published data: {urls[:5]}"

tpl = TEMPLATE.read_text(encoding="utf-8")
payload = json.dumps(rows, ensure_ascii=False)
assert "/*__DATA__*/[]" in tpl, "data placeholder not found in template"
html = tpl.replace("/*__DATA__*/[]", payload)

# inject the real classification + research prompts so visitors can read them
prompts = json.load(open(ROOT / "anon" / "prompts.json"))
assert "/*__PROMPTS__*/{}" in html, "prompts placeholder not found in template"
html = html.replace("/*__PROMPTS__*/{}", json.dumps(prompts, ensure_ascii=False))

OUT_DIR.mkdir(parents=True, exist_ok=True)
OUT.write_text(html, encoding="utf-8")
print(f"wrote {OUT}  ({OUT.stat().st_size/1024:.0f} KB, {len(rows)} profiles)")
