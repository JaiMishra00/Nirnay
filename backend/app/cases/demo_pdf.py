"""Create a synthetic text PDF for the Case Studio walkthrough."""

from argparse import ArgumentParser
from pathlib import Path

import pymupdf


def main() -> None:
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="Path for the new demo PDF")
    args = parser.parse_args()
    if args.output.suffix.lower() != ".pdf":
        parser.error("choose a path ending in .pdf")

    with pymupdf.open() as document:
        page = document.new_page()
        page.insert_text((54, 62), "Alder Works: scheduling under capacity pressure", fontsize=15)
        page.insert_text((54, 93), "The inspection team can clear 200 units per week.")
        page.insert_text((54, 112), "Two proposed contracts would lift demand to 240 units per week.")
        page.insert_text((54, 131), "A temporary inspection shift adds capacity and raises staffing costs.")
        try:
            with args.output.open("xb") as output:
                output.write(document.tobytes())
        except FileExistsError:
            parser.error("choose an output file that does not already exist")


if __name__ == "__main__":
    main()
