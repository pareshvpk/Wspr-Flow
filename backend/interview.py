"""Deterministic interview prompts and answers grounded in approved records."""

FIELDS = ("problem", "symptoms", "observations", "tools", "possible_causes", "procedures", "precautions")
SKIP = {"skip", "छोड़ें", "छोड़ दो", "தவிர்", "தவிர்க்கவும்"}
ALTERNATIVES = {
    "en": ("What signs or symptoms did you observe?", "What else did you observe?", "Which tools did you use?", "Could there be any possible causes? Please identify uncertainty.", "What steps did you personally follow?", "What precautions did you take?"),
    "hi": ("आपने कौन से लक्षण देखे?", "आपने और क्या देखा?", "आपने कौन से औज़ार इस्तेमाल किए?", "क्या संभावित कारण हो सकते हैं? अनिश्चितता स्पष्ट करें।", "आपने स्वयं कौन से कदम अपनाए?", "आपने क्या सावधानियां बरतीं?"),
    "ta": ("நீங்கள் என்ன அறிகுறிகளைக் கண்டீர்கள்?", "வேறு என்ன கவனித்தீர்கள்?", "எந்தக் கருவிகளைப் பயன்படுத்தினீர்கள்?", "சாத்தியமான காரணங்கள் என்ன? உறுதியற்றதைத் தெரிவிக்கவும்.", "நீங்கள் என்ன படிகளைப் பின்பற்றினீர்கள்?", "என்ன முன்னெச்சரிக்கைகள் எடுத்தீர்கள்?"),
}
PROMPTS = {
    "en": {
        "questions": ("What symptoms do you notice?", "What other observations can you share?", "What tools are involved?", "What possible causes have you considered? Please distinguish a suspicion from a confirmed cause.", "What procedure did you use?", "What precautions should a beginner know?"),
        "review": "Here is your draft. Review every detail before deciding whether to approve it.",
        "title": "Contributor's knowledge", "empty": "No matching approved knowledge was found."
    },
    "hi": {
        "questions": ("आपको क्या लक्षण दिखाई देते हैं?", "आपने और क्या देखा?", "कौन से औज़ार काम में आते हैं?", "आपको क्या संभावित कारण लगते हैं? अनुमान और पक्के कारण में अंतर बताएं।", "आपने कौन सी प्रक्रिया अपनाई?", "शुरुआती व्यक्ति को क्या सावधानियां जाननी चाहिए?"),
        "review": "यह आपका मसौदा है। स्वीकृति देने से पहले हर विवरण जांचें।",
        "title": "योगदानकर्ता का ज्ञान", "empty": "इससे मेल खाता कोई स्वीकृत ज्ञान नहीं मिला।"
    },
    "ta": {
        "questions": ("என்ன அறிகுறிகளைக் கவனிக்கிறீர்கள்?", "வேறு என்ன கவனித்தீர்கள்?", "என்ன கருவிகள் தேவை?", "என்ன காரணங்கள் இருக்கலாம்? சந்தேகத்தையும் உறுதியான காரணத்தையும் வேறுபடுத்துங்கள்.", "நீங்கள் பின்பற்றிய செய்முறை என்ன?", "தொடங்குபவர் என்ன முன்னெச்சரிக்கைகளை அறிய வேண்டும்?"),
        "review": "இது உங்கள் வரைவு. ஒப்புதல் அளிக்கும் முன் ஒவ்வொரு விவரத்தையும் சரிபார்க்கவும்.",
        "title": "பங்களிப்பாளரின் அறிவு", "empty": "பொருத்தமான அங்கீகரிக்கப்பட்ட அறிவு எதுவும் கிடைக்கவில்லை."
    },
}


def _language(language: str) -> str:
    value = language.strip().lower()
    if value in ("hi", "hindi", "हिन्दी", "हिंदी"):
        return "hi"
    if value in ("ta", "tamil", "தமிழ்"):
        return "ta"
    return "en"


def respond(messages: list[str], language: str, profession: str) -> dict:
    prompts = PROMPTS[_language(language)]
    if len(messages) < len(FIELDS):
        return {"reply": prompts["questions"][max(0, len(messages) - 1)], "state": "interviewing"}
    fields = {field: "" if len(messages) > len(FIELDS) or value.strip().lower() in SKIP else value for field, value in zip(FIELDS, messages)}
    return {
        "reply": prompts["review"], "state": "draft",
        "draft": {"title": prompts["title"], "content": "\n\n".join(messages),
                  "profession": profession, "language": language, "safety_restricted": True, **fields},
    }


def answer(question: str, items: list[dict], language: str) -> str:
    if not items:
        return PROMPTS[_language(language)]["empty"]
    return "\n\n".join(f'{item["title"]}\n{item["content"]}' for item in items)
