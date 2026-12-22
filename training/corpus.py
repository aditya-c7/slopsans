"""Get paired English answers; hold out by normalized question and deduplicate answers."""

import hashlib
import json
import re

from huggingface_hub import hf_hub_download


def normalize(s):
    s = " ".join(s.replace("’", "'").split())
    s = re.sub(r" +([.,?!:;])", r"\1", s)
    return re.sub(r" (n't|'s|'m|'ll|'ve|'d|'re)\b", r"\1", s)


def pairs():
    data = hf_hub_download(
        "Hello-SimpleAI/HC3",
        "all.jsonl",
        repo_type="dataset",
        revision="4d0ff18143b5a7e1b1e79beb540c04549d1e59d3",
    )
    seen = set()
    rows = []
    with open(data) as f:
        for line in f:
            row = json.loads(line)
            key = hashlib.sha256(
                normalize(row["question"]).lower().encode()
            ).hexdigest()
            answers = [
                normalize(a[0]) if a else ""
                for a in (row["human_answers"], row["chatgpt_answers"])
            ]
            if min(len(a.split()) for a in answers) < 45:
                continue
            answers = [" ".join(a.split()[:160]) for a in answers]
            if any(s in seen for s in [key, *answers]) or answers[0] == answers[1]:
                continue
            seen.update([key, *answers])
            rows.append((key, answers))
    return [a for _, a in sorted(rows)]


if __name__ == "__main__":
    from pathlib import Path

    rows = pairs()
    print(len(rows))
    Path(".cache/slop-docs.json").write_text(json.dumps(rows[:500]))


def mage(split):
    import csv
    from collections import defaultdict

    path = hf_hub_download(
        "yaful/MAGE",
        split + ".csv",
        repo_type="dataset",
        revision="342663f0a2b775455c023f5d36a1341ff0ec5402",
    )
    groups = defaultdict(lambda: [[], []])
    with open(path, encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            src = r["src"]
            if src.startswith("eli5") or not src.endswith(("human", "gpt-3.5-trubo")):
                continue
            words = normalize(r["text"]).split()
            if len(words) < 45:
                continue
            groups[src.split("_")[0]][1 - int(r["label"])].append(" ".join(words[:160]))
    return [pair for v in groups.values() for pair in zip(*v)]


def hape():
    import duckdb
    from huggingface_hub import snapshot_download

    root = snapshot_download(
        "browndw/human-ai-parallel-corpus",
        revision="b514ff64988d9e322fd81c5d70d69a38e78491f5",
        allow_patterns=["*gpt*parquet", "*chunk-2*parquet", "*70B-Instruct*parquet"],
        repo_type="dataset",
    )
    table = duckdb.sql(f"""select split_part(doc_id,'@',1) id,
          list(text order by doc_id) from read_parquet('{root}/text_data/*.parquet')
          where regexp_matches(doc_id,'@(chunk_2|gpt-4o-|Meta-Llama-3-70B-Instruct)')
          group by id order by sha256(id)""")
    for key, entries in table.fetchall():
        llama, human, gpt, mini = entries
        samples = []
        for i, model in enumerate([gpt, mini, llama]):
            samples.append(
                tuple(
                    " ".join(normalize(s).split()[i * 140 : i * 140 + 140])
                    for s in [human, model]
                )
            )
        yield samples


def abstracts():
    import csv

    path = hf_hub_download(
        "NicolaiSivesind/ChatGPT-Research-Abstracts",
        "research_abstracts-final.csv",
        revision="07857e2a97571ab553421ed645ef470bef6fa05c",
        repo_type="dataset",
    )
    with open(path) as f:
        for row in csv.DictReader(f):
            yield tuple(
                " ".join(normalize(row[k]).split()[:160])
                for k in ("real_abstract", "generated_abstract")
            )
