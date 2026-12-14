# WoopSocial via GitHub Actions — ready to drop in

Prepared 2026-12-14 after the Muse secure custom-connector page
errored for api.woopsocial.com (built-in connector exists, domain
blocked, even after disconnecting the built-in). Suzy's WoopSocial
API key already lives in a GitHub Secret, so the key never leaves
GitHub.

## Files
- `.github/workflows/woopsocial-batch.yml` — manual trigger, modes
  check / validate / schedule
- `scripts/woopsocial_batch.py` — uploads media (`POST /media`),
  validates every post (`POST /posts/validate`), then creates them
  (`POST /posts`, `SCHEDULE_FOR_LATER`, UTC). Verified against
  WoopSocial's OpenAPI (docs.woopsocial.com/openapi.yaml) 2026-12-14;
  dry-run tested locally.
- `batch.example.json` — manifest shape, prefilled with Laluna's
  WoopSocial project/account IDs. 19:30 Asia/Ho_Chi_Minh = 12:30 UTC.

## To go live (needs Suzy)
1. Connect GitHub in Muse (card already sent) and say which repo
   holds the secret, plus the secret's NAME only (never the value).
   Workflow assumes `WOOPSOCIAL_API_KEY`; rename in the yml if hers
   differs.
2. Muse commits these two files to that repo.
3. Run mode `check` once: read-only, confirms Laluna Instagram +
   TikTok CONNECTED through the secret.
4. Weekly: Muse commits the approved batch manifest + media, then
   triggers `schedule` once. Instagram/TikTok = no per-post cards.
   Facebook stays 3 cards/week unless the Page moves to WoopSocial.

## Safety rules
- Never re-run `schedule` for a batch without checking WoopSocial
  first; a re-run creates duplicates.
- The key Suzy pasted in chat on 2026-12-14 should be rotated in
  WoopSocial and the GitHub Secret updated with the new value.
- Validate mode uploads media but creates no posts.
