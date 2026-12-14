from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SENHAS = ROOT / "senhas"
EPISODES = ROOT / "episodes"
OUTPUT = ROOT / "output"
FILA = ROOT / "roteiros" / "fila.json"
CLIENT_SECRET = SENHAS / "client_secret.json"
TOKEN = SENHAS / "token.json"

CHANNEL_ID = "UCDuzMBx2d5HdZmlh8wvwd9g"
CHANNEL_NAME = "Fazenda do Phipo"
YOUTUBE_SCOPES = [
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/youtube.readonly",
]
