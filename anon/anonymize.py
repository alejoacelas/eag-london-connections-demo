# /// script
# requires-python = ">=3.11"
# dependencies = ["httpx"]
# ///
"""Two-stage identity anonymization for the EAG London connection-candidates site.

Stage 1  (summarize): collapse a real attendee profile into ONE detailed sentence
          that carries the professional "shape" but contains NO personally
          identifying information (no person/org/product names, no URLs, no emails).
Stage 2  (reconstruct): from that PII-free sentence alone, invent a fully fictional
          attendee and regenerate every displayed free-text field.

The PII-free sentence is the only bridge between the real person and the published
profile, so the published profile cannot carry identity through.

Usage:
  uv run anon/anonymize.py --limit 5            # sample
  uv run anon/anonymize.py                      # full run (all flagged rows)
  uv run anon/anonymize.py --concurrency 14
"""
from __future__ import annotations

import argparse
import asyncio
import json
import os
import re
import sys
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "filter" / "site" / "data.json"
OUT = ROOT / "anon" / "anon_data.json"
MODEL = os.environ.get("ANON_MODEL", "google/gemini-2.5-flash")
API = "https://openrouter.ai/api/v1/chat/completions"

FLAG_LABELS = {
    "power_user": "uses AI to improve their own work or help others adopt AI",
    "ai_demand": "wants to use AI better in day-to-day work",
    "strategy": "leads a resourced org and could steer priorities / authorize an AI-uplift hire",
    "coach": "works as a coach, mentor, advisor, or people-developer",
    "security_compliance": "works around AI/data risk, compliance, legal/regulatory, privacy, or security",
}

# Fields preserved verbatim from the source (structural, low-identifying).
KEEP = ["id", "row_index", "country", "career_stage", "seeking_work", "recruitment", "flags"]


def load_key() -> str:
    env = Path.home() / ".config" / "credentials" / ".env"
    for line in env.read_text().splitlines():
        if line.startswith("OPENROUTER_API_KEY="):
            return line.split("=", 1)[1].strip().strip('"').strip("'")
    raise SystemExit("OPENROUTER_API_KEY not found in ~/.config/credentials/.env")


def active_flags(row) -> list[str]:
    f = row.get("flags") or {}
    return [s for s in FLAG_LABELS if f.get(s)]


def stage1_prompt(row) -> str:
    works = "; ".join(
        f"{w.get('title','')} ({w.get('note','')})" for w in (row.get("pieces_of_work") or [])
    )
    profile = {
        "job_title": row.get("job_title", ""),
        "organization": row.get("company", ""),
        "country": row.get("country", ""),
        "career_stage": row.get("career_stage", ""),
        "biography": row.get("biography", ""),
        "how_i_can_help_others": row.get("how_i_can_help_others", ""),
        "how_others_can_help_me": row.get("how_others_can_help_me", ""),
        "research_summary": row.get("research_summary", ""),
        "pieces_of_work": works,
        "roles_at_conference": [FLAG_LABELS[s] for s in active_flags(row)],
    }
    return (
        "You are an anonymization step. Read this real conference attendee profile and write "
        "ONE long, detailed sentence that captures their professional identity: seniority, field, "
        "the TYPE of organization they work in (generic, e.g. 'a mid-sized AI-policy nonprofit' — "
        "never the real name), their skills, and what they offer and seek at an AI-safety / "
        "effective-altruism conference.\n\n"
        "HARD RULES for the sentence:\n"
        "- NO person names, NO organization names, NO product/project names, NO university names.\n"
        "- NO URLs, NO emails, NO social handles.\n"
        "- NO unique, googleable details (no award names, no specific paper titles, no rare job combos "
        "that would single one person out).\n"
        "- Keep it abstract enough that dozens of people could match it, but specific enough to later "
        "regenerate a realistic profile in the same field.\n\n"
        f"PROFILE:\n{json.dumps(profile, ensure_ascii=False, indent=1)}\n\n"
        "Output ONLY the sentence, nothing else."
    )


def stage2_prompt(row, sentence: str) -> str:
    flags = active_flags(row)
    excerpt_keys = json.dumps(flags)
    return (
        "Invent a completely fictional attendee of EA Global London (an AI-safety / effective-altruism "
        "conference) who matches this one-sentence description. Everything you write must be made up — "
        "do NOT reuse any real person, organization, product, or project.\n\n"
        f"DESCRIPTION: {sentence}\n\n"
        f"Country (keep as-is): {row.get('country','') or 'unspecified'}\n"
        f"Career stage (keep consistent): {row.get('career_stage','') or 'unspecified'}\n\n"
        "Return a JSON object with EXACTLY these keys:\n"
        '  "full_name": realistic fictional full name (plausible for the country if given),\n'
        '  "company": realistic fictional organization name,\n'
        '  "job_title": plausible job title,\n'
        '  "biography": one first-person paragraph (3-5 sentences), no real entities, no emails, no URLs,\n'
        '  "how_i_can_help_others": one first-person paragraph,\n'
        '  "how_others_can_help_me": one first-person paragraph,\n'
        '  "research_summary": one third-person paragraph (2-3 sentences) referring to the fictional person by the full_name you invented,\n'
        f'  "excerpts": an object whose keys are exactly {excerpt_keys} and whose values are short (8-16 word) verbatim-style quotes pulled from the biography/help text,\n'
        '  "pieces_of_work": a list of 1 to 3 objects, each {"title": fictional project/work title, "url": "", "note": one-line description}.\n\n'
        "Output ONLY the JSON object."
    )


