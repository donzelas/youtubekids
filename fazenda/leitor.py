"""Lê uma leva de roteiros, agrupa os parecidos e reparte o trabalho."""

from __future__ import annotations

import json
import re
from datetime import datetime

from fazenda.paths import FILA

CENAS = [
    ("ovos", ["ovo", "ovos", "ninho", "cesta", "juntar", "apanhar"]),
    ("galinheiro", ["galinha", "galinhas", "milho", "pintinho", "alimentar", "alimenta", "comem"]),
    ("horta", ["horta", "regar", "regador", "planta", "tomate", "alface", "água", "agua"]),
    ("feno", ["feno", "vaca", "vacas", "celeiro", "palha"]),
    ("trator", ["trator", "dirigir", "dirige", "ligar", "motor"]),
    ("cerca", ["cerca", "portão", "portao", "fechar", "porteira"]),
    ("fim", ["sorri", "pronto", "descansa", "termina", "boa noite", "fim"]),
    ("manha", ["acorda", "acorda", "manhã", "manha", "amanhece", "sol", "começa", "comeca", "dia"]),
]


def silabas(texto: str) -> int:
    return len(re.findall(r"[aeiouáéíóúâêôãõü]+", texto.lower()))


def partir(texto: str) -> list[str]:
    limpo = texto.replace("\r\n", "\n").strip()
    if not limpo:
        return []
    partes = re.split(r"(?m)^(?=(?:roteiro\s*)?\d+\s*[\.\)\-:])", limpo)
    blocos = [parte.strip() for parte in partes if parte.strip()]
    if len(blocos) <= 1:
        blocos = [bloco.strip() for bloco in re.split(r"\n\s*\n+", limpo) if bloco.strip()]
    return blocos


def _titulo_e_corpo(bloco: str, nome: str) -> tuple[str, list[str]]:
    linhas = [linha.strip(" -\t") for linha in bloco.splitlines() if linha.strip()]
    if not linhas:
        return "", []
    linhas[0] = re.sub(r"^(?:roteiro\s*)?\d+\s*[\.\)\-:]\s*", "", linhas[0], flags=re.I).strip()
    primeira = linhas[0].lower()
    titulo_sozinho = (
        len(linhas) > 1
        and len(linhas[0].split()) <= 6
        and not primeira.startswith(nome.lower())
    )
    if titulo_sozinho:
        return linhas[0], linhas[1:]
    return linhas[0][:48], linhas


def _clausulas(linhas: list[str]) -> list[str]:
    pedacos = []
    for linha in linhas:
        if len(linha.split()) <= 14:
            pedacos.append(linha)
            continue
        for parte in re.split(r"[.!?]+|\s+e\s+|,\s*", linha):
            parte = parte.strip(" .")
            if parte:
                pedacos.append(parte)
    return pedacos


def cena_de(texto: str) -> str:
    baixo = texto.lower()
    for cena, chaves in CENAS:
        for chave in chaves:
            if re.search(rf"\b{re.escape(chave)}\b", baixo):
                return cena
    return "manha"


def tema_de(texto: str) -> str:
    cenas = [cena_de(linha) for linha in texto.splitlines() if linha.strip()]
    if not cenas:
        return "manha"
    return max(set(cenas), key=cenas.count)


