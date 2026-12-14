"""Painel local para treinar e testar a Fazenda do Phipo."""

from __future__ import annotations

import json
import re
import sys
import threading
from io import BytesIO
from pathlib import Path

from flask import Flask, jsonify, render_template, request, send_file

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from auth import canal_autorizado  # noqa: E402
from fazenda.audio import _speak  # noqa: E402
from fazenda.draw import compose  # noqa: E402
from fazenda.leitor import buscar, ler_fila, marcar_gerado, marcar_youtube, organizar, proximo  # noqa: E402
from fazenda.paths import (  # noqa: E402
    CHANNEL_ID,
    CHANNEL_NAME,
    CLIENT_SECRET,
    EPISODES,
    OUTPUT,
    TOKEN,
    YOUTUBE_SCOPES,
)
from fazenda.render import render_episode  # noqa: E402
from fazenda.agenda import postar_proximo  # noqa: E402
from fazenda.upload import achar_no_canal, upload_video  # noqa: E402
from google.oauth2.credentials import Credentials  # noqa: E402
from google_auth_oauthlib.flow import InstalledAppFlow  # noqa: E402

REGRAS_PATH = ROOT / "regras.json"
CENAS = {
    "abertura",
    "manha",
    "comida",
    "caminhada",
    "galinheiro",
    "agua",
    "ovos",
    "danca",
    "horta",
    "feno",
    "trator",
    "cerca",
    "fim",
}
VOZES = [
    "pt-BR-FranciscaNeural",
    "pt-BR-AntonioNeural",
    "pt-BR-ThalitaNeural",
]
ESTADO = {
    "video": "ocioso",
    "video_msg": "",
    "video_url": "",
    "auth": "ocioso",
    "auth_msg": "",
    "auto": "ocioso",
    "auto_msg": "",
}
TRAVA = threading.Lock()
ENVIO = threading.Lock()

app = Flask(__name__)


def regras_padrao() -> dict:
    return json.loads(REGRAS_PATH.read_text(encoding="utf-8")) if REGRAS_PATH.exists() else {}


def ler_regras(corpo: dict | None = None) -> dict:
    base = regras_padrao()
    if corpo:
        base.update(corpo)
    base["maxSilabas"] = int(base.get("maxSilabas") or 18)
    base["repeats"] = int(base.get("repeats") or 1)
    base["madeForKids"] = bool(base.get("madeForKids", True))
    linhas = []
    for item in base.get("lines") or []:
        linhas.append(
            {
                "text": str(item.get("text", "")).strip(),
                "pose": item.get("cena") or item.get("pose") if (item.get("cena") or item.get("pose")) in CENAS else "manha",
            }
        )
    base["lines"] = linhas
    return base


def salvar_regras(regras: dict) -> None:
    REGRAS_PATH.write_text(json.dumps(regras, ensure_ascii=False, indent=2), encoding="utf-8")


def episodio_de(regras: dict, item: dict) -> dict:
    return {
        "id": f"roteiro-{item['id']}",
        "title": f"{item['titulo']} | {CHANNEL_NAME}",
        "description": regras.get("instrucoes") or item["titulo"],
        "language": "pt-BR",
        "voice": regras.get("voz") or VOZES[0],
        "rate": regras.get("rate") or "-12%",
        "pitch": regras.get("pitch") or "+8Hz",
        "repeats": regras["repeats"],
        "privacyStatus": regras.get("privacyStatus") or "unlisted",
        "madeForKids": regras["madeForKids"],
        "lines": item["lines"],
        "cenas": item.get("cenas") or [],
        "titulo": item.get("titulo") or "",
    }


def _id_ok(roteiro_id: str) -> bool:
    return bool(re.fullmatch(r"[A-Za-z0-9_-]{1,40}", roteiro_id))


def caminho_video(roteiro_id: str) -> Path:
    return OUTPUT / f"roteiro-{roteiro_id}" / "video.mp4"


def caminho_thumb(roteiro_id: str) -> Path:
    return OUTPUT / f"roteiro-{roteiro_id}" / "thumb.jpg"