async def call(client, key, prompt, *, json_mode=False, max_tokens=900) -> str:
    body = {
        "model": MODEL,
        "messages": [{"role": "user", "content": prompt}],
        "temperature": 0.9,
        "max_tokens": max_tokens,
    }
    if json_mode:
        body["response_format"] = {"type": "json_object"}
    for attempt in range(5):
        try:
            r = await client.post(
                API,
                headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
                json=body,
                timeout=90,
            )
            if r.status_code == 429 or r.status_code >= 500:
                await asyncio.sleep(2 * (attempt + 1))
                continue
            r.raise_for_status()
            return r.json()["choices"][0]["message"]["content"]
        except (httpx.HTTPError, KeyError) as e:
            if attempt == 4:
                raise
            await asyncio.sleep(2 * (attempt + 1))
    raise RuntimeError("unreachable")


def parse_json(text: str) -> dict:
    text = text.strip()
    if text.startswith("```"):
        text = re.sub(r"^```[a-z]*\n?", "", text)
        text = re.sub(r"\n?```$", "", text).strip()
    m = re.search(r"\{.*\}", text, re.DOTALL)
    return json.loads(m.group(0) if m else text)


SCRUB = [
    (re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.-]+\b"), "[email]"),
    (re.compile(r"https?://\S+"), ""),
]


def scrub(s: str) -> str:
    if not isinstance(s, str):
        return s
    for pat, repl in SCRUB:
        s = pat.sub(repl, s)
    return s.strip()


async def anonymize_one(client, key, row, sem):
    async with sem:
        try:
            sentence = (await call(client, key, stage1_prompt(row), max_tokens=220)).strip()
            raw = await call(client, key, stage2_prompt(row, sentence), json_mode=True, max_tokens=1100)
            prof = parse_json(raw)
        except Exception as e:
            print(f"  ! {row.get('id')} failed: {e}", file=sys.stderr)
            return None

        flags = active_flags(row)
        exc = prof.get("excerpts") or {}
        excerpts = {s: scrub(str(exc.get(s, ""))) for s in flags if exc.get(s)}
        works = []
        for w in (prof.get("pieces_of_work") or [])[:3]:
            if isinstance(w, dict) and w.get("title"):
                works.append({"title": scrub(str(w["title"])), "url": "", "note": scrub(str(w.get("note", "")))})

        out = {k: row.get(k) for k in KEEP}
        out.update({
            "full_name": scrub(str(prof.get("full_name", "")).strip()) or "Anonymous Attendee",
            "company": scrub(str(prof.get("company", "")).strip()),
            "job_title": scrub(str(prof.get("job_title", "")).strip()),
            "biography": scrub(str(prof.get("biography", ""))),
            "how_i_can_help_others": scrub(str(prof.get("how_i_can_help_others", ""))),
            "how_others_can_help_me": scrub(str(prof.get("how_others_can_help_me", ""))),
            "research_summary": scrub(str(prof.get("research_summary", ""))),
            "excerpts": excerpts,
            "pieces_of_work": works,
            "swapcard": "",
            "linkedin": "",
            "_sentence": sentence,  # kept for audit; stripped before publish
        })
        # also scrub kept free-text
        out["seeking_work"] = scrub(out.get("seeking_work") or "")
        out["recruitment"] = scrub(out.get("recruitment") or "")
        return out


async def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--concurrency", type=int, default=12)
    ap.add_argument("--out", default=str(OUT))
    ap.add_argument("--ids", default="")
    args = ap.parse_args()

    key = load_key()
    rows = json.load(open(SRC))
    flagged = [r for r in rows if r.get("flags") and any(r["flags"].values())]
    if args.ids:
        want = set(args.ids.split(","))
        flagged = [r for r in flagged if r["id"] in want]
    if args.limit:
        flagged = flagged[: args.limit]
    print(f"Anonymizing {len(flagged)} flagged attendees with {MODEL} (concurrency {args.concurrency})")

    sem = asyncio.Semaphore(args.concurrency)
    async with httpx.AsyncClient() as client:
        tasks = [anonymize_one(client, key, r, sem) for r in flagged]
        done = 0
        results = []
        for fut in asyncio.as_completed(tasks):
            res = await fut
            results.append(res)
            done += 1
            if done % 25 == 0 or done == len(flagged):
                print(f"  {done}/{len(flagged)}")

    results = [r for r in results if r]
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    json.dump(results, open(args.out, "w"), ensure_ascii=False, indent=1)
    print(f"Wrote {len(results)} anonymized rows -> {args.out}")


if __name__ == "__main__":
    asyncio.run(main())
