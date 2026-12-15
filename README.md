# hot-updater on Cloudflare Workers: one canceled request makes later requests fail

Reproduction for https://github.com/gronxb/hot-updater/issues/2106.

- The Worker is the `@hot-updater/cloudflare` Worker template, with `@hot-updater/server` 1.2.1.
  - `src/index.ts` and `migrations/` are copied from hot-updater `v1.2.1` (`plugins/cloudflare/worker`). They are the same in `v1.2.0`.
  - The only change is the import path: `../../src/worker` → `@hot-updater/cloudflare/worker`.
  - hot-updater is MIT licensed; its license is in `LICENSE.hot-updater`.
- Two configs deploy the same code:
  - `wrangler.cache-off.json`: Workers Cache off (`hu-cancel-repro-cache-off`)
  - `wrangler.cache-on.json`: Workers Cache on, as in the template (`hu-cancel-repro-cache-on`)
  - Both use one D1 database. The R2 bucket is only bound, as the template requires, and never used.
- No bundle or Remote Config template is published, so the normal responses are `404` for update checks and `200` for `GET /remote-config`. Any other status is a failure.

## What each script shows

| Script | Where the request is canceled | Worker | Request it disconnects |
| --- | --- | --- | --- |
| `repro.py` | During a `loadRow` read | cache off | One of several concurrent `GET /release-catalogs/fingerprint/…` for one URL |
| `repro_first_request.py` | During the `withSchemaFence` check | cache off, redeployed before each run | The first `GET /release-catalogs/fingerprint/…` of a new isolate |
| `repro_cache_on.py` | During the `withSchemaFence` check | cache on, redeployed before each run | A `POST /events` that starts a new isolate's schema check |
| `repro_remote_config.py` | During the Remote Config read | cache off | One of several concurrent `GET /remote-config` |

- For comparison, each script also runs without disconnecting that request (`--no-drop`, or `none` for `repro_first_request.py`). That run should show no failures.
- One canceled request can keep an isolate failing for minutes, so redeploy before every run.
- `scripts/summarize.py <output files>` counts the attempts, the attempts with a failure, and the failed requests by status.

## Requirements

- Node.js 22.19 or later (wrangler 4.173 requires it)
- Python 3 and `curl`
- A Cloudflare account

## Setup

1. Install and sign in.
   ```bash
   npm install
   npx wrangler login
   ```
2. Create the D1 database and the R2 bucket.
   ```bash
   npx wrangler d1 create hu-cancel-repro-db
   npx wrangler r2 bucket create hu-cancel-repro-bucket
   ```
   - Put the printed `database_id` into both `wrangler.cache-off.json` and `wrangler.cache-on.json`.
3. Apply the migrations.
   ```bash
   npm run migrate
   ```
4. Create a client API key.
   ```bash
   python3 scripts/create_api_key.py
   npx wrangler d1 execute hu-cancel-repro-db --remote --file api-key.sql -c wrangler.cache-off.json
   ```
   - The key is in `.api-key`.
5. Deploy both Workers, and note their `workers.dev` URLs.
   ```bash
   npm run deploy:off
   npm run deploy:on
   ```

## Run

Keep a log open in another terminal, to see which requests end as `canceled`:

```bash
npm run tail:off   # or tail:on for the cache-on Worker
```

Set the URLs and the key:

```bash
OFF=https://hu-cancel-repro-cache-off.<your-subdomain>.workers.dev
ON=https://hu-cancel-repro-cache-on.<your-subdomain>.workers.dev
KEY=$(cat .api-key)
```

### 1. Canceled during a `loadRow` read (cache off)

Redeploy before each run, so that a run does not start on an isolate an earlier run broke:

```bash
npm run deploy:off && python3 scripts/repro.py $OFF $KEY 0.5,0.7,0.9 > s1.out
npm run deploy:off && python3 scripts/repro.py $OFF $KEY 1 --no-drop > s1-no-drop.out
python3 scripts/summarize.py s1.out
```

- The script first sends 8 update checks without disconnecting, so the isolates they reach finish the schema check.
- Then 24 attempts. Each line is one attempt: the statuses of the 4 requests sent while the disconnected one was running, and of 4 sent 0.5 s later.
- A `503` still means a disconnected request was an isolate's first and canceled the `withSchemaFence` check, as in scenario 2.

### 2. Canceled during the `withSchemaFence` check (cache off)

Redeploy before each run, so the disconnected request is the first request of a new isolate:

```bash
npm run deploy:off && python3 scripts/repro_first_request.py $OFF $KEY 0.4 >> s2.out
npm run deploy:off && python3 scripts/repro_first_request.py $OFF $KEY none >> s2-no-drop.out
```

- One attempt per run: 90 requests over 45 s. Repeat with disconnect times from 0.3 to 0.6.

### 3. Canceled during the `withSchemaFence` check, with Workers Cache on

Redeploy before each run:

```bash
npm run deploy:on && python3 scripts/repro_cache_on.py $ON $KEY 0.35,0.45,0.55 >> s3.out
npm run deploy:on && python3 scripts/repro_cache_on.py $ON $KEY 1 --no-drop >> s3-no-drop.out
```

- Two attempts per run, each line as in scenario 1. Only a POST that reaches a new isolate first can cancel the check, so failures are rare.

### 4. Canceled during the Remote Config read (cache off)

Redeploy before each run, as in scenario 1:

```bash
npm run deploy:off && python3 scripts/repro_remote_config.py $OFF $KEY 0.5,0.7,0.9 > s4.out
npm run deploy:off && python3 scripts/repro_remote_config.py $OFF $KEY 1 --no-drop > s4-no-drop.out
```

- 8 fetches without disconnecting, then 24 attempts, each line as in scenario 1.
- Each attempt first waits 6 s, so the Worker's 5-second Remote Config cache has expired.

## Notes

- The disconnect times assume the Worker takes about as long as ours to read D1. If `wrangler tail` shows no `canceled`, move the times.
- `wrangler dev` and local `workerd` do not cancel a request when its client disconnects, so they do not reproduce this.

## Cleanup

```bash
npx wrangler delete hu-cancel-repro-cache-off
npx wrangler delete hu-cancel-repro-cache-on
npx wrangler d1 delete hu-cancel-repro-db
npx wrangler r2 bucket delete hu-cancel-repro-bucket
```