def anexar_video(itens: list[dict]) -> list[dict]:
    prontos = []
    for item in itens:
        copia = dict(item)
        video = caminho_video(str(item.get("id") or ""))
        if video.is_file():
            copia["videoUrl"] = f"/midia/{item['id']}/video.mp4"
            copia["videoAtualizado"] = int(video.stat().st_mtime)
        prontos.append(copia)
    return prontos


def status_canal() -> dict:
    if not TOKEN.exists():
        return {"ok": False, "msg": "Canal ainda não autorizado."}
    try:
        creds = Credentials.from_authorized_user_file(str(TOKEN), YOUTUBE_SCOPES)
        canal_autorizado(creds)
    except SystemExit as exc:
        return {"ok": False, "msg": str(exc)}
    except Exception as exc:
        return {"ok": False, "msg": str(exc)}
    return {"ok": True, "msg": f"Autorizado em {CHANNEL_NAME}.", "channelId": CHANNEL_ID}


@app.get("/")
def inicio():
    return render_template(
        "index.html",
        regras=ler_regras(),
        vozes=VOZES,
        poses=sorted(CENAS),
        canal=CHANNEL_NAME,
        channel_id=CHANNEL_ID,
    )


@app.get("/api/regras")
def api_regras():
    return jsonify(ler_regras())


@app.post("/api/regras")
def api_salvar():
    regras = ler_regras(request.get_json(force=True))
    salvar_regras(regras)
    return jsonify({"ok": True})


@app.get("/api/roteiros")
def api_roteiros():
    return jsonify({"itens": anexar_video(ler_fila())})


@app.post("/api/roteiros/ler")
def api_ler():
    corpo = request.get_json(force=True)
    texto = str(corpo.get("texto") or "").strip()
    if not texto:
        return jsonify({"ok": False, "msg": "Cole os roteiros antes de ler."}), 400
    regras = ler_regras(corpo)
    salvar_regras(regras)
    dados = organizar(texto, regras)
    dados["itens"] = anexar_video(dados["itens"])
    return jsonify({"ok": True, **dados})


@app.post("/api/desenho")
def api_desenho():
    corpo = request.get_json(force=True)
    primeira = (corpo.get("lines") or [{}])[0]
    pose = corpo.get("pose") or primeira.get("pose")
    pose = pose if pose in CENAS else "manha"
    texto = str(corpo.get("text") or primeira.get("text") or "Phipo dança")[:80]
    fase = float(corpo.get("phase") or 0.35)
    frame = compose(pose, max(0.0, min(fase, 1.0)), texto)
    buffer = BytesIO()
    frame.save(buffer, format="JPEG", quality=85)
    buffer.seek(0)
    return send_file(buffer, mimetype="image/jpeg", download_name="quadro.jpg")


@app.post("/api/voz")
def api_voz():
    corpo = request.get_json(force=True)
    texto = str(corpo.get("text") or "").strip()
    if not texto:
        return jsonify({"ok": False, "msg": "Escreva uma frase para ouvir."}), 400
    voz = corpo.get("voz") if corpo.get("voz") in VOZES else VOZES[0]
    destino = OUTPUT / "painel"
    destino.mkdir(parents=True, exist_ok=True)
    arquivo = destino / "amostra.mp3"

    import asyncio

    asyncio.run(_speak(texto, voz, arquivo, corpo.get("rate") or "-12%", corpo.get("pitch") or "+8Hz"))
    return send_file(arquivo, mimetype="audio/mpeg")


