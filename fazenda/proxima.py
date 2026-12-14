"""Quando uma leva de 15 acaba, cria a próxima pelos vídeos mais vistos."""

from __future__ import annotations

import json

from fazenda.leitor import _episodio_da_lista, ler_fila, salvar_fila
from fazenda.paths import ROOT
from fazenda.upload import _normalizar_titulo, audiencia_do_canal

ABERTURA = [
    "Vem pra fazenda, vem aprender,",
    "Tem muita coisa pra gente fazer!",
    "Com o Phipo vamos brincar,",
    "E dos bichinhos vamos cuidar!",
]
ENCERRAMENTO = [
    "Na fazenda do Phipo é assim,",
    "Tem carinho do começo ao fim!",
    "Vamos juntos aprender,",
    "Logo a gente vai se ver!",
]
SERIE = "A Fazenda do Phipo"
BANCO = {
    "galinheiro": [
        "O milho da galinha Cocó",
        "Os pintinhos amarelos",
        "Os pintinhos e os ovos",
        "A galinha que cisca",
        "O ninho da galinha",
        "Chamando as galinhas",
    ],
    "feno": [
        "O leite da vaquinha",
        "A vaquinha no pasto",
        "O sino da vaca",
        "A lã da ovelhinha",
        "O feno da ovelha",
        "A ovelha no cercado",
    ],
    "horta": [
        "A cenoura laranja",
        "A horta do Phipo",
        "A maçã vermelhinha",
        "O mel da abelhinha",
        "Plantando alface",
        "A cesta da horta",
    ],
    "agua": [
        "Os patinhos nadando",
        "A água do lago",
        "O pato que mergulha",
        "O banho de sabão",
        "Lavando as botas no lago",
        "Os peixinhos do lago",
    ],
    "trator": [
        "O trator vermelho",
        "Phipo dirige o trator",
        "A roda do trator",
        "O trator leva o milho",
        "O trator na horta",
        "A buzina do trator",
    ],
    "caminhada": [
        "O cavalinho amigo",
        "O trote do cavalinho",
        "A corrida até o portão",
        "Phipo e o cavalinho",
        "A corrida no pasto",
        "O cavalinho na estrada",
    ],
    "danca": [
        "A dança do espantalho",
        "O piquenique na grama",
        "Dançando com os bichos",
        "A música do espantalho",
        "O piquenique da cesta",
        "A festa do espantalho",
    ],
    "fim": [
        "A estrela da noite",
        "Boa noite, Phipo",
        "A lua na noite",
        "A noite no celeiro",
        "O soninho da noite",
        "A fazenda de noite",
    ],
    "manha": [
        "O sol da manhã",
        "Bom dia, fazendinha",
        "O galo da manhã",
        "Abrindo a porteira",
        "A manhã do Phipo",
        "O céu da manhã",
    ],
}
FATIAS = (5, 4, 3, 2, 1)


def _voz() -> str:
    arquivo = ROOT / "regras.json"
    if not arquivo.is_file():
        return "pt-BR-FranciscaNeural"
    dados = json.loads(arquivo.read_text(encoding="utf-8"))
    return str(dados.get("voz") or "pt-BR-FranciscaNeural")


def _pontos(videos: list[dict]) -> dict[str, int]:
    from fazenda.leitor import _pose_do_episodio

    pontos: dict[str, int] = {}
    for video in videos:
        pose = _pose_do_episodio(str(video.get("title") or ""))
        if pose not in BANCO:
            pose = "manha"
        pontos[pose] = pontos.get(pose, 0) + int(video.get("views") or 0)
    return pontos


def _fatias(pontos: dict[str, int]) -> list[str]:
    ranking = [pose for pose, _vistas in sorted(pontos.items(), key=lambda par: par[1], reverse=True)]
    for pose in BANCO:
        if pose not in ranking:
            ranking.append(pose)
    fatias: list[str] = []
    for indice, pose in enumerate(ranking):
        quantidade = FATIAS[indice] if indice < len(FATIAS) else 0
        fatias.extend([pose] * quantidade)
        if len(fatias) >= 15:
            return fatias[:15]
    return fatias[:15]


def _atividade(pose: str, usados: set[str]) -> str:
    for nome in BANCO[pose]:
        titulo = f"{SERIE} – {nome}"
        if _normalizar_titulo(titulo) not in usados and _normalizar_titulo(nome) not in usados:
            return nome
    extra = len(usados) + 1
    return f"{BANCO[pose][0]} {extra}"


def montar_leva(itens: list[dict], videos: list[dict]) -> list[dict]:
    usados = {_normalizar_titulo(str(item.get("titulo") or "")) for item in itens}
    usados.update(_normalizar_titulo(str(video.get("title") or "")) for video in videos)
    numeros = [int(item["id"]) for item in itens if str(item.get("id") or "").isdigit()]
    numero = max(numeros, default=0)
    anteriores = {str(item.get("titulo") or ""): item for item in itens}
    voz = _voz()
    novos = []
    for pose in _fatias(_pontos(videos)):
        numero += 1
        atividade = _atividade(pose, usados)
        item = _episodio_da_lista(numero, atividade, SERIE, ABERTURA, ENCERRAMENTO, "", anteriores, voz)
        item["status"] = "na fila"
        item["avisos"] = [f"Leva nova, no tema mais visto: {pose}."]
        usados.add(_normalizar_titulo(item["titulo"]))
        novos.append(item)
    return novos


def completar_se_acabou(avisar=None) -> list[dict]:
    avisar = avisar or (lambda _mensagem: None)
    itens = ler_fila()
    if not itens or any(not item.get("youtubeUrl") for item in itens):
        return []
    avisar("A leva acabou. Medindo as visualizações para criar os próximos 15...")
    videos = audiencia_do_canal()
    novos = montar_leva(itens, videos)
    if not novos:
        return []
    salvar_fila(itens + novos)
    avisar(f"Entrou uma leva nova com {len(novos)} episódios.")
    return novos
