"""Refresh the deployable, public-only Demand Watch evidence file."""
import json

from demand_watch import EVIDENCE_FILE, merge_evidence, saved_evidence, scan_public_posts


def refresh():
    posts, coverage = scan_public_posts()
    for source in coverage:
        print(f"{source['name']}: {source['queries_checked']}/{source['queries_total']} searches completed")
    evidence = merge_evidence(saved_evidence(), posts)
    if evidence:
        output = [
            {key: sorted(value) if isinstance(value, set) else value for key, value in post.items()}
            for post in evidence
        ]
        EVIDENCE_FILE.write_text(json.dumps(output, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Demand Watch: {len(evidence)} source-linked discussions retained")


if __name__ == "__main__":
    refresh()