@app.post("/api/video")
def api_video():
    if not TRAVA.acquire(blocking=False):
        return jsonify({"ok": False, "msg": "Já existe uma geração em andamento."}), 409
    corpo = request.get_json(force=True)
    regras = ler_regras(corpo)
    salvar_regras(regras)
    item = buscar(str(corpo.get("roteiroId") or "")) or proximo()
    if not item:
        TRAVA.release()
        return jsonify({"ok": False, "msg": "Não há roteiro na fila. Cole os textos e peça para ler."}), 400
    episodio = episodio_de(regras, item)
    EPISODES.mkdir(parents=True, exist_ok=True)
    (EPISODES / f"{episodio['id']}.json").write_text(
        json.dumps(episodio, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    roteiro_id = item["id"]
    ESTADO["video"] = "gerando"
    ESTADO["video_msg"] = f"Gerando {item['titulo']}..."
    ESTADO["video_url"] = ""

    def trabalho() -> None:
        try:
            def progresso(atual: int, total: int) -> None:
                ESTADO["video_msg"] = f"Desenhando quadro {atual} de {total}"

            resultado = render_episode(episodio, on_progress=progresso)
            marcar_gerado(roteiro_id)
            ESTADO["video"] = "pronto"
            ESTADO["video_msg"] = "Vídeo pronto para assistir."
            ESTADO["roteiro_id"] = roteiro_id
            ESTADO["video_url"] = "/midia/video.mp4"
            ESTADO["video_path"] = str(resultado["video"])
            ESTADO["thumb_path"] = str(resultado["thumbnail"])
        except Exception as exc:
            ESTADO["video"] = "erro"
            ESTADO["video_msg"] = str(exc)
        finally:
            TRAVA.release()

    threading.Thread(target=trabalho, daemon=True).start()
    return jsonify({"ok": True, "msg": "Geração começou."})


@app.get("/api/video/status")
def api_video_status():
    return jsonify(
        {
            "estado": ESTADO["video"],
            "msg": ESTADO["video_msg"],
            "url": ESTADO["video_url"],
        }
    )


@app.get("/midia/<roteiro_id>/video.mp4")
def midia_por_roteiro(roteiro_id: str):
    if not _id_ok(roteiro_id):
        return jsonify({"ok": False, "msg": "Vídeo não encontrado."}), 404
    caminho = caminho_video(roteiro_id)
    if not caminho.is_file():
        return jsonify({"ok": False, "msg": "Vídeo não encontrado."}), 404
    return send_file(caminho, mimetype="video/mp4", conditional=True)


@app.get("/midia/video.mp4")
def midia_video():
    caminho = Path(ESTADO.get("video_path") or "")
    if not caminho.is_file():
        roteiro_id = str(ESTADO.get("roteiro_id") or "")
        caminho = caminho_video(roteiro_id) if roteiro_id else caminho
    if not caminho.is_file():
        return jsonify({"ok": False, "msg": "Nenhum vídeo gerado ainda."}), 404
    return send_file(caminho, mimetype="video/mp4", conditional=True)


@app.get("/api/youtube")
def api_youtube():
    return jsonify(status_canal())


@app.post("/api/youtube/auth")
def api_youtube_auth():
    if ESTADO["auth"] == "abrindo":
        return jsonify({"ok": False, "msg": "A autorização já está aberta no navegador."}), 409
    if not CLIENT_SECRET.exists():
        return jsonify({"ok": False, "msg": "Falta o arquivo do cliente em senhas."}), 400
    ESTADO["auth"] = "abrindo"
    ESTADO["auth_msg"] = "Confirme o acesso na janela do Google."

    def trabalho() -> None:
        try:
            flow = InstalledAppFlow.from_client_secrets_file(str(CLIENT_SECRET), YOUTUBE_SCOPES)
            creds = flow.run_local_server(port=0, open_browser=True)
            canal_autorizado(creds)
            TOKEN.parent.mkdir(parents=True, exist_ok=True)
            TOKEN.write_text(creds.to_json(), encoding="utf-8")
            ESTADO["auth"] = "ok"
            ESTADO["auth_msg"] = f"Canal {CHANNEL_NAME} autorizado."
        except (Exception, SystemExit) as exc:
            ESTADO["auth"] = "erro"
            ESTADO["auth_msg"] = str(exc)

    threading.Thread(target=trabalho, daemon=True).start()
    return jsonify({"ok": True, "msg": ESTADO["auth_msg"]})


@app.get("/api/youtube/auth/status")
def api_youtube_auth_status():
    return jsonify({"estado": ESTADO["auth"], "msg": ESTADO["auth_msg"]})


def _fila_automatica(regras: dict) -> None:
    mensagem = postar_proximo(regras, lambda texto: ESTADO.__setitem__("auto_msg", texto))
    if mensagem.startswith("Já existe"):
        ESTADO["auto"] = "erro"
    else:
        ESTADO["auto"] = "pronto"
    ESTADO["auto_msg"] = mensagem


@app.post("/api/automatico")
def api_automatico():
    if ESTADO["auto"] == "rodando":
        return jsonify({"ok": False, "msg": "A fila já está rodando."}), 409
    if not TRAVA.acquire(blocking=False):
        return jsonify({"ok": False, "msg": "Espere a geração atual terminar."}), 409
    if not ENVIO.acquire(blocking=False):
        TRAVA.release()
        return jsonify({"ok": False, "msg": "Espere o envio atual terminar."}), 409
    if not TOKEN.exists():
        ENVIO.release()
        TRAVA.release()
        return jsonify({"ok": False, "msg": "Autorize o canal antes de fazer tudo."}), 400
    regras = ler_regras(request.get_json(silent=True) or {})
    salvar_regras(regras)
    ESTADO["auto"] = "rodando"
    ESTADO["auto_msg"] = "Consultando o canal..."

    def trabalho() -> None:
        try:
            _fila_automatica(regras)
        except Exception as exc:
            ESTADO["auto"] = "erro"
            ESTADO["auto_msg"] = str(exc)
        finally:
            ENVIO.release()
            TRAVA.release()

    threading.Thread(target=trabalho, daemon=True).start()
    return jsonify({"ok": True, "msg": ESTADO["auto_msg"]})


@app.get("/api/automatico/status")
def api_automatico_status():
    return jsonify({"estado": ESTADO["auto"], "msg": ESTADO["auto_msg"]})


@app.post("/api/youtube/enviar")
def api_enviar():
    if not ENVIO.acquire(blocking=False):
        return jsonify({"ok": False, "msg": "O envio já está em andamento."}), 409
    try:
        return _enviar()
    finally:
        ENVIO.release()


def _enviar():
    corpo = request.get_json(silent=True) or {}
    roteiro_id = str(corpo.get("roteiroId") or ESTADO.get("roteiro_id") or "")
    item = buscar(roteiro_id) if roteiro_id else None
    if item is None:
        for candidato in ler_fila():
            if caminho_video(str(candidato["id"])).is_file():
                item = candidato
                roteiro_id = str(candidato["id"])
                break
    video = caminho_video(roteiro_id) if roteiro_id else Path(ESTADO.get("video_path") or "")
    thumb = caminho_thumb(roteiro_id) if roteiro_id else Path(ESTADO.get("thumb_path") or "")
    if not video.is_file():
        video = Path(ESTADO.get("video_path") or "")
    if not thumb.is_file():
        thumb = Path(ESTADO.get("thumb_path") or "")
    if not video.is_file() or not thumb.is_file():
        return jsonify({"ok": False, "msg": "Gere o vídeo antes de enviar."}), 400
    if not item:
        return jsonify({"ok": False, "msg": "Não há roteiro para este vídeo."}), 400
    if item.get("youtubeUrl"):
        return jsonify({"ok": True, "url": item["youtubeUrl"], "jaEnviado": True})
    try:
        achado = achar_no_canal(str(item.get("titulo") or ""))
    except Exception as exc:
        return jsonify({"ok": False, "msg": str(exc)}), 400
    if achado:
        marcar_youtube(str(item["id"]), achado["url"])
        aviso = "Esse vídeo já está no ar." if achado.get("noAr") else "Esse vídeo já foi enviado e ainda está processando."
        return jsonify({"ok": True, "url": achado["url"], "jaEnviado": True, "msg": aviso})
    try:
        url = upload_video(video, thumb, episodio_de(ler_regras(), item))
    except Exception as exc:
        return jsonify({"ok": False, "msg": str(exc)}), 400
    marcar_youtube(str(item["id"]), url)
    return jsonify({"ok": True, "url": url})


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=8765, debug=False, threaded=True)
