# Governed memory

Agent memory that can be corrected, expired and proven. Built by a team at the MongoDB hackathon in Toronto.

## Run and check

- Run: see `README.md`. It needs a `.env`; `.env.example` lists the names.
- Check: `python scripts/check.py`. It runs the tests. Those that need a live model or database skip themselves. Work joins only if nothing here that passes today stops passing.

## Where things live

- Current version: the private repo `aniketqxp/mongodb-hackathon-private`. Every task starts from it and ends in it.
- Public copy: `aniketqxp/mongodb-hackathon`. It changes only when the owner asks for it.
- Old unsorted changes: branches named `leftovers/<date>` in the private repo. Lines of work that never joined: `before-<date>/*`.
- Data: Live data is in MongoDB Atlas. `data/` holds the made-up videos and packs.

## Decisions

- 2027-01-01: The current version is the split-screen film demo, the newest line of work.

## Tried, not kept

