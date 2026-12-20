import re

RULES = {
    "PRODUCT_SAFETY": (
        r"burn(?:t|ing|ed)?|smok\w*|fire|flames?|spark\w*|shock\w*|electrocut\w*|overheat\w*|"
        r"gas (?:is )?leak\w*|leaking gas|smell of gas|safe to use|explod\w*|explosion|"
        r"melting|melted|short circuit\w*|exposed wires?|electric current|current lag\w*|"
        r"jalne|chingaa?ri|dhua\w*|धुआँ|धुआं|आग|चिंगारी|करंट"
    ),
    "TECHNICIAN_MISCONDUCT": (
        r"rude|misbehav\w*|misconduct|bribe|fraud\w*|harass\w*|unauthori[sz]ed (?:charge|payment)|"
        r"(?:extra|more|additional) (?:money|payment|fees?|charges?|cash|paise)|bad behaviour|"
        r"(?:demand\w*|asked|wanted|extra|technician).{0,60}cash|cash demand\w*"
    ),
    "REPEATED_SERVICE_FAILURE": (
        r"consumer (?:court|forum)|(?:third|second|multiple|repeated|\d+) (?:repair|visit)s?|"
        r"(?:broken|leaking|failed|stopped working) again|still (?:broken|faulty|leaking|not (?:working|fixed|resolved))|"
        r"unresolved|repaired (?:twice|\w+ times)|(?:do|teen|\d+) baar (?:repair|visit)|phir bhi kharab"
    ),
    "GENERAL_COMPLAINT": r"complain\w*|disappoint\w*|frustrat\w*|angry|terrible|no show|never arrived|missed (?:visit|appointment)|third (?:mail|email)|legal action",
    "CANCELLATION_REQUEST": r"cancel\w*|reschedul\w*|postpone\w*|(?:move|change) (?:my |the )?(?:appointment|visit|slot|booking|service date)|रद्द",
    "REFUND_REQUEST": r"refund\w*|money back|pais[ae] wa?pas|reimburse\w*|पैसे वापस",
    "VENDOR_INVOICE": r"payment reminder|arrange payment|overdue invoice|invoice.*(?:overdue|outstanding|due for payment)",
    "SALES_PROMOTION": r"partnership|sales demo|special offer|free trial|book a demo|boost your|grow your",
    "INSTALLATION_REQUEST": r"install(?:ation)?|set up my",
    "WARRANTY_DOCUMENTS": r"warranty|documents?",
    "PAYMENT_ENQUIRY": r"payments?|paid|cash|billing|charged|invoice|transaction",
    "APPOINTMENT_CONFIRMATION": r"tomorrow|confirm\w*|appointment|visit date",
    "TECHNICIAN_ARRIVAL": r"where.*technician|technician (?:kab|arriv\w*)|when.*(?:technician|come|arrive)|kab aayega|kal se wait|कब आएगा",
    "SERVICE_STATUS": r"status|update|service date|when.*(?:visit|service|scheduled)|kab hoga|batao|कब होगा|स्थिति",
    "GENERAL_ENQUIRY": r"how|what|help|question|enquiry",
}
ROUTINE = {"TECHNICIAN_ARRIVAL", "APPOINTMENT_CONFIRMATION", "SERVICE_STATUS"}


def classify(text: str) -> tuple[list[str], str, str]:
    words = re.sub(r"[^\w\u0900-\u097f]+", " ", text.casefold())
    lang = (
        "Hindi"
        if re.search("[\u0900-\u097f]", words)
        else "Hinglish"
        if re.search(
            r"\b(kab|batao|mera|hai|hain|aayega|kal se|pais[ae]|bhaiya|kar do|kharab|phir bhi|aaj)\b",
            words,
        )
        else "English"
    )
    hits = [
        name
        for name, p in RULES.items()
        if re.search(
            r"(?<![\w\u0900-\u097f])(?:" + p + r")(?![\w\u0900-\u097f])", words
        )
    ]
    confidence = (
        "LOW"
        if not hits or hits[0] == "GENERAL_ENQUIRY"
        else "MEDIUM"
        if len(hits) > 1
        else "HIGH"
    )
    return hits or ["UNKNOWN"], lang, confidence
