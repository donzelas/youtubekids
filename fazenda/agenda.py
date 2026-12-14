"""Gera e posta um episódio por dia."""

from __future__ import annotations

import json
import os
import time
from datetime import date

from fazenda.leitor import ler_fila, marcar_gerado, marcar_youtube
from fazenda.paths import FILA, OUTPUT, TOKEN
from fazenda.render import render_episode
from fazenda.upload import achar_no_canal, catalogo_do_canal, upload_video

AGENDA = FILA.parent / "agenda.json"
TRAVA = FILA.parent / "agenda.lock"


def ja_postou_hoje() -> bool:
    if not AGENDA.exists():
        return False
    dados = json.loads(AGENDA.read_text(encoding="utf-8"))
    return dados.get("dia") == date.today().isoformat()


def _marcar_dia(titulo: str, url: str) -> None:
    AGENDA.write_text(
        json.dumps(
            {"dia": date.today().isoformat(), "titulo": titulo, "url": url},
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )


def _video(roteiro_id: str):
    return OUTPUT / f"roteiro-{roteiro_id}" / "video.mp4"


def _thumb(roteiro_id: str):
    return OUTPUT / f"roteiro-{roteiro_id}" / "thumb.jpg"


def _ocupar():
    if TRAVA.exists() and time.time() - TRAVA.stat().st_mtime > 6 * 3600:
        TRAVA.unlink(missing_ok=True)
    try:
        fd = os.open(TRAVA, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    except FileExistsError:
        return None
    os.write(fd, str(os.getpid()).encode())
    return fd


def _soltar(fd: int) -> None:
    os.close(fd)
    TRAVA.unlink(missing_ok=True)


def postar_proximo(regras: dict, avisar=None) -> str:
    avisar = avisar or (lambda _mensagem: None)
    if ja_postou_hoje():
        mensagem = "Hoje já foi postado um episódio. O próximo sai amanhã."
        avisar(mensagem)
        return mensagem
    if not TOKEN.exists():
        raise FileNotFoundError("Autorize o canal antes de postar.")
    itens = ler_fila()
    if not itens:
        mensagem = "Não há roteiro na fila. Cole os textos e peça para ler."
        avisar(mensagem)
        return mensagem
    fd = _ocupar()
    if fd is None:
        mensagem = "Já existe uma postagem em andamento."
        avisar(mensagem)
        return mensagem
    try:
        from painel.app import episodio_de

        avisar("Verificando o que já está no ar...")
        catalogo = catalogo_do_canal()
        for indice, item in enumerate(itens, start=1):
            titulo = str(item.get("titulo") or "Roteiro")
            achado = achar_no_canal(titulo, catalogo)
            if achado:
                marcar_youtube(str(item["id"]), achado["url"])
                if achado.get("noAr"):
                    avisar(f"{indice}. {titulo} já está no ar. Pulando.")
                else:
                    avisar(f"{indice}. {titulo} já foi enviado e ainda processa. Pulando.")
                continue
            video = _video(str(item["id"]))
            thumb = _thumb(str(item["id"]))
            if not video.is_file() or not thumb.is_file():
                avisar(f"Gerando {titulo}...")

                def progresso(atual: int, total: int, nome: str = titulo) -> None:
                    avisar(f"Desenhando {nome}: quadro {atual} de {total}")

                render_episode(episodio_de(regras, item), on_progress=progresso)
                marcar_gerado(str(item["id"]))
            avisar(f"Conferindo de novo se {titulo} já está no ar...")
            catalogo = catalogo_do_canal()
            achado = achar_no_canal(titulo, catalogo)
            if achado:
                marcar_youtube(str(item["id"]), achado["url"])
                avisar(f"{titulo} já está no canal. Pulando.")
                continue
            avisar(f"Enviando {titulo}...")
            url = upload_video(video, thumb, episodio_de(regras, item))
            marcar_youtube(str(item["id"]), url)
            _marcar_dia(titulo, url)
            mensagem = f"Postado hoje: {titulo}. O próximo sai amanhã. {url}"
            avisar(mensagem)
            return mensagem
        mensagem = "Todos os episódios já estão no canal."
        avisar(mensagem)
        return mensagem
    finally:
        _soltar(fd)
