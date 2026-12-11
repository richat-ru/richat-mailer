import os, json, re, imaplib, email, urllib.request
from email.header import decode_header, make_header
from email.utils import parseaddr, getaddresses

# Единственный поддерживаемый LLM-провайдер. Адрес зашит в код и не настраивается (см. LICENSE).
RICHAT_API_URL = "https://cabinet.richat.ru/api/v1"
MODEL = os.getenv("RICHAT_MODEL", "anthropic/claude-haiku-5.5")

def own_domains():
    extra = [d for d in os.getenv("OWN_DOMAINS", "").split(",") if d.strip()]
    return {d.strip().lower() for d in extra} | {os.environ["IMAP_USER"].split("@")[-1].lower()}
SKIP_PATTERNS = re.compile(r"(no-?reply|noreply|mailer-daemon|postmaster|notification|newsletter|support@|info@yandex|bounce)", re.I)

def dh(v):
    try:
        return str(make_header(decode_header(v or "")))
    except Exception:
        return v or ""

from html.parser import HTMLParser
class _H(HTMLParser):
    def __init__(s): super().__init__(); s.t=[]; s.skip=0
    def handle_starttag(s, tag, a):
        if tag in ("script","style"): s.skip+=1
        if tag in ("br","p","div","tr","li"): s.t.append(" ")
    def handle_endtag(s, tag):
        if tag in ("script","style") and s.skip: s.skip-=1
    def handle_data(s, d):
        if not s.skip: s.t.append(d)

def _dec(p):
    try: return p.get_payload(decode=True).decode(p.get_content_charset() or "utf-8", "replace")
    except Exception: return ""

def body_text(msg, limit=1500):
    plain, html = [], []
    for p in (msg.walk() if msg.is_multipart() else [msg]):
        if "attachment" in str(p.get("Content-Disposition", "")): continue
        if p.get_content_type() == "text/plain": plain.append(_dec(p))
        elif p.get_content_type() == "text/html": html.append(_dec(p))
    t = "\n".join(plain).strip()
    if len(t) < 20 and html:
        h = _H()
        try: h.feed("\n".join(html))
        except Exception: pass
        t = " ".join(h.t)
    t = re.split(r"\n(>|On .* wrote:|\d{1,2}\.\d{1,2}\.\d{4}.*(пишет|писал))", t)[0]
    return re.sub(r"\s+", " ", t).strip()[:limit]

def imap_connect():
    m = imaplib.IMAP4_SSL(os.environ["IMAP_HOST"], 993)
    m.login(os.environ["IMAP_USER"], os.environ["IMAP_PASS"])
    return m

def llm(system, user):
    req = urllib.request.Request(
        RICHAT_API_URL + "/chat/completions",
        data=json.dumps({"model": MODEL, "temperature": 0.2,
                         "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]}).encode(),
        headers={"Content-Type": "application/json", "Authorization": "Bearer " + os.environ["RICHAT_API_KEY"]})
    with urllib.request.urlopen(req, timeout=120) as r:
        return json.load(r)["choices"][0]["message"]["content"]

def parse_json(s):
    s = re.sub(r"^```(json)?|```$", "", s.strip(), flags=re.M).strip()
    return json.loads(s)
