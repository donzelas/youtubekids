"""Autoriza o canal uma vez. O token fica em senhas/ e não vai para o Git."""

from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build

from fazenda.paths import CHANNEL_ID, CHANNEL_NAME, CLIENT_SECRET, TOKEN, YOUTUBE_SCOPES


def canal_autorizado(creds: Credentials) -> str:
    youtube = build("youtube", "v3", credentials=creds)
    response = youtube.channels().list(part="snippet", mine=True).execute()
    items = response.get("items") or []
    if not items:
        raise SystemExit("Essa conta Google não tem canal no YouTube.")
    channel = items[0]
    title = channel["snippet"]["title"]
    channel_id = channel["id"]
    print(f"Canal autorizado: {title} ({channel_id})")
    if channel_id != CHANNEL_ID:
        raise SystemExit(
            f"Essa conta não é {CHANNEL_NAME}. "
            "Entre com a conta desse canal e rode de novo."
        )
    return channel_id


def main() -> None:
    if not CLIENT_SECRET.exists():
        raise SystemExit(f"Arquivo do cliente não encontrado em {CLIENT_SECRET}")
    flow = InstalledAppFlow.from_client_secrets_file(str(CLIENT_SECRET), YOUTUBE_SCOPES)
    creds = flow.run_local_server(port=0, open_browser=True)
    canal_autorizado(creds)
    TOKEN.parent.mkdir(parents=True, exist_ok=True)
    TOKEN.write_text(creds.to_json(), encoding="utf-8")
    print(f"Autorização salva em {TOKEN}")


if __name__ == "__main__":
    main()
