"""Abre o painel da Fazenda do Phipo."""

from __future__ import annotations

import socket
import subprocess
import time
import webbrowser
from pathlib import Path

PASTA = Path(r"E:\CAUS\YOUTUBE")
ENDERECO = "http://127.0.0.1:8765"


def painel_no_ar() -> bool:
    with socket.socket() as conexao:
        conexao.settimeout(0.4)
        return conexao.connect_ex(("127.0.0.1", 8765)) == 0


def main() -> None:
    if not painel_no_ar():
        subprocess.Popen(
            ["python", "painel/app.py"],
            cwd=PASTA,
            creationflags=subprocess.CREATE_NEW_CONSOLE,
        )
        for _ in range(20):
            if painel_no_ar():
                break
            time.sleep(0.4)
    webbrowser.open(ENDERECO)


if __name__ == "__main__":
    main()
