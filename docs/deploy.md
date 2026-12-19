# Deploying the web app to fly.io

**Don't deploy a study until its clinical content has been reviewed** (items, answer key, About page). See
`REVIEW_QUEUE.md`. Every study with data is served; the header has a study picker.

The deployed app serves precomputed results only. It never runs a model and needs no API key or GPU.

## 0. Before you deploy

1. Re-run the pipeline if any item or prompt changed (see "Updating results" below), and commit each study's
   `results/`. Only outputs that changed are re-judged; the rest come from the cache.
2. Test the image locally:

   ```bash
   docker build -t clinjudge .
   docker run --rm -p 8080:8080 -e RATER_CODE=local-test -e OWNER_CODE=local-owner clinjudge
   ```

   Open http://localhost:8080.

If `fly deploy` fails with a registry `401 Unauthorized` from the remote builder, build locally instead
(Docker Desktop must be running; flyctl needs its socket):

```bash
DOCKER_HOST=unix://$HOME/.docker/run/docker.sock fly deploy --ha=false --local-only
```

## 1. Create the app (once)

```bash
fly auth login
fly launch --no-deploy --copy-config --name <your-app-name> --region lhr
```

`--copy-config` keeps this repo's `fly.toml`. Say **no** to any offer to add a database.

## 2. Secrets

```bash
fly secrets set RATER_CODE='<code you give clinicians>' OWNER_CODE='<code only you know>'
```

- `RATER_CODE` turns on the Rate page. Without it, rater mode shows as disabled.
- `OWNER_CODE` turns on the ratings export at `/export/ratings/<study>.zip`. Your browser asks for a username
  (anything) and a password (this code).

## 3. Volume for clinician ratings (before inviting raters)

```bash
fly volumes create clinjudge_data --size 1 --region lhr
```

`fly.toml` mounts it at `/data` (`RATINGS_DIR=/data`: one database per study, `/data/<study>.sqlite`).
Without a volume, ratings are lost whenever the machine restarts.

## 4. Deploy

```bash
fly deploy
fly scale count 1
```

Run **exactly one machine**. Flet keeps each visitor's session in memory over a WebSocket, and the
ratings database is a single SQLite file on the volume.

## 5. Anonymous usage counts

The app logs anonymous usage (visits, pages viewed, phone vs desktop, challenge scores, protocol downloads)
to `/data/usage.sqlite` on the same volume. No cookies, IP addresses or personal data (`src/clinjudge/app/usage.py`).
Download `https://<your-app>.fly.dev/export/usage.zip` (password: `OWNER_CODE`): it holds `events.csv` and a
plain-text `summary.txt`.

## 6. Get the ratings back

Either download the CSVs in the browser, from `https://<your-app>.fly.dev/export/ratings/<study>.zip`
(password: `OWNER_CODE`), or copy the raw database:

```bash
fly ssh sftp get /data/lab_explanations.sqlite ./data/lab_explanations/ratings.sqlite
```

Then regenerate the agreement results locally, commit, and redeploy:

```bash
clinjudge agree --study lab_explanations
```

## Updating results after a change

```bash
llama-server -m <path>/gemma-4-E2B-it-Q4_0.gguf --alias gemma-4-E2B-it-Q4_0 --jinja -c 16384 -ngl 99 --port 8081
clinjudge validate --study clinical_notes
clinjudge judge --study clinical_notes --judge all
clinjudge score --study clinical_notes
clinjudge score --study clinical_notes --strict-spec
git add data/*/results && git commit -m "Regenerate results" && fly deploy
```

## Costs and behaviour

- `min_machines_running = 1`: one machine always runs, so visitors never wait for a cold start. This costs
  a few dollars a month; set it to `0` to let the machine sleep when idle (the first visit after a sleep is
  then slower).
- Link previews, icons and the page title come from `src/clinjudge/app/assets/` (`scripts/make_web_assets.py`;
  set `CLINJUDGE_URL` to the public address first).
  Re-run that script if the public URL changes or after upgrading Flet.
- The Flet web client is about 3.5 MB gzipped. A cold first load takes a few seconds while the browser
  starts it.
