import os
import json
import time
import urllib.request

API_KEY = os.environ.get("GEMINI_API_KEY", "").strip()
EN_FILE = "lib/l10n/app_en.arb"
HE_FILE = "lib/l10n/app_he.arb"
HOST = "https://googleapis.com"
PATH = "/v1beta/models/gemini-2.5-flash:generateContent"

def translate_batch(batch_dict):
    url = f"https://{HOST}{PATH}?key={API_KEY}"
    prompt = (
        "Translate the values of this JSON object from English to natural Hebrew suited for a fitness and workout app. "
        "CRITICAL RULES:\n"
        "1. Keep ALL JSON keys exactly as they are.\n"
        "2. Do NOT translate or alter placeholders inside curly braces like {count}, {weight}, {date}, etc.\n"
        "3. Preserve ICU plural/select syntax (e.g., {count, plural, =1{...} other{...}}).\n"
        "4. Return ONLY valid raw JSON without markdown formatting.\n\n"
        + json.dumps(batch_dict, ensure_ascii=False)
    )
    payload = {"contents": [{"parts": [{"text": prompt}]}]}
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=90) as resp:
        res = json.loads(resp.read().decode("utf-8"))
        text = res["candidates"][0]["content"]["parts"][0]["text"].strip()
        if text.startswith("```"):
            text = text.split("\n", 1)[1]
            if text.endswith("```"):
                text = text[:-3].strip()
        return json.loads(text)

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
    batch_size = 40

    for i in range(0, len(keys), batch_size):
        batch_keys = keys[i : i + batch_size]
        batch = {k: to_translate[k] for k in batch_keys}
        print(f"Batch {i // batch_size + 1} / {(len(keys) + batch_size - 1) // batch_size}...")
        translated = translate_batch(batch)
        he_data.update(translated)
        with open(HE_FILE, "w", encoding="utf-8") as f:
            json.dump(he_data, f, ensure_ascii=False, indent=2)
        time.sleep(4)

    print("Saved updated app_he.arb successfully.")

if __name__ == "__main__":
    main()
