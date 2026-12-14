"""Gera o episódio do dia. Com --upload, envia como não listado."""

import argparse
from datetime import date

from fazenda.paths import EPISODES
from fazenda.render import list_episodes, load_episode, render_episode
from fazenda.upload import upload_video


def episode_of_the_day():
    episodes = list_episodes()
    if not episodes:
        raise SystemExit(f"Nenhum episódio em {EPISODES}")
    return episodes[date.today().toordinal() % len(episodes)]


def main() -> None:
    parser = argparse.ArgumentParser(description="Gera um episódio da Fazenda do Phipo")
    parser.add_argument("--episode", help="Arquivo em episodes/, sem a pasta")
    parser.add_argument("--upload", action="store_true", help="Envia o vídeo ao YouTube")
    args = parser.parse_args()

    if args.episode:
        path = EPISODES / args.episode
        if path.suffix != ".json":
            path = path.with_suffix(".json")
    else:
        path = episode_of_the_day()

    episode = load_episode(path)
    print(f"Episódio: {episode['title']}")
    result = render_episode(episode)
    print(f"Vídeo: {result['video']}")
    if args.upload:
        url = upload_video(result["video"], result["thumbnail"], episode)
        print(f"YouTube: {url}")


if __name__ == "__main__":
    main()
