"""Actualiza los archivos .json de cada tema con los videos de sus listas de YouTube,
y canal.json con los números del canal que muestra la portada.

Lo ejecuta el workflow .github/workflows/actualizar.yml todos los días.
Requiere la variable de entorno YOUTUBE_API_KEY.
"""
import json
import os
import sys

import requests

API_KEY = os.getenv("YOUTUBE_API_KEY")
API_URL = "https://www.googleapis.com/youtube/v3/playlistItems"
CHANNELS_URL = "https://www.googleapis.com/youtube/v3/channels"
CHANNEL_ID = "UCHf85J5ad4OTphK9Aykw3cg"

# Listas de reproducción (IDs sin parámetros extra como &si=...)
PLAYLISTS = {
    "renal": "PLOL2fcAe3Lt-Y0BzabTF3pSIMcxLI_6sn",
    "medio-interno": "PLOL2fcAe3Lt8XHuebpcaheTMnuZIPAUax",
    "regulacion-ph": "PLOL2fcAe3Lt-lJo6JQ5GHmQZogMVWfeJR",
    "sangre": "PLOL2fcAe3Lt9Imf1LzLZtDJVwqUD4FmXJ",
    "respiratorio": "PLOL2fcAe3Lt9I-R7ZUgyE2o0exYOFLkhh",
}

OMITIR = {"Private video", "Deleted video"}


def obtener_items(playlist_id):
    """Devuelve todos los items de la lista, recorriendo todas las páginas."""
    items = []
    page_token = None
    while True:
        params = {
            "part": "snippet",
            "maxResults": 50,
            "playlistId": playlist_id,
            "key": API_KEY,
        }
        if page_token:
            params["pageToken"] = page_token
        response = requests.get(API_URL, params=params, timeout=30)
        data = response.json()
        if "items" not in data:
            raise RuntimeError(data)
        items.extend(data["items"])
        page_token = data.get("nextPageToken")
        if not page_token:
            return items


def actualizar_playlist(categoria, playlist_id):
    print(f"Obteniendo videos para la categoría: {categoria}...")
    videos = []
    for item in obtener_items(playlist_id):
        snippet = item["snippet"]
        if snippet["title"] in OMITIR:
            continue
        thumbs = snippet.get("thumbnails", {})
        thumb = thumbs.get("maxres") or thumbs.get("high") or thumbs.get("default") or {}
        videos.append({
            "title": snippet["title"],
            "description": snippet["description"],
            "videoId": snippet["resourceId"]["videoId"],
            "thumbnail": thumb.get("url", ""),
            "publishedAt": snippet["publishedAt"],
            "channelTitle": snippet.get("videoOwnerChannelTitle", ""),
        })

    with open(f"{categoria}.json", "w", encoding="utf-8") as f:
        json.dump(videos, f, ensure_ascii=False, indent=4)
    print(f"Se guardaron {len(videos)} videos en {categoria}.json\n")


def contar_clases():
    """Cuenta los videos distintos que hay en los .json de los temas."""
    ids = set()
    for categoria in PLAYLISTS:
        try:
            with open(f"{categoria}.json", encoding="utf-8") as f:
                ids.update(video["videoId"] for video in json.load(f))
        except (OSError, ValueError, KeyError):
            pass
    return len(ids)


def actualizar_canal():
    """Guarda en canal.json suscriptores, visualizaciones y cantidad de clases."""
    print("Obteniendo estadísticas del canal...")
    response = requests.get(
        CHANNELS_URL,
        params={"part": "statistics", "id": CHANNEL_ID, "key": API_KEY},
        timeout=30,
    )
    data = response.json()
    if not data.get("items"):
        raise RuntimeError(data)
    stats = data["items"][0]["statistics"]

    canal = {
        "suscriptores": None if stats.get("hiddenSubscriberCount") else int(stats.get("subscriberCount", 0)),
        "visualizaciones": int(stats.get("viewCount", 0)),
        "videos": int(stats.get("videoCount", 0)),
        "clases": contar_clases(),
    }
    with open("canal.json", "w", encoding="utf-8") as f:
        json.dump(canal, f, ensure_ascii=False, indent=4)
    print(f"Se guardó canal.json: {canal}\n")


if __name__ == "__main__":
    if not API_KEY:
        sys.exit("Falta la variable de entorno YOUTUBE_API_KEY")

    errores = 0
    for categoria, playlist_id in PLAYLISTS.items():
        try:
            actualizar_playlist(categoria, playlist_id)
        except Exception as exc:  # una lista que falla no frena a las demás
            errores += 1
            print(f"Error al obtener los datos para {categoria}: {exc}\n")

    try:
        actualizar_canal()
    except Exception as exc:
        errores += 1
        print(f"Error al obtener las estadísticas del canal: {exc}\n")

    print("Proceso de actualización finalizado.")
    sys.exit(1 if errores else 0)
