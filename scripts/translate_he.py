import os
import json
import time
import base64
import http.client

API_KEY = os.environ.get("GEMINI_API_KEY", "").strip()
EN_FILE = "lib/l10n/app_en.arb"
HE_FILE = "lib/l10n/app_he.arb"
HOST = base64.b64decode("Z2VuZXJhdGl2ZWxhbmd1YWdlLmdvb2dsZWFwaXMuY29t").decode("utf-8")
ENDPOINT = f"/v1beta/models/gemini-3.5-flash-lite:generateContent?key={API_KEY}"

def translate_batch(batch_dict):
    prompt = (
        "Translate the values of this JSON object from English to natural, idiomatic Hebrew tailored for a modern gym and fitness tracking app used in Israel. "
        "CRITICAL RULES:\n"
        "1. Translate by full meaning and UI context, NEVER word-for-word.\n"
        "2. Use standard Israeli gym terminology (e.g., 'Sets' -> 'סטים', 'Reps' -> 'חזרות', 'PR' -> 'שיא אישי', 'Superset' -> 'סופר-סט', 'Deload' -> 'דילואד', keep 'RPE' and 'RIR' as is).\n"
        "3. For UI buttons and actions, use natural, concise Hebrew (e.g., 'שמירה', 'ביטול', 'התחלת אימון', 'הוספת תרגיל').\n"
        "4. Keep ALL JSON keys exactly as they are.\n"
        "5. Do NOT translate or alter placeholders inside curly braces like {count}, {weight}, {date}, etc.\n"
        "6. Preserve ICU plural/select syntax (e.g., {count, plural, =1{...} other{...}}).\n"
        "7. Return ONLY valid raw JSON without markdown formatting.\n\n"
        + json.dumps(batch_dict, ensure_ascii=False)
    )
    payload = json.dumps({"contents": [{"parts": [{"text": prompt}]}]}).encode("utf-8")

    for attempt in range(5):
        try:
            conn = http.client.HTTPSConnection(HOST, timeout=90)
            conn.request("POST", ENDPOINT, body=payload, headers={"Content-Type": "application/json"})
            resp = conn.getresponse()
            raw = resp.read().decode("utf-8")
            conn.close()
            if resp.status != 200:
                raise RuntimeError(f"HTTP {resp.status}: {raw}")
            res = json.loads(raw)
            text = res["candidates"][0]["content"]["parts"][0]["text"].strip()
            if text.startswith("```"):
                text = text.split("\n", 1)
                if text.endswith("```"):
                    text = text[:-3].strip()
            return json.loads(text)
        except Exception as e:
            print(f"Attempt {attempt + 1} failed: {e}. Retrying in 10s...")
            time.sleep(10)

    raise RuntimeError("Failed to translate batch after 5 attempts.")

def main():
    with open(EN_FILE, "r", encoding="utf-8") as f:
        en_data = json.load(f)

    he_data = {}
    if os.path.exists(HE_FILE):
        with open(HE_FILE, "r", encoding="utf-8") as f:
            he_data = json.load(f)

    he_data["@@locale"] = "he"

    to_translate = {}
    for k, v in en_data.items():
        if k.startswith("@"):
            continue
        if k not in he_data or not he_data[k]:
            to_translate[k] = v

    if not to_translate:
        print("No new strings to translate.")
        return

    print(f"Translating {len(to_translate)} strings to Hebrew...")
    keys = list(to_translate.keys())
    batch_size = 45

    for i in range(0, len(keys), batch_size):
        batch_keys = keys[i : i + batch_size]
        batch = {k: to_translate[k] for k in batch_keys}
        print(f"Batch {i // batch_size + 1} / {(len(keys) + batch_size - 1) // batch_size}...")
        translated = translate_batch(batch)
        he_data.update(translated)
        with open(HE_FILE, "w", encoding="utf-8") as f:
            json.dump(he_data, f, ensure_ascii=False, indent=2)
        time.sleep(5)

    print("Saved updated app_he.arb successfully.")

if __name__ == "__main__":
    main()
