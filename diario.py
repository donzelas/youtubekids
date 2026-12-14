"""Às 9h posta 50 vídeos longos e depois 50 Shorts. O Windows chama isto sozinho."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from fazenda.agenda import postar_proximo  # noqa: E402


def main() -> None:
    regras = json.loads((ROOT / "regras.json").read_text(encoding="utf-8"))
    print(postar_proximo(regras, print))


if __name__ == "__main__":
    main()
