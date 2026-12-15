"""Envia o episódio como não listado e feito para crianças."""

from __future__ import annotations

from pathlib import Path

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

from fazenda.paths import TOKEN, YOUTUBE_SCOPES


def _credentials() -> Credentials:
    if not TOKEN.exists():
        raise FileNotFoundError(
            "Ainda não há autorização do YouTube. Rode: python auth.py"
        )
    creds = Credentials.from_authorized_user_file(str(TOKEN), YOUTUBE_SCOPES)
    if creds.expired and creds.refresh_token:
        creds.refresh(Request())
        TOKEN.write_text(creds.to_json(), encoding="utf-8")
    return creds


_HASHTAGS = [
    "#FazendaDoPhipo",
    "#Phipo",
    "#DesenhoInfantil",
    "#MusicaInfantil",
    "#Historinha",
    "#Criancas",
    "#Educativo",
    "#Bebe",
    "#Fazenda",
    "#AnimacaoInfantil",
    "#KidsSongs",
    "#NurseryRhymes",
    "#CancaoInfantil",
    "#AprenderBrincando",
    "#CanalInfantil",
]
_HASHTAGS_TEMA = [
    ("galinh", "#Galinhas"),
    ("pintinh", "#Pintinhos"),
    ("ovo", "#Ovos"),
    ("água", "#Agua"),
    ("agua", "#Agua"),
    ("trator", "#Trator"),
    ("horta", "#Horta"),
    ("vaca", "#Vaca"),
    ("cocoric", "#Cocorico"),
    ("contar", "#Numeros"),
    ("número", "#Numeros"),
    ("numero", "#Numeros"),
    ("cor ", "#Cores"),
]
_PALAVRAS = [
    "Fazenda do Phipo",
    "Phipo",
    "desenho infantil",
    "música infantil",
    "historinha infantil",
    "crianças",
    "criança de 2 a 5 anos",
    "bebê",
    "canção infantil",
    "música para bebê",
    "desenho animado",
    "animação infantil",
    "educativo",
    "aprender brincando",
    "fazenda",
    "animais da fazenda",
    "galinha",
    "galinhas",
    "pintinho",
    "pintinhos",
    "ovo",
    "ovos",
    "cocoricó",
    "água",
    "cuidar dos animais",
    "alimentar galinhas",
    "kids songs",
    "nursery rhymes",
    "children songs",
    "toddler songs",
    "granja",
    "niños",
    "música para niños",
    "dibujo animado",
    "canciones infantiles",
    "Cocó",
    "Lili",
    "Pipoca",
    "hipopótamo",
    "bom dia amiguinhos",
    "sem susto",
    "feito para crianças",
]


def _texto_busca(episode: dict) -> str:
    pedacos = [str(episode.get("titulo") or episode.get("title") or "")]
    for cena in episode.get("cenas") or []:
        pedacos.append(str(cena.get("titulo") or ""))
    for linha in episode.get("lines") or []:
        pedacos.append(str(linha.get("text") or ""))
    return " ".join(pedacos).lower()


def _titulo_youtube(episode: dict) -> str:
    titulo = str(episode.get("titulo") or episode.get("title") or "A Fazenda do Phipo").strip()
    titulo = titulo.replace("<", "").replace(">", "")
    if "phipo" not in titulo.lower():
        titulo = f"{titulo} | Fazenda do Phipo"
    return titulo[:100]


def _hashtags(texto: str) -> list[str]:
    escolhidas = ["#FazendaDoPhipo", "#Phipo", "#DesenhoInfantil"]
    for chave, tag in _HASHTAGS_TEMA:
        if chave in texto and tag not in escolhidas:
            escolhidas.append(tag)
    for tag in _HASHTAGS:
        if tag not in escolhidas:
            escolhidas.append(tag)
        if len(escolhidas) == 15:
            break
    return escolhidas[:15]


def _limpar_tag(palavra: str) -> str:
    limpa = "".join(letra for letra in palavra if letra.isalnum() or letra in " -")
    return " ".join(limpa.split())[:30]


_PALAVRAS_EN = [
    "Phipos Farm",
    "Phipo",
    "kids cartoon",
    "toddler",
    "preschool",
    "farm animals",
    "nursery rhymes",
    "kids songs",
    "hippo",
    "educational",
    "baby songs",
    "learn and play",
    "farm",
    "children",
    "cartoon",
    "made for kids",
    "farm story",
    "kids video",
]
_HASHTAGS_EN = [
    "#PhiposFarm",
    "#Phipo",
    "#KidsCartoon",
    "#Toddler",
    "#Preschool",
    "#FarmAnimals",
    "#NurseryRhymes",
    "#KidsSongs",
    "#Educational",
    "#BabySongs",
    "#Hippo",
    "#Children",
    "#Farm",
    "#Cartoon",
    "#LearnAndPlay",
]


def _em_ingles(episode: dict) -> bool:
    return str(episode.get("language") or "").lower().startswith("en")


