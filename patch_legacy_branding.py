"""Apply the two remaining branding substitutions to unchanged source modules.

Run from the Mataba project root after overlaying these files on a KaziLaw clone.
"""
from pathlib import Path

REPLACEMENTS = {
    "lawyers_data.py": [
        ('Live source configuration for the kazilaw legal directory.',
         'Live source configuration for the Mataba legal directory.'),
    ],
    "lawyers_service.py": [
        ('USER_AGENT = "kazilaw-public-lawyer-directory/1.0"',
         'USER_AGENT = "mataba-public-lawyer-directory/1.0"'),
    ],
}


def main() -> None:
    root = Path(__file__).resolve().parent
    errors = []
    for relative_path, pairs in REPLACEMENTS.items():
        path = root / relative_path
        if not path.is_file():
            errors.append(f"Missing source file: {relative_path}")
            continue
        content = path.read_text(encoding="utf-8")
        updated = content
        for old, new in pairs:
            if old in updated:
                updated = updated.replace(old, new)
            elif new not in updated:
                errors.append(f"Expected branding text not found in {relative_path}: {old}")
        if updated != content:
            path.write_text(updated, encoding="utf-8")
            print(f"Updated {relative_path}")
        else:
            print(f"Already branded: {relative_path}")
    if errors:
        raise SystemExit("\n".join(errors))


if __name__ == "__main__":
    main()
