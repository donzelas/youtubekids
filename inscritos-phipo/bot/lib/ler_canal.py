"""Lê inscritos e vídeos recentes da Fazenda do Phipo. Não imprime credenciais."""

import json
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(RAIZ))

from googleapiclient.discovery import build

from fazenda.upload import _credentials


def main() -> None:
    youtube = build("youtube", "v3", credentials=_credentials())
    canais = youtube.channels().list(
        part="statistics,snippet,contentDetails",
        mine=True,
        maxResults=1,
    ).execute()
    itens = canais.get("items") or []
    if not itens:
        print(json.dumps({"erro": "O YouTube não devolveu o canal."}, ensure_ascii=False))
        return

    canal = itens[0]
    stats = canal.get("statistics") or {}
    snippet = canal.get("snippet") or {}
    playlist = canal["contentDetails"]["relatedPlaylists"]["uploads"]
    resposta = youtube.playlistItems().list(
        part="snippet",
        playlistId=playlist,
        maxResults=30,
    ).execute()

    ids: list[str] = []
    meta: dict[str, dict] = {}
    for item in resposta.get("items") or []:
        trecho = item.get("snippet") or {}
        video_id = (trecho.get("resourceId") or {}).get("videoId")
        if not video_id:
            continue
        ids.append(video_id)
        meta[video_id] = {
            "id": video_id,
            "titulo": trecho.get("title") or "",
            "publicadoEm": trecho.get("publishedAt") or "",
            "url": f"https://youtu.be/{video_id}",
        }

    if ids:
        detalhe = youtube.videos().list(
            part="statistics",
            id=",".join(ids),
        ).execute()
        for video in detalhe.get("items") or []:
            video_id = video["id"]
            numeros = video.get("statistics") or {}
            if video_id not in meta:
                continue
            meta[video_id]["visualizacoes"] = int(numeros.get("viewCount") or 0)
            meta[video_id]["curtidas"] = int(numeros.get("likeCount") or 0)

    ocultos = bool(stats.get("hiddenSubscriberCount"))
    print(
        json.dumps(
            {
                "canal": snippet.get("title") or "Fazenda do Phipo",
                "inscritos": None if ocultos else int(stats.get("subscriberCount") or 0),
                "inscritosOcultos": ocultos,
                "visualizacoesTotais": int(stats.get("viewCount") or 0),
                "videosNoCanal": int(stats.get("videoCount") or 0),
                "aviso": (
                    "A API do YouTube não devolve a série histórica de inscritos. "
                    "Estes números são o total atual e os 30 vídeos mais recentes."
                ),
                "videosRecentes": [meta[video_id] for video_id in ids],
            },
            ensure_ascii=False,
        )
    )


if __name__ == "__main__":
    main()
