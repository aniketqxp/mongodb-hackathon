"""PLACEHOLDER synthetic catalog (deterministic) until the team catalog lands. Fictional names only.
category -> series -> creator hierarchy. Writes catalog.json next to this file."""
import json
import random
from pathlib import Path

TREE = {
    "animals": [("Paws and Claws", "Juniper Vale", "all"), ("Tiny Zoo Keepers", "Otto Fernley", "all"),
                ("Ocean Buddies", "Marisol Kade", "all")],
    "science experiments": [("Fizz Lab", "Dr. Pip Arlo", "all"), ("Why Does It Float", "Nell Okafor", "all")],
    "drawing and crafts": [("Doodle Den", "Rafi Calder", "all"), ("Paper Planet", "Ivy Thornbury", "all")],
    "space": [("Rocket Room", "Cass Merriweather", "all"), ("Star Hoppers", "Tomas Reyl", "all")],
    "pranks": [("Prank Patrol", "Zack Zoomer", "all"), ("Gotcha Gang", "Zack Zoomer", "all"),
               ("Dare Night", "Blaze Rourke", "teen")],
    "toy unboxing": [("Mega Haul Mondays", "Kenzie Box", "all"), ("Surprise Egg Squad", "Kenzie Box", "all")],
    "music and dance": [("Sing Along Street", "Lulu Marchetti", "all"), ("Dance Break", "Theo Brightwater", "all")],
    "cooking": [("Little Chefs", "Ana Solberg", "all"), ("Snack Lab", "Ming Ashworth", "all")],
    "stories": [("Bedtime Tales", "Rosalind Pike", "all"), ("Dragon Library", "Fen Holloway", "all")],
    "sports": [("Kick Skills", "Dario Lunde", "all"), ("Gym Jam", "Priya Castellan", "all")],
}
WORDS = ["Big", "Secret", "Amazing", "Silly", "Giant", "Quiet", "Speedy", "Mystery", "Rainbow", "Midnight",
         "Backyard", "Super", "Tiny", "Wobbly", "Golden"]
NOUNS = ["Adventure", "Challenge", "Surprise", "Day", "Mission", "Show", "Puzzle", "Party", "Journey", "Contest"]


def build(seed=7, per_series=9):
    rnd = random.Random(seed)
    rows, n = [], 0
    for cat, series in TREE.items():
        for s, creator, rating in series:
            for _ in range(per_series):
                n += 1
                rows.append({"id": f"v{n:03d}", "title": f"{s}: The {rnd.choice(WORDS)} {rnd.choice(NOUNS)}",
                             "category": cat, "series": s, "creator": creator, "rating": rating,
                             "views": round(rnd.uniform(0.2, 1.0), 3)})
    return rows


if __name__ == "__main__":
    rows = build()
    Path(__file__).with_name("catalog.json").write_text(json.dumps(rows, indent=1))
    print(len(rows), "videos")