def _fala(frase: str, limite: int) -> list[str]:
    frase = re.sub(r"\s+", " ", frase).strip(" .")
    if not frase:
        return []
    if silabas(frase) <= limite:
        return [frase]
    palavras = frase.split()
    meio = max(1, len(palavras) // 2)
    return _fala(" ".join(palavras[:meio]), limite) + _fala(" ".join(palavras[meio:]), limite)


def _historinha(linhas: list[str], nome: str, limite: int) -> tuple[list[dict], list[str]]:
    avisos = []
    prontas = []
    for bruta in _clausulas(linhas):
        partes = _fala(bruta, limite)
        if partes and partes != [bruta.strip(" .")]:
            avisos.append("Dividi uma frase longa para a criança acompanhar.")
        for parte in partes:
            cena = cena_de(parte)
            prontas.append({"text": parte, "pose": cena, "cena": cena})
            if len(prontas) == 8:
                return prontas, avisos
    if not prontas:
        frase = f"{nome} começa o dia na fazenda."
        prontas.append({"text": frase, "pose": "manha", "cena": "manha"})
        avisos.append("O roteiro não tinha falas. Usei o começo de uma manhã na fazenda.")
    return prontas, avisos


def _ordens(item: dict, voz: str, repeats: int) -> dict:
    del repeats
    if item.get("seguir"):
        return {
            "voz": f"Falar exatamente o texto escrito, em português, devagar, com {voz}. Depois de cada pergunta, esperar dois segundos.",
            "desenho": "Seguir cada cena na ordem do roteiro, com a mesma aparência do Phipo do começo ao fim.",
            "musica": "Melodia original baixinha. A letra entra falada, palavra por palavra, como está escrita.",
            "video": f"Duração {item.get('duracaoTexto') or 'do roteiro'}. Não resumir, não pular cena e não trocar as falas.",
        }
    frases = " ".join(linha["text"] for linha in item["lines"])
    cenas = ", ".join(linha["cena"] for linha in item["lines"])
    return {
        "voz": f"Narrar devagar, com {voz}, e repetir a história até o vídeo ter de 2 a 5 minutos. História: {frases}",
        "desenho": f"A ação de cada afazer continua enquanto a frase fica na tela. Ordem: {cenas}.",
        "musica": "Melodia bem baixinha, só por baixo da narração, do começo ao fim.",
        "video": "Cada vídeo fica entre 2 e 5 minutos. Publicar não listado e feito para crianças.",
    }


def _roteiro_completo(texto: str) -> bool:
    return bool(re.search(r"(?im)^(?:# ROTEIRO COMPLETO|## CENA\s+\d+)", texto))


def _linhas_de_episodio(texto: str) -> list[tuple[int, str]]:
    trecho = texto
    cabeca = None
    for marca in re.finditer(r"(?im)^#+\s+.*epis[óo]dios\b", texto):
        cabeca = marca.end()
    if cabeca is not None:
        trecho = texto[cabeca:]
    achados = []
    for marca in re.finditer(r"(?m)^(\d{1,2})\s*[—–\-]\s+(.+?)\s*$", trecho):
        numero = int(marca.group(1))
        titulo = marca.group(2).strip().rstrip(".")
        if titulo:
            achados.append((numero, titulo))
    return achados


def _eh_temporada(texto: str) -> bool:
    return len(_linhas_de_episodio(texto)) >= 2


def _letra_da_secao(texto: str, secao: str) -> list[str]:
    marca = re.search(rf"(?is)#+\s+[^\n]*{secao}[^\n]*\n(.*?)(?=\n#+\s+)", texto)
    if not marca:
        return []
    letras = re.findall(r"“([^”]+)”", marca.group(1))
    cantadas = [letra for letra in letras if "\n" in letra]
    escolhida = cantadas[-1] if cantadas else (letras[-1] if letras else "")
    return [linha.strip() for linha in escolhida.splitlines() if linha.strip()]


def _nome_serie(texto: str) -> str:
    marca = re.search(r"chamad[oa]\s+[“\"]([^”\"]+)[”\"]", texto, flags=re.I)
    if marca:
        return marca.group(1).strip()
    return "A Fazenda do Phipo"


def _pose_do_episodio(titulo: str) -> str:
    nome = titulo.lower()
    if "galinh" in nome or "pint" in nome:
        return "galinheiro"
    if "vaca" in nome or "muu" in nome or "ovelh" in nome:
        return "feno"
    if "cenour" in nome or "hort" in nome or "plant" in nome or "maç" in nome or "maca" in nome or "abelh" in nome:
        return "horta"
    if "banho" in nome or "pato" in nome or "lago" in nome:
        return "agua"
    if "trator" in nome:
        return "trator"
    if "caval" in nome or "corrid" in nome:
        return "caminhada"
    if "danç" in nome or "danc" in nome or "espantalho" in nome or "piquen" in nome:
        return "danca"
    if "noite" in nome:
        return "fim"
    return "manha"


def _entradas(versos: list[str], pose: str, cena_id: int, segundos: float) -> list[dict]:
    return [
        {"text": verso, "pose": pose, "cena": pose, "cena_id": cena_id, "cena_segundos": segundos}
        for verso in versos
        if verso.strip()
    ]


def _episodio_da_lista(numero: int, atividade: str, serie: str, abertura: list[str], encerramento: list[str], guia: str, anteriores: dict, voz: str) -> dict:
    titulo = atividade.strip()
    if serie.lower() not in titulo.lower():
        titulo = f"{serie} – {atividade.strip()}"
    pose = _pose_do_episodio(atividade)
    linhas = _entradas(abertura, "abertura", 1, 15)
    linhas.append(
        {
            "text": f"Hoje vamos: {atividade}.",
            "pose": pose,
            "cena": pose,
            "cena_id": 2,
            "cena_segundos": 240,
        }
    )
    linhas.append(
        {
            "text": "Vocês querem ajudar o Phipo?",
            "pose": pose,
            "cena": pose,
            "cena_id": 2,
            "cena_segundos": 240,
        }
    )
    linhas.append(
        {
            "text": "",
            "legenda": "Vocês querem ajudar o Phipo?",
            "pausa": 2,
            "pose": pose,
            "cena": pose,
            "cena_id": 2,
            "cena_segundos": 240,
        }
    )
    linhas.extend(
        _entradas(
            [f"Phipo faz com carinho: {atividade}.", "Olhem só!", "Muito bem, amiguinhos!"],
            pose,
            2,
            240,
        )
    )
    linhas.extend(_entradas(encerramento, "fim", 3, 15))
    anterior = anteriores.get(titulo, {})
    item = {
        "id": f"{numero:03d}",
        "titulo": titulo,
        "tema": pose,
        "texto": guia.strip(),
        "lines": linhas,
        "cenas": [
            {"numero": 1, "titulo": "Abertura", "segundos": 15, "pose": "abertura"},
            {"numero": 2, "titulo": atividade, "segundos": 240, "pose": pose},
            {"numero": 3, "titulo": "Encerramento", "segundos": 15, "pose": "fim"},
        ],
        "seguir": True,
        "duracaoSegundos": 270,
        "duracaoTexto": "4 min 30 s",
        "status": anterior.get("status", "na fila"),
        "avisos": ["Este episódio usa a abertura, a atividade do título e o encerramento da temporada."],
    }
    if anterior.get("youtubeUrl"):
        item["youtubeUrl"] = anterior["youtubeUrl"]
    item["agentes"] = _ordens(item, voz, 1)
    return item


def _temporada(texto: str, anteriores: dict, voz: str) -> list[dict]:
    serie = _nome_serie(texto)
    abertura = _letra_da_secao(texto, "ABERTURA") or [
        "Vem pra fazenda, vem aprender,",
        "Tem muita coisa pra gente fazer!",
        "Com o Phipo vamos brincar,",
        "E dos bichinhos vamos cuidar!",
    ]
    encerramento = _letra_da_secao(texto, "ENCERRAMENTO") or [
        "Na fazenda do Phipo é assim,",
        "Tem carinho do começo ao fim!",
        "Vamos juntos aprender,",
        "Logo a gente vai se ver!",
    ]
    roteiro_pronto = FILA.parent / "hora-de-alimentar-as-galinhas.md"
    itens = []
    for numero, atividade in _linhas_de_episodio(texto):
        if "aliment" in atividade.lower() and "galinh" in atividade.lower() and roteiro_pronto.is_file():
            item = _um_roteiro_completo(roteiro_pronto.read_text(encoding="utf-8"), numero, anteriores, voz)
            item["id"] = f"{numero:03d}"
            itens.append(item)
            continue
        itens.append(_episodio_da_lista(numero, atividade, serie, abertura, encerramento, texto, anteriores, voz))
    return itens


def _tempo_segundos(trecho: str) -> float:
    achado = re.search(r"(\d{1,2}):(\d{2})\s*a\s*(\d{1,2}):(\d{2})", trecho)
    if not achado:
        return 0
    inicio = int(achado.group(1)) * 60 + int(achado.group(2))
    fim = int(achado.group(3)) * 60 + int(achado.group(4))
    return float(max(0, fim - inicio))


def _pose_da_cena(titulo: str) -> str:
    nome = titulo.lower()
    if "ovo" in nome:
        return "ovos"
    if "água" in nome or "agua" in nome:
        return "agua"
    if "danç" in nome or "danc" in nome:
        return "danca"
    if "caminh" in nome:
        return "caminhada"
    if "prepar" in nome or "depósito" in nome or "deposito" in nome:
        return "comida"
    if "aliment" in nome or "galinh" in nome or "encontr" in nome:
        return "galinheiro"
    if "revis" in nome or "aprend" in nome or "encerr" in nome:
        return "fim"
    if "abert" in nome:
        return "abertura"
    return "manha"


def _titulo_do_prompt(bloco: str) -> str:
    citado = re.search(r"intitulad[oa]\s+[“\"]([^”\"]+)[”\"]", bloco, flags=re.I)
    if citado:
        return citado.group(1).strip()
    cabeca = re.search(r"(?m)^# PROMPT\s*[—–-]\s*(.+)$", bloco)
    if cabeca:
        return cabeca.group(1).strip()
    return "A Fazenda do Phipo"


def _duracao_texto(segundos: float) -> str:
    total = int(round(segundos))
    minutos, resto = divmod(total, 60)
    if resto:
        return f"{minutos} min {resto:02d} s"
    return f"{minutos} min"


def _falas_da_cena(corpo: str, pose: str, cena_id: int, segundos: float) -> list[dict]:
    falas = []
    marcas = re.finditer(r"“([^”]*)”|\"([^\"]*)\"|(Pausa de dois segundos\.?)", corpo, flags=re.I)
    for marca in marcas:
        if marca.group(3):
            anterior = next((fala["text"] for fala in reversed(falas) if fala.get("text")), "")
            falas.append(
                {
                    "text": "",
                    "legenda": anterior,
                    "pausa": 2,
                    "pose": pose,
                    "cena": pose,
                    "cena_id": cena_id,
                    "cena_segundos": segundos,
                }
            )
            continue
        bruto = marca.group(1) if marca.group(1) is not None else marca.group(2)
        antes = corpo[max(0, marca.start() - 80) : marca.start()].lower()
        if "logotipo" in antes:
            continue
        pose_fala = pose
        if "dança do cocoricó" in corpo[: marca.start()].lower():
            pose_fala = "danca"
        versos = [verso.strip(" \t") for verso in bruto.splitlines() if verso.strip()]
        for verso in versos or [bruto.strip()]:
            if not verso:
                continue
            falas.append(
                {
                    "text": verso,
                    "pose": pose_fala,
                    "cena": pose_fala,
                    "cena_id": cena_id,
                    "cena_segundos": segundos,
                }
            )
    if not falas and segundos:
        falas.append(
            {
                "text": "",
                "legenda": "",
                "pausa": segundos,
                "pose": pose,
                "cena": pose,
                "cena_id": cena_id,
                "cena_segundos": segundos,
            }
        )
    return falas


def _um_roteiro_completo(bloco: str, indice: int, anteriores: dict, voz: str) -> dict:
    inicio = re.search(r"(?im)^# ROTEIRO COMPLETO", bloco)
    miolo = bloco[inicio.end() :] if inicio else bloco
    fim = re.search(r"(?im)^# (?:DIREÇÃO|DIRECAO|EFEITOS|PROMPT NEGATIVO)\b", miolo)
    if fim:
        miolo = miolo[: fim.start()]
    pedacos = re.split(r"(?m)^## CENA\s+(\d+)\s*[—–-]\s*(.+?)\s*$", miolo)
    linhas = []
    cenas = []
    total = 0.0
    for pos in range(1, len(pedacos), 3):
        numero = int(pedacos[pos])
        titulo = pedacos[pos + 1].strip()
        corpo = pedacos[pos + 2]
        segundos = _tempo_segundos(corpo)
        pose = _pose_da_cena(titulo)
        total += segundos
        cenas.append({"numero": numero, "titulo": titulo, "segundos": segundos, "pose": pose})
        linhas.extend(_falas_da_cena(corpo, pose, numero, segundos))
    titulo = _titulo_do_prompt(bloco)
    item = {
        "id": f"{indice:03d}",
        "titulo": titulo,
        "tema": max({cena["pose"] for cena in cenas}, key=lambda pose: sum(1 for cena in cenas if cena["pose"] == pose)) if cenas else "manha",
        "texto": bloco.strip(),
        "lines": linhas,
        "cenas": cenas,
        "seguir": True,
        "duracaoSegundos": total,
        "duracaoTexto": _duracao_texto(total),
        "status": anteriores.get(titulo, {}).get("status", "na fila"),
        "avisos": ["As falas ficam exatamente como estão escritas, na ordem das cenas."],
    }
    if anteriores.get(titulo, {}).get("youtubeUrl"):
        item["youtubeUrl"] = anteriores[titulo]["youtubeUrl"]
    item["agentes"] = _ordens(item, voz, 1)
    return item


def ler_fila() -> list[dict]:
    if not FILA.exists():
        return []
    dados = json.loads(FILA.read_text(encoding="utf-8"))
    return list(dados.get("itens") or [])


def salvar_fila(itens: list[dict]) -> None:
    FILA.parent.mkdir(parents=True, exist_ok=True)
    FILA.write_text(
        json.dumps({"atualizado": datetime.now().isoformat(timespec="minutes"), "itens": itens}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def organizar(texto: str, regras: dict) -> dict:
    nome = str(regras.get("personagem") or "Phipo").strip()
    limite = int(regras.get("maxSilabas") or 18)
    voz = regras.get("voz") or "pt-BR-FranciscaNeural"
    repeats = int(regras.get("repeats") or 1)
    anteriores = {item["titulo"]: item for item in ler_fila()}
    itens = []
    avisos = []
    if _eh_temporada(texto):
        itens = _temporada(texto, anteriores, voz)
        salvar_fila(itens)
        avisos = [f"Temporada com {len(itens)} episódios. As regras de cima valem para todos."]
        return {"quantidade": len(itens), "itens": itens, "parecidos": [], "avisos": avisos}
    if _roteiro_completo(texto):
        blocos = [parte.strip() for parte in re.split(r"(?m)(?=^# PROMPT\b)", texto) if parte.strip()]
        for indice, bloco in enumerate(blocos, start=1):
            if not _roteiro_completo(bloco):
                continue
            item = _um_roteiro_completo(bloco, indice, anteriores, voz)
            itens.append(item)
            avisos.extend(item["avisos"])
        salvar_fila(itens)
        return {"quantidade": len(itens), "itens": itens, "parecidos": [], "avisos": avisos[:12]}
    for indice, bloco in enumerate(partir(texto), start=1):
        titulo, linhas = _titulo_e_corpo(bloco, nome)
        if not titulo:
            continue
        falas, notas = _historinha(linhas, nome, limite)
        item = {
            "id": f"{indice:03d}",
            "titulo": titulo,
            "tema": tema_de(bloco),
            "texto": bloco,
            "lines": falas,
            "status": anteriores.get(titulo, {}).get("status", "na fila"),
            "avisos": notas,
        }
        if anteriores.get(titulo, {}).get("youtubeUrl"):
            item["youtubeUrl"] = anteriores[titulo]["youtubeUrl"]
        item["agentes"] = _ordens(item, voz, repeats)
        itens.append(item)
        avisos.extend(notas)
    salvar_fila(itens)
    grupos: dict[str, list[str]] = {}
    for item in itens:
        grupos.setdefault(item["tema"], []).append(item["titulo"])
    parecidos = [
        {"tema": tema, "titulos": titulos}
        for tema, titulos in grupos.items()
        if len(titulos) > 1
    ]
    return {"quantidade": len(itens), "itens": itens, "parecidos": parecidos, "avisos": avisos[:12]}


def marcar_gerado(roteiro_id: str) -> None:
    itens = ler_fila()
    for item in itens:
        if item["id"] == roteiro_id:
            item["status"] = "gerado"
    salvar_fila(itens)


def marcar_youtube(roteiro_id: str, url: str) -> None:
    itens = ler_fila()
    for item in itens:
        if item["id"] == roteiro_id:
            item["youtubeUrl"] = url
            item["status"] = "no youtube"
    salvar_fila(itens)


def buscar(roteiro_id: str) -> dict | None:
    for item in ler_fila():
        if item["id"] == roteiro_id:
            return item
    return None


def proximo() -> dict | None:
    for item in ler_fila():
        if item.get("status") != "gerado":
            return item
    return None
