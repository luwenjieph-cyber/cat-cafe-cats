"""Announce one manually approved winner. GitHub handles private mail delivery."""
import json
import os
from pathlib import Path
import subprocess

from catalog import REPO


def announcement(doc, number):
    base = "https://github.com/" + REPO
    owner = REPO.split("/")[0]
    for month, rows in doc["months"].items():
        for row in rows:
            if row["issue"] != number or row["status"] not in ("selected", "approved"):
                continue
            kind = row.get("kind", "PNG")
            media = "文字创意" if kind == "idea" else "图片（" + kind.split("-")[0] + "）"
            marker = f"<!-- cat-cafe-winner:{month}:{number} -->"
            return {
                "title": f"【猫咖】{month} 月赛入选 · {row['name']}",
                "body": (f"@{owner}\n\n第 {row['rank']} 名 · {row['votes']} 票 · {media} · "
                         f"[查看原帖]({base}/issues/{number}) · [查看榜单]({base}/blob/main/BOARD.md)\n\n{marker}")
            }
    raise ValueError("Expected an approved monthly winner")


def post(payload):
    path = f"repos/{REPO}/issues"
    result = subprocess.run(["gh", "api", "--paginate", path + "?state=all&per_page=100",
                             "--jq", '.[] | select(.user.login == "github-actions[bot]") | .body'],
                            stdout=subprocess.PIPE, check=True)
    marker = payload["body"].splitlines()[-1]
    if marker.encode() in result.stdout:
        print("Announcement already exists")
        return
    subprocess.run(["gh", "api", "--method", "POST", path, "--input", "-", "--jq", ".html_url"],
                   input=json.dumps(payload).encode(), check=True)


if __name__ == "__main__":
    if (os.getenv("GITHUB_REPOSITORY") != REPO or os.getenv("GITHUB_REF") != "refs/heads/main"
            or os.getenv("GITHUB_EVENT_NAME") != "workflow_dispatch" or os.getenv("DECISION") not in ("approve", "notify")):
        raise SystemExit("Manual review only")
    post(announcement(json.loads(Path("standings.json").read_text(encoding="utf-8")), int(os.environ["ISSUE_NUMBER"])))
