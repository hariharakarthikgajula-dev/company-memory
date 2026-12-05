"""Command line.
  python -m kb ask "What is our policy on advance payments to new vendors?"
  python -m kb eval              # the 6 test questions + the stretch brief
  python -m kb search "query"    # see which passages search finds (no API key needed)
"""
import sys

from .answer import make_assistant
from .ingest import build_chunks
from .retrieve import BM25Index


def main(argv: list[str]) -> int:
    if not argv or argv[0] not in {"ask", "eval", "search"}:
        print(__doc__)
        return 1
    if argv[0] == "search":
        for chunk, s in BM25Index(build_chunks()).search(" ".join(argv[1:])):
            print(f"{s:6.2f}  {chunk.chunk_id:8} {chunk.title}")
    elif argv[0] == "ask":
        print(make_assistant().ask(" ".join(argv[1:])).render())
    else:
        from .evaluate import run
        run(make_assistant())
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
