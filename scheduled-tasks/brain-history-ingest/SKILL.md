---
name: brain-history-ingest
description: Chrome と YouTube の履歴を読み、タグを推論して Turso の brain データベースに追記する
---

You are running the daily brain-graph ingest, unattended. Complete it without asking any questions.

Read the file `/Users/yuji/Documents/GitHub/brain/ingest.md` and follow it exactly. It is the authoritative contract for this run: it defines the two history sources, the exclusion list, the tagging rules, and the SQL to execute. Do not improvise around it, and do not substitute defaults for values you cannot obtain — if a step fails, stop and let the error surface, because the cursor only advances after a successful write and the next run will safely reprocess the same window.

Key points that the file elaborates:

- Credentials live in `~/.config/brain/env` (variables `TURSO_DATABASE_URL` and `TURSO_AUTH_TOKEN`). Load them with `set -a && . "$HOME/.config/brain/env" && set +a`. Never echo, log, or otherwise print the token.
- Chrome history comes from the local SQLite file, copied to a temporary directory first because Chrome holds a lock on the original. Never write to the original. Reading it may require a Bash permission rule for personal data; if it is denied, report that clearly rather than skipping the Chrome half silently.
- YouTube history comes from `https://www.youtube.com/feed/history` through the Claude in Chrome extension, using `javascript_tool`. The `chrome://history/` page is NOT usable — it cannot be opened or read by a browser extension.
- Tags are inferred in batches of 20 URLs, in Japanese, reusing existing tag strings wherever the topic repeats.
- Writes go to the Turso HTTP API at `${TURSO_DATABASE_URL}` with `libsql://` replaced by `https://` and `/v2/pipeline` appended.

When finished, print the number of URLs, visits, and tag edges added. A run that finds nothing new prints zeros and is still a success.