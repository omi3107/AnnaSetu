"""Voice each script line with ElevenLabs. Key from ../.env.video (never printed)."""
import json
import pathlib
import urllib.request

HERE = pathlib.Path(__file__).parent
VOICE = "Bn9xWp6PwkrqKRbq8cX2"
key = next(
    line.split("=", 1)[1].strip()
    for line in (HERE.parent / ".env.video").read_text().splitlines()
    if line.startswith("ELEVENLABS_API_KEY=")
)
for beat in json.loads((HERE / "script.json").read_text(encoding="utf-8")):
    out = HERE / "audio" / f"{beat['id']}.mp3"
    if out.exists():
        continue
    req = urllib.request.Request(
        f"https://api.elevenlabs.io/v1/text-to-speech/{VOICE}?output_format=mp3_44100_128",
        data=json.dumps({"text": beat["text"], "model_id": "eleven_multilingual_v2",
                         "voice_settings": {"stability": 0.5, "similarity_boost": 0.75}}).encode(),
        headers={"xi-api-key": key, "Content-Type": "application/json", "Accept": "audio/mpeg"},
    )
    try:
        out.write_bytes(urllib.request.urlopen(req, timeout=60).read())
        print("ok", beat["id"])
    except urllib.error.HTTPError as e:
        print("FAIL", beat["id"], e.code, e.read()[:300])
        raise SystemExit(1)
