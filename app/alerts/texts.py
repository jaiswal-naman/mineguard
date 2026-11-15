"""Every Hindi and English word an alert says, in one place."""
from __future__ import annotations

from datetime import datetime

CAPTION_FIRST_LINE: dict[str, str] = {
    "NO-Hardhat": "🚨 हेलमेट नहीं पहना | No helmet",
    "NO-Safety Vest": "🚨 जैकेट नहीं पहनी | No safety vest",
    "NEAR-Machine": "⚠️ मशीन के बहुत पास | Too close to machine",
    "MAN-Down": "🆘 कोई गिरा पड़ा है | Person down",
    "FIRE": "🔥 आग दिखी | Fire seen",
    "SMOKE": "💨 धुआँ दिखा | Smoke seen",
}

VOICE_SENTENCE: dict[str, str] = {
    "NO-Hardhat": "कृपया हेलमेट पहनिए",
    "NO-Safety Vest": "कृपया जैकेट पहनिए",
    "NEAR-Machine": "मशीन से दूर हटिए",
    "MAN-Down": "ध्यान दीजिए, कोई गिरा हुआ है, तुरंत मदद भेजिए",
    "FIRE": "ध्यान दीजिए, आग लगी है, तुरंत सुरक्षित जगह जाइए",
    "SMOKE": "ध्यान दीजिए, धुआँ दिख रहा है, तुरंत जाँच कीजिए",
}

# Events about one worker carry a worker line; fire and smoke belong to the camera.
PERSON_TYPES = {"NO-Hardhat", "NO-Safety Vest", "NEAR-Machine", "MAN-Down"}


def format_time(moment: datetime) -> str:
    return f"{moment.day} {moment:%b %Y}, {moment:%H:%M:%S}"


def format_caption(
    violation_type: str,
    camera_name: str,
    track_id: int | None,
    moment: datetime,
) -> str:
    first = CAPTION_FIRST_LINE.get(violation_type, f"🚨 {violation_type}")
    lines = [first, f"कैमरा | Camera: {camera_name}"]
    if track_id is not None and violation_type in PERSON_TYPES:
        lines.append(f"वर्कर | Worker: #{track_id}")
    lines.append(f"समय | Time: {format_time(moment)}")
    lines.append("तुरंत जाँच करें | Please check now")
    return "\n".join(lines)
