# Build Bloodstat yourself

You need [Blood](https://blood-lang.org) 0.0.28 and Clang 18 or newer. On a Mac, use the one from Homebrew: `export BLOOD_CC=$(brew --prefix llvm)/bin/clang`.

```bash
blood test
blood build -o bloodstat --opt z --lto full
```

## Check it

```bash
sh bench/try.sh ./bloodstat          # start, count, stop, start again
python3 bench/odd.py ./bloodstat     # requests that no SDK would send
python3 bench/copies.py ./bloodstat  # flags and surveys as PostHog's API gives them
python3 bench/crash.py ./bloodstat 4 # kill it while events pour in, and count them
python3 bench/postgres.py ./bloodstat # stop Bloodstat and Postgres in turn, and compare them. Needs Docker
node bench/parity.mjs ./bloodstat    # the table in the README, with PostHog's own SDKs. Needs Chrome
node bench/flags.mjs ./bloodstat     # who gets a flag, against posthog-node
node bench/costs.mjs ./bloodstat     # what AI calls cost, against PostHog's own code
python3 bench/chances.py ./bloodstat  # experiments, against PostHog's own statistics
python3 bench/insights.py ./bloodstat # trends, funnels and retention, against plain Python
python3 bench/mistakes.py ./bloodstat # 10,000 mistakes in requests, and what comes of each
python3 bench/erase.py ./bloodstat   # erase people, kill it on the way, and look for what is left
```

The first four also run after every change, on Linux and on a Mac. The others run on Linux, and `erase.py` only when you run it.

## Change the pages

The style, the scripts and the player are in [`web`](../web). After a change, put them in the program:

```bash
cd tools && npm install && node assets.mjs
```

That is also how a new version of posthog-js gets in. `node prices.mjs` before it fetches the prices of AI models that PostHog had at the commit in `package.json`, and `node pictures.mjs ../bloodstat` takes the pictures for these docs.

## The film

[`film`](../film) makes it: the drawings, the blood and the sound. It needs Node, ffmpeg, and Python with numpy, scipy and Pillow.

```bash
cd film && npm install
node name.mjs && python3 blood.py all && python3 blood.py poster
node timing.mjs > timing.json && python3 sound.py
node render.mjs film.mp4 5 14
```
