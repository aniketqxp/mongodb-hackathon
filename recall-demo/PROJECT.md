# Recall demo

A small web page that shows how taking back one memory changes only the decisions that depended on it.

## Run and check

- Run: `npm ci`, then `npm run dev`. It opens on http://localhost:5174.
- Check: `python scripts/check.py`. It runs the tests, builds the site and opens it. Work joins only if nothing here that passes today stops passing.

## Where things live

- Current version: the public repo `aniketqxp/mongodb-hackathon`, in this folder. Every task starts from it, and finished work goes straight into it.
- Old unsorted changes: kept privately by the owner, not in this repo.
- Data: No stored data.

## Decisions

- 2027-01-01: `exhibit-release/` is the frozen copy prepared for the portfolio. Its notes say what was staged. `npm run build` overwrites that folder; the check builds elsewhere.

## Tried, not kept

