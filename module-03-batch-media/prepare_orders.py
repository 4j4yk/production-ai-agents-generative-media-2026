"""Prepare the 200 personalized Little Cloud orders for the course worker."""
import csv
from pathlib import Path

ASSETS = Path(__file__).resolve().parent / "assets"
SCENES = (
    "over a green meadow at sunrise",
    "beside a winding woodland path in soft morning light",
    "above a field of wildflowers in golden dawn light",
    "near a quiet stream reflecting the sunrise",
)


def prepare():
    with (ASSETS / "kids-source.csv").open(newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    assert len(rows) == 200 and len({r["id"] for r in rows}) == 200
    for i, r in enumerate(rows):
        assert all(r[k].strip() for k in ("id", "name", "age", "wishlist"))
        r["wish"] = f"{r['name']}, may your storybook wish for {r['wishlist']} come true."
        r["greeting"] = f"Hello {r['name']}! Your Little Cloud story is ready."
        r["prompt"] = (
            "Gentle watercolor children's picture book on textured paper. "
            "One small round pale-blue cloud with rosy cheeks and a tiny yellow scarf "
            f"floats {SCENES[i % len(SCENES)]}. Clearly show {r['wishlist']} "
            "beside the cloud as the main gift. No text, letters, signatures, "
            "watermarks, logos or other cloud characters."
        )
    with (ASSETS / "kids.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=["id", "name", "age", "wishlist", "wish", "greeting", "prompt"])
        writer.writeheader()
        writer.writerows(rows)
    print(f"Validated {len(rows)} unique orders -> assets/kids.csv")


if __name__ == "__main__":
    prepare()
