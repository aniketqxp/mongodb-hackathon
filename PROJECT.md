# Governed memory

Agent memory that can be corrected, expired and proven. Built by a team at the MongoDB hackathon in Toronto.

## Run and check

- Run: see `README.md`. It needs a `.env`; `.env.example` lists the names.
- Check: `python scripts/check.py`. It runs the tests, then tests, builds and opens the web demo in `recall-demo/`. Those that need a live model or database skip themselves. Work joins only if nothing here that passes today stops passing.

## Where things live

- Current version: this public repo. Every task starts from it, and finished work goes straight into it.
- `recall-demo/`: the small web page that shows the idea. `first-build/`: the early solo build, kept for reference.
- Old unsorted changes: kept privately by the owner, not in this repo.
- Data: Live data is in MongoDB Atlas. `data/` holds the made-up videos and packs.

## Decisions

- 2027-01-01: The current version is the split-screen film demo, the newest line of work.
- 2027-01-01: The web demo and the first build live here. They were separate repos.

## Tried, not kept