def _tags(texto: str, palavras: list[str] | None = None) -> list[str]:
    del texto
    escolhidas: list[str] = []
    for palavra in palavras or _PALAVRAS:
        tag = _limpar_tag(palavra)
        if len(tag) < 2 or any(tag.lower() == atual.lower() for atual in escolhidas):
            continue
        tentativa = escolhidas + [tag]
        if len(",".join(tentativa).encode("utf-8")) > 400:
            break
        escolhidas.append(tag)
    return escolhidas


def _capitulos(episode: dict) -> list[str]:
    cenas = episode.get("cenas") or []
    if len(cenas) < 3:
        return []
    cursor = 0
    linhas = []
    for cena in cenas:
        minutos, resto = divmod(int(cursor), 60)
        nome = str(cena.get("titulo") or "Cena").strip().capitalize()
        linhas.append(f"{minutos:02d}:{resto:02d} {nome}")
        cursor += float(cena.get("segundos") or 0)
    if not linhas or not linhas[0].startswith("00:00"):
        return []
    return linhas


def _publicacao_ingles(episode: dict) -> dict:
    titulo = _titulo_youtube(episode)
    falas = []
    for linha in episode.get("lines") or []:
        frase = str(linha.get("text") or "").strip()
        if frase and frase not in falas:
            falas.append(frase)
    capitulos = _capitulos(episode)
    partes = [
        titulo,
        "",
        "A musical story from Phipo's Farm for kids ages 2 to 5.",
        "Phipo is a cheerful hippo who cares for the farm animals, sings, and teaches gently.",
        "",
        "Watch it with your child. The story has a beginning, a job, and an ending, with no scares.",
    ]
    if falas[:12]:
        partes.extend(["", "What your child hears:"])
        partes.extend(f"- {frase}" for frase in falas[:12])
    if capitulos:
        partes.extend(["", "Chapters:"])
        partes.extend(capitulos)
    partes.extend(["", "Made for kids. An original cartoon from Phipo's Farm.", "", " ".join(_HASHTAGS_EN)])
    return {
        "title": titulo,
        "description": "\n".join(partes).strip()[:4900],
        "tags": _tags("", _PALAVRAS_EN),
    }


def montar_publicacao(episode: dict) -> dict:
    if _em_ingles(episode):
        return _publicacao_ingles(episode)
    texto = _texto_busca(episode)
    titulo = _titulo_youtube(episode)
    hashtags = _hashtags(texto)
    falas = []
    for linha in episode.get("lines") or []:
        frase = str(linha.get("text") or "").strip()
        if frase and frase not in falas:
            falas.append(frase)
    amostra = falas[:12]
    capitulos = _capitulos(episode)
    partes = [
        titulo,
        "",
        "Historinha musical da Fazenda do Phipo para crianças de 2 a 5 anos.",
        "O Phipo é um hipopótamo alegre que cuida dos animais da fazenda, canta e ensina com calma.",
        "",
        "Assista junto com a criança. A história tem começo, tarefa e fim, sem susto.",
    ]
    if amostra:
        partes.extend(["", "O que a criança ouve:"])
        partes.extend(f"- {frase}" for frase in amostra)
    if capitulos:
        partes.extend(["", "Capítulos:"])
        partes.extend(capitulos)
    partes.extend(
        [
            "",
            "Feito para crianças. Desenho original da Fazenda do Phipo.",
            "",
            " ".join(hashtags),
        ]
    )
    descricao = "\n".join(partes).strip()
    return {"title": titulo, "description": descricao[:4900], "tags": _tags(texto)}


def _normalizar_titulo(titulo: str) -> str:
    texto = titulo.casefold().replace("–", "-").replace("—", "-")
    texto = " ".join(texto.split())
    for sufixo in (" | fazenda do phipo", " - fazenda do phipo"):
        if texto.endswith(sufixo):
            texto = texto[: -len(sufixo)].strip()
    return texto


def catalogo_do_canal() -> list[dict]:
    """Lista os vídeos do canal e diz quais já terminaram de processar."""
    youtube = build("youtube", "v3", credentials=_credentials())
    canais = youtube.channels().list(part="contentDetails", mine=True, maxResults=1).execute()
    itens = canais.get("items") or []
    if not itens:
        return []
    playlist = itens[0]["contentDetails"]["relatedPlaylists"]["uploads"]
    titulos: dict[str, str] = {}
    pagina = None
    while True:
        resposta = youtube.playlistItems().list(
            part="snippet",
            playlistId=playlist,
            maxResults=50,
            pageToken=pagina,
        ).execute()
        for item in resposta.get("items") or []:
            video_id = item.get("snippet", {}).get("resourceId", {}).get("videoId")
            if video_id:
                titulos[video_id] = item.get("snippet", {}).get("title") or ""
        pagina = resposta.get("nextPageToken")
        if not pagina:
            break
    prontos = []
    identificadores = list(titulos)
    for inicio in range(0, len(identificadores), 50):
        lote = identificadores[inicio : inicio + 50]
        detalhe = youtube.videos().list(part="status", id=",".join(lote)).execute()
        for video in detalhe.get("items") or []:
            status = video.get("status") or {}
            envio = status.get("uploadStatus") or ""
            if envio in {"failed", "rejected", "deleted"}:
                continue
            video_id = video["id"]
            prontos.append(
                {
                    "id": video_id,
                    "title": titulos.get(video_id, ""),
                    "url": f"https://youtu.be/{video_id}",
                    "noAr": envio == "processed",
                }
            )
    return prontos


