"""Check individual evidence and return only a reviewed production closure."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
REJECTED = "Rejected — requires revision"
STATES = {"Planned", "Researched", "In production", "Awaiting review", REJECTED, "Approved"}
CRITERIA = {"history", "reference", "silhouette", "geometry", "material", "texture",
            "scale", "construction", "close", "angles", "lighting", "in_world",
            "transport", "performance", "consistency"}


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def written(text):
    return isinstance(text, str) and bool(text.strip())


def local(root, name):
    require(written(name) and "\\" not in name and ":" not in name, f"invalid path {name}")
    path = root
    for part in name.split("/"):
        require(part and part not in {".", ".."} and part.rstrip(" .") == part,
                f"invalid path {name}")
        path = path / part
        require(not path.is_symlink() and not path.is_junction(), f"linked path {name}")
    require(path.resolve().is_relative_to(root) and path.is_file() and path.stat().st_size,
            f"missing or external evidence {name}")
    return path


def verify(root, entries, requested=()):
    root = root.resolve()
    records = {}
    published = {}
    for row in entries:
        key = row["id"]
        require(re.fullmatch(r"[A-Z]+[0-9]+[.][1-9][0-9]*", key) and key not in records,
                f"duplicate or invalid revision {key}")
        state = row["status"]
        require(state in STATES and written(row["name"]), f"{key} unknown state or name")
        for field in ("dependencies", "references", "previews", "deficiencies"):
            require(isinstance(row[field], list) and all(map(written, row[field])),
                    f"{key} invalid {field}")
        if state != "Planned":
            require(row["references"], f"{key} missing references")
        if state in {REJECTED, "Awaiting review", "Approved"}:
            require(row["previews"] and written(row["review"]), f"{key} missing review")
        if state == REJECTED:
            require(row["deficiencies"] and written(row["decision"]), f"{key} missing rejection")
        evidence = row["references"] + row["previews"]
        if row.get("review"):
            evidence.append(row["review"])
        for file in evidence:
            local(root, file)
        if state == "Approved":
            require(not row["deficiencies"] and written(row["decision"]) and written(row["reviewer"]),
                    f"{key} no approval rationale or outstanding defect")
            require(set(row["assessment"]) == CRITERIA and all(map(written, row["assessment"].values())),
                    f"{key} incomplete assessment")
            files = row["digests"]
            require(isinstance(files, dict) and set(evidence) <= files.keys(),
                    f"{key} incomplete evidence hashes")
            content = set(files)-set(evidence)
            require(content, f"{key} missing payload")
            for name, digest in files.items():
                p = local(root, name)
                if name in content:
                    require(name.startswith(f"assets/production/{key}/"), f"{key} outside production")
                require(sha256(p.read_bytes()).hexdigest() == digest, f"{key} changed {name}")
            published[key] = sorted(content)
        records[key] = row

    seen, visiting = set(), set()
    def visit(key):
        require(key in records, f"unknown dependency {key}")
        require(key not in visiting, f"cycle at {key}")
        if key in seen:
            return
        visiting.add(key)
        for dep in records[key]["dependencies"]:
            visit(dep)
            if key in published:
                require(dep in published, f"{key} depends on unapproved {dep}")
        visiting.remove(key)
        seen.add(key)

    for key in records:
        visit(key)
    release = {}
    def include(key):
        require(key in published, f"{key} unavailable for production")
        if key not in release:
            for dep in records[key]["dependencies"]:
                include(dep)
            release[key] = published[key]

    for key in requested:
        include(key)
    return release


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--release", nargs="+", metavar="REVISION")
    args = parser.parse_args()
    entries = json.loads((ROOT / "assets/registry.json").read_text(encoding="utf8"))
    try:
        closure = verify(ROOT, entries, args.release or ())
    except (OSError, ValueError, KeyError, TypeError) as exc:
        parser.error(str(exc))
    if args.release:
        print(json.dumps(closure, indent=2))
    else:
        print(len(entries), "revisions checked,", sum(r["status"]=="Approved" for r in entries), "approved")
