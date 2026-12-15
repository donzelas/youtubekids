"""A partir de 15/12: 50 longos e 50 Shorts. Dias pares em português, ímpares em inglês."""

from __future__ import annotations

import json
import os
import time
from datetime import date, timedelta

from fazenda.leitor import ler_fila, marcar_gerado, marcar_youtube
from fazenda.paths import FILA, OUTPUT, TOKEN
from fazenda.render import render_episode
from fazenda.upload import achar_no_canal, catalogo_do_canal, upload_video

AGENDA = FILA.parent / "agenda.json"
LOTE = FILA.parent / "lote-pt.json"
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
    return (
        "quotaexceeded" in texto
        or "quota exceeded" in texto
        or "dailylimitexceeded" in texto
        or "exceeded your quota" in texto
        or "video uploads per day" in texto
    )


def _aviso_amanha() -> str:
    from fazenda.ingles import dia_em_ingles

    if dia_em_ingles(date.today() + timedelta(days=1)):
        return "Amanhã, às 9h, este mesmo lote sai em inglês."
    return "Amanhã, às 9h, sai um lote novo em português."


def _guardar_lote(ids: list[str]) -> None:
    LOTE.write_text(
        json.dumps({"dia": date.today().isoformat(), "ids": ids}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def _ler_lote() -> list[str]:
    if LOTE.exists():
        dados = json.loads(LOTE.read_text(encoding="utf-8"))
        ids = [str(valor) for valor in dados.get("ids") or []]
        if ids:
            return ids
    if not AGENDA.exists():
        return []
    dados = json.loads(AGENDA.read_text(encoding="utf-8"))
    ontem = (date.today() - timedelta(days=1)).isoformat()
    if dados.get("dia") != ontem:
        return []
    ids = [str(valor) for valor in dados.get("ids") or []]
    if ids:
        _guardar_lote(ids)
    return ids


def _postar_ingles(regras: dict, avisar, meta_longos: int, meta_shorts: int, ja: int) -> str:
    from fazenda.ingles import episodio_ingles
    from fazenda.leitor import buscar, marcar_en, marcar_en_short
    from fazenda.shorts import criar_short
    from fazenda.upload import upload_short

    lote = _ler_lote()
    if not lote:
        mensagem = "Hoje é dia de inglês, mas ainda não há um lote em português para dublar."
        avisar(mensagem)
        return mensagem
    avisar("Hoje o lote em português sai dublado em inglês.")
    catalogo = catalogo_do_canal()
    for roteiro_id in lote:
        if ja >= meta_longos:
            break
        if TRAVA.exists():
            TRAVA.touch()
        item = buscar(roteiro_id)
        if not item or item.get("enUrl"):
            continue
        episodio = episodio_ingles(item, regras)
        titulo = str(episodio["titulo"])
        pasta = OUTPUT / f"roteiro-{roteiro_id}-en"
        video = pasta / "video.mp4"
        thumb = pasta / "thumb.jpg"
        achado = achar_no_canal(titulo, catalogo)
        if achado:
            marcar_en(roteiro_id, achado["url"])
            ja += 1
            _marcar_dia(titulo, achado["url"], ja, lote)
            avisar(f"{titulo} já está no ar em inglês. Pulando.")
            continue
        if not video.is_file() or not thumb.is_file():
            avisar(f"Gerando em inglês: {titulo}...")

            def progresso(atual: int, total: int, nome: str = titulo) -> None:
                avisar(f"Desenhando {nome}: quadro {atual} de {total}")

            render_episode(episodio, on_progress=progresso)
        catalogo = catalogo_do_canal()
        achado = achar_no_canal(titulo, catalogo)
        if achado:
            marcar_en(roteiro_id, achado["url"])
            ja += 1
            _marcar_dia(titulo, achado["url"], ja, lote)
            avisar(f"{titulo} já está no canal. Pulando.")
            continue
        avisar(f"Enviando em inglês: {titulo}...")
        try:
            url = upload_video(video, thumb, episodio)
        except Exception as exc:
            if _cota_esgotada(exc):
                mensagem = f"Postados hoje: {ja}. O YouTube fechou a cota do dia. {_aviso_amanha()}"
                avisar(mensagem)
                return mensagem
            raise
        marcar_en(roteiro_id, url)
        ja += 1
        _marcar_dia(titulo, url, ja, lote)
        catalogo.append({"title": titulo, "url": url, "noAr": False})
        avisar(f"Inglês {ja} de {meta_longos}: {titulo}. {url}")
    if meta_shorts:
        feitos = sum(1 for roteiro_id in lote if (buscar(roteiro_id) or {}).get("enShortUrl"))
        for roteiro_id in lote:
            if feitos >= meta_shorts:
                break
            if TRAVA.exists():
                TRAVA.touch()
            item = buscar(roteiro_id)
            if not item or item.get("enShortUrl") or not item.get("enUrl"):
                continue
            video = OUTPUT / f"roteiro-{roteiro_id}-en" / "video.mp4"
            if not video.is_file():
                continue
            episodio = episodio_ingles(item, regras)
            titulo = str(episodio["titulo"])
            avisar(f"Criando Short em inglês de {titulo}...")
            destino = video.with_name("short.mp4")
            criar_short(video, destino)
            try:
                url = upload_short(destino, video.with_name("thumb.jpg"), episodio)
            except Exception as exc:
                if _cota_esgotada(exc):
                    mensagem = (
                        f"Longos em inglês postados. Shorts pararam na cota do YouTube. "
                        f"Postados hoje: {ja}. {_aviso_amanha()}"
                    )
                    avisar(mensagem)
                    return mensagem
                raise
            marcar_en_short(roteiro_id, url)
            ja += 1
            feitos += 1
            _marcar_dia(titulo, url, ja, lote)
            avisar(f"Short em inglês {feitos} de {meta_shorts}: {titulo}. {url}")
    mensagem = f"Envios de hoje, em inglês: {ja}. {_aviso_amanha()}"
    avisar(mensagem)
    return mensagem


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
        mensagem = f"Hoje já foram postados {ja} episódios. {_aviso_amanha()}"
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
        from fazenda.ingles import dia_em_ingles

        if not sem_limite and dia_em_ingles():
            return _postar_ingles(regras, avisar, int(meta_longos or 50), int(meta_shorts or 0), ja)

        from painel.app import episodio_de

        avisar("Hoje o lote novo sai em português.")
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
                            f"Postados hoje: {ja}. O YouTube fechou a cota do dia. {_aviso_amanha()}"
                        )
                        avisar(mensagem)
                        return mensagem
                    raise
                marcar_youtube(str(item["id"]), url)
                ja += 1
                ids.append(str(item["id"]))
                if not sem_limite:
                    _guardar_lote(ids)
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
                            f"Postados hoje: {ja}. {_aviso_amanha()}"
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
                f"Shorts feitos a partir deles, até {meta_shorts}. {_aviso_amanha()}"
            )
        elif limite is not None and ja >= limite:
            mensagem = f"Postados hoje: {ja} de {limite}. {_aviso_amanha()}"
        else:
            mensagem = f"Fila encerrada. Postados hoje: {ja}."
        avisar(mensagem)
        return mensagem
    finally:
        _soltar(fd)


def postar_restantes(regras: dict, avisar=None) -> str:
    """Publica o que ainda falta, sem esperar a cota diária."""
    return postar_proximo(regras, avisar, sem_limite=True)