def audiencia_do_canal() -> list[dict]:
    """Junta o catálogo com o número de visualizações de cada vídeo."""
    youtube = build("youtube", "v3", credentials=_credentials())
    catalogo = catalogo_do_canal()
    identificadores = [video["id"] for video in catalogo if video.get("id")]
    vistas: dict[str, int] = {}
    for inicio in range(0, len(identificadores), 50):
        lote = identificadores[inicio : inicio + 50]
        detalhe = youtube.videos().list(part="statistics", id=",".join(lote)).execute()
        for video in detalhe.get("items") or []:
            vistas[video["id"]] = int((video.get("statistics") or {}).get("viewCount") or 0)
    for video in catalogo:
        video["views"] = vistas.get(video["id"], 0)
    return catalogo


def achar_no_canal(titulo: str, catalogo: list[dict] | None = None) -> dict | None:
    alvo = _normalizar_titulo(titulo)
    if not alvo:
        return None
    for video in catalogo if catalogo is not None else catalogo_do_canal():
        if _normalizar_titulo(video.get("title") or "") == alvo:
            return video
    return None


def titulo_short(titulo: str) -> str:
    sufixo = " #Shorts"
    base = titulo.strip()
    if base.lower().endswith("#shorts"):
        return base[:100]
    if len(base) + len(sufixo) <= 100:
        return base + sufixo
    return base[: 100 - len(sufixo)].rstrip() + sufixo


def upload_short(video: Path, thumbnail: Path, episode: dict) -> str:
    youtube = build("youtube", "v3", credentials=_credentials())
    titulo = titulo_short(str(episode.get("titulo") or "A Fazenda do Phipo"))
    if _em_ingles(episode):
        descricao = (
            f"{titulo}\n\n"
            "A little story from Phipo's Farm for kids ages 2 to 5.\n\n"
            "#Shorts #PhiposFarm #Phipo #KidsCartoon"
        )
        tags = _tags("", _PALAVRAS_EN)
    else:
        descricao = (
            f"{titulo}\n\n"
            "Um pedacinho da Fazenda do Phipo para crianças de 2 a 5 anos.\n\n"
            "#Shorts #FazendaDoPhipo #Phipo #DesenhoInfantil"
        )
        tags = _tags("")
    body = {
        "snippet": {
            "title": titulo,
            "description": descricao,
            "tags": tags,
            "categoryId": "1",
            "defaultLanguage": episode.get("language") or "pt-BR",
            "defaultAudioLanguage": episode.get("language") or "pt-BR",
        },
        "status": {
            "privacyStatus": episode.get("privacyStatus", "public"),
            "selfDeclaredMadeForKids": bool(episode.get("madeForKids", True)),
        },
    }
    media = MediaFileUpload(str(video), mimetype="video/mp4", resumable=True, chunksize=8 * 1024 * 1024)
    request = youtube.videos().insert(part="snippet,status", body=body, media_body=media)
    response = None
    while response is None:
        status, response = request.next_chunk()
        if status:
            print(f"short {int(status.progress() * 100)}%")
    video_id = response["id"]
    if thumbnail.is_file():
        youtube.thumbnails().set(videoId=video_id, media_body=MediaFileUpload(str(thumbnail)))
    return f"https://youtu.be/{video_id}"


def upload_video(video: Path, thumbnail: Path, episode: dict) -> str:
    youtube = build("youtube", "v3", credentials=_credentials())
    publicacao = montar_publicacao(episode)
    body = {
        "snippet": {
            "title": publicacao["title"],
            "description": publicacao["description"],
            "tags": publicacao["tags"],
            "categoryId": "1",
            "defaultLanguage": episode.get("language") or "pt-BR",
            "defaultAudioLanguage": episode.get("language") or "pt-BR",
        },
        "status": {
            "privacyStatus": episode.get("privacyStatus", "unlisted"),
            "selfDeclaredMadeForKids": bool(episode.get("madeForKids", True)),
        },
    }
    media = MediaFileUpload(str(video), mimetype="video/mp4", resumable=True, chunksize=8 * 1024 * 1024)
    request = youtube.videos().insert(part="snippet,status", body=body, media_body=media)
    response = None
    while response is None:
        status, response = request.next_chunk()
        if status:
            print(f"envio {int(status.progress() * 100)}%")
    video_id = response["id"]
    youtube.thumbnails().set(videoId=video_id, media_body=MediaFileUpload(str(thumbnail)))
    return f"https://youtu.be/{video_id}"
