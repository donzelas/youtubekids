"""Até 14/12 posta 100 longos. A partir de 15/12, 50 longos e 50 Shorts."""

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
COMECA_SHORTS = date(2026, 12, 15)


def metas_do_dia(hoje: date | None = None) -> tuple[int, int]:
    hoje = hoje or date.today()
    if hoje < COMECA_SHORTS:
        return 100, 0
    return 50, 50


def limite_do_dia(hoje: date | None = None) -> int:
    longos, shorts = metas_do_dia(hoje)
    return longos + shorts


def _agenda_de_hoje() -> dict:
    if not AGENDA.exists():
        return {"dia": date.today().isoformat(), "qtd": 0}
    dados = json.loads(AGENDA.read_text(encoding="utf-8"))
    if dados.get("dia") != date.today().isoformat():
        return {"dia": date.today().isoformat(), "qtd": 0}
    if "qtd" not in dados:
        dados["qtd"] = 1 if dados.get("url") else 0
    return dados


def _marcar_dia(titulo: str, url: str, qtd: int, ids: list[str] | None = None) -> None:
    AGENDA.write_text(
        json.dumps(
            {
                "dia": date.today().isoformat(),
                "qtd": qtd,
                "titulo": titulo,
                "url": url,
                "ids": ids or [],
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )


def _cota_esgotada(exc: Exception) -> bool:
    texto = str(exc).lower()
    return "quotaexceeded" in texto or "dailylimitexceeded" in texto or "exceeded your quota" in texto


def _video(roteiro_id: str):
    return OUTPUT / f"roteiro-{roteiro_id}" / "video.mp4"


def _thumb(roteiro_id: str):
    return OUTPUT / f"roteiro-{roteiro_id}" / "thumb.jpg"


def _ocupar():
    if TRAVA.exists() and time.time() - TRAVA.stat().st_mtime > 30 * 3600:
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


def postar_proximo(regras: dict, avisar=None, sem_limite: bool = False) -> str:
    avisar = avisar or (lambda _mensagem: None)
    hoje = _agenda_de_hoje()
    if sem_limite:
        meta_longos, meta_shorts = None, 0
        teto = None
    else:
        meta_longos, meta_shorts = metas_do_dia()
        teto = meta_longos + meta_shorts
    limite = meta_longos
    ja = int(hoje.get("qtd") or 0)
    ids = [str(valor) for valor in hoje.get("ids") or []]
    if teto is not None and ja >= teto:
        mensagem = f"Hoje já foram postados {ja} episódios. O próximo lote sai amanhã."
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
        postados: list[str] = []
        while limite is None or ja < limite:
            if TRAVA.exists():
                TRAVA.touch()
            itens = ler_fila()
            for indice, item in enumerate(itens, start=1):
                if limite is not None and ja >= limite:
                    break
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
                try:
                    url = upload_video(video, thumb, episodio_de(regras, item))
                except Exception as exc:
                    if _cota_esgotada(exc):
                        mensagem = (
                            f"Postados hoje: {ja}. O YouTube fechou a cota do dia. "
                            "O restante sai amanhã."
                        )
                        avisar(mensagem)
                        return mensagem
                    raise
                marcar_youtube(str(item["id"]), url)
                ja += 1
                ids.append(str(item["id"]))
                _marcar_dia(titulo, url, ja, ids)
                postados.append(titulo)
                catalogo.append({"title": titulo, "url": url, "noAr": False})
                avisar(f"Postado {ja} de {limite or 'sem limite'}: {titulo}. {url}")
            if limite is not None and ja >= limite:
                break
            if any(not item.get("youtubeUrl") for item in ler_fila()):
                break
            from fazenda.proxima import completar_se_acabou

            novos = completar_se_acabou(avisar)
            if not novos:
                break
            avisar("Leva nova pronta. Seguindo a publicação.")
        if meta_shorts:
            from fazenda.leitor import buscar, marcar_short
            from fazenda.shorts import criar_short
            from fazenda.upload import upload_short

            feitos = 0
            for roteiro_id in ids:
                if feitos >= meta_shorts:
                    break
                item = buscar(roteiro_id)
                if not item or item.get("shortUrl"):
                    continue
                video = _video(roteiro_id)
                if not video.is_file():
                    continue
                titulo = str(item.get("titulo") or "Roteiro")
                avisar(f"Criando Short de {titulo}...")
                destino = video.with_name("short.mp4")
                criar_short(video, destino)
                try:
                    url = upload_short(destino, _thumb(roteiro_id), episodio_de(regras, item))
                except Exception as exc:
                    if _cota_esgotada(exc):
                        mensagem = (
                            f"Longos postados. Shorts pararam na cota do YouTube. "
                            f"Postados hoje: {ja}."
                        )
                        avisar(mensagem)
                        return mensagem
                    raise
                marcar_short(roteiro_id, url)
                ja += 1
                feitos += 1
                _marcar_dia(titulo, url, ja, ids)
                avisar(f"Short {feitos} de {meta_shorts}: {titulo}. {url}")
        if not postados and ja == 0 and not meta_shorts:
            mensagem = "Todos os episódios já estão no canal."
        elif meta_shorts:
            mensagem = (
                f"Envios de hoje: {ja}. Vídeos longos novos: {len(ids)}. "
                f"Shorts feitos a partir deles, até {meta_shorts}. "
                "O próximo lote sai amanhã às 9h."
            )
        elif limite is not None and ja >= limite:
            mensagem = f"Postados hoje: {ja} de {limite}. O próximo lote sai amanhã às 9h."
        else:
            mensagem = f"Fila encerrada. Postados hoje: {ja}."
        avisar(mensagem)
        return mensagem
    finally:
        _soltar(fd)


def postar_restantes(regras: dict, avisar=None) -> str:
    """Publica o que ainda falta, sem esperar a cota diária."""
    return postar_proximo(regras, avisar, sem_limite=True)
