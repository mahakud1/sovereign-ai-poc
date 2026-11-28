"""Evaluate each local model on the 25-question test set.

Usage (from the project folder):
    python eval\\eval.py                      # all models in config.yaml
    python eval\\eval.py qwen3:4b mistral     # only these models
    python eval\\eval.py --quick              # first 8 questions only (fast check)

Writes eval/results_<timestamp>.csv and eval/report_<timestamp>.md
Scoring: an answer passes if it contains every expected fact (any accepted spelling).
Retrieval passes if the expected source document is among the retrieved chunks.
Takes roughly 20-40 minutes for all three models on a CPU-only laptop.
"""
import csv
import json
import sys
import time
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from common import load_config, ollama_client  # noqa: E402
from rag import retrieve, stream_answer          # noqa: E402

HERE = Path(__file__).resolve().parent


def passes(answer, expect):
    a = answer.lower()
    return all(any(alt.lower() in a for alt in group) for group in expect)


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    cfg = load_config()
    client = ollama_client(cfg)
    models = args or [m["name"] for m in cfg["models"]]
    qs = json.loads((HERE / "questions.json").read_text(encoding="utf-8"))
    if "--quick" in sys.argv:
        qs = qs[:6] + [q for q in qs if q["lang"] == "hi"][:2]

    # Retrieval is model-independent: do it once per question.
    print(f"Retrieving context for {len(qs)} questions...")
    hits_by_q = {q["id"]: retrieve(cfg, q["question"], client) for q in qs}

    rows, stamp = [], datetime.now().strftime("%Y%m%d_%H%M")
    for model in models:
        print(f"\n=== {model} ===")
        try:  # warm up so load time doesn't distort the first question
            client.generate(model=model, prompt="hi", keep_alive="10m", options={"num_predict": 1})
        except Exception as e:
            print(f"  skipped ({e})")
            continue
        for q in qs:
            hits = hits_by_q[q["id"]]
            stats = {}
            t0 = time.time()
            ans = "".join(stream_answer(cfg, model, q["question"], hits, client, stats))
            ok = passes(ans, q["expect"])
            src_ok = q["source"].startswith("NONE") or any(h["source"] == q["source"] for h in hits)
            rows.append({"model": model, "id": q["id"], "lang": q["lang"], "question": q["question"],
                         "correct": int(ok), "retrieval_hit": int(src_ok),
                         "first_token_s": stats.get("first_token_s"), "total_s": round(time.time() - t0, 1),
                         "answer": ans.strip().replace("\n", " ")})
            print(f"  Q{q['id']:>2} {'PASS' if ok else 'FAIL'}  {rows[-1]['total_s']:>5}s  {ans.strip()[:70]!r}")

    if not rows:
        sys.exit("No results - is Ollama running and are the models pulled?")

    csv_path = HERE / f"results_{stamp}.csv"
    with open(csv_path, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)

    lines = [f"# Evaluation report - {datetime.now():%d %b %Y %H:%M}", "",
             f"{len(qs)} questions (English + Hindi), CPU-only laptop, all processing local.", "",
             "| Model | Correct | English | Hindi | Retrieval hit | Avg first word (s) | Avg total (s) |",
             "|---|---|---|---|---|---|---|"]
    for model in dict.fromkeys(r["model"] for r in rows):
        mr = [r for r in rows if r["model"] == model]
        en = [r for r in mr if r["lang"] == "en"]
        hi = [r for r in mr if r["lang"] == "hi"]
        avg = lambda k: sum((r[k] or 0) for r in mr) / len(mr)  # noqa: E731
        lines.append(f"| {model} | {sum(r['correct'] for r in mr)}/{len(mr)} | "
                     f"{sum(r['correct'] for r in en)}/{len(en)} | {sum(r['correct'] for r in hi)}/{len(hi)} | "
                     f"{sum(r['retrieval_hit'] for r in mr)}/{len(mr)} | {avg('first_token_s'):.1f} | {avg('total_s'):.1f} |")
    lines += ["", "## Failed answers (review manually - automatic scoring is strict)", ""]
    for r in rows:
        if not r["correct"]:
            lines.append(f"- **{r['model']} Q{r['id']}**: {r['question']}  \n  → {r['answer'][:300]}")
    md_path = HERE / f"report_{stamp}.md"
    md_path.write_text("\n".join(lines), encoding="utf-8")
    print("\n" + "\n".join(lines[:4 + len(models) + 2]))
    print(f"\nSaved: {csv_path.name}, {md_path.name}")


if __name__ == "__main__":
    main()
