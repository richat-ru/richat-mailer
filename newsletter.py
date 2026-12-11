"""Рассылка HTML-письма.
Тест:    python3 newsletter.py --test you@example.com --name "Иван Иванов"
Боевая:  python3 newsletter.py --send recipients.csv   (колонки: email,name; шлёт только строки с approve=yes)"""
import argparse, csv, json, os, re, smtplib, sys, time
from email.message import EmailMessage
from email.utils import formataddr, formatdate, make_msgid
from html.parser import HTMLParser

SUBJECT = open("subject.txt", encoding="utf-8").read().strip()
FROM_NAME = os.environ.get("FROM_NAME", "")
UNSUB = "mailto:{u}?subject=unsubscribe"

class T(HTMLParser):
    def __init__(s): super().__init__(); s.t=[]; s.skip=0
    def handle_starttag(s, tag, a):
        if tag in ("style","script","title"): s.skip+=1
        if tag in ("br","tr","li","div","p"): s.t.append("\n")
    def handle_endtag(s, tag):
        if tag in ("style","script","title") and s.skip: s.skip-=1
        if tag in ("div","p","tr"): s.t.append("\n")
    def handle_data(s, d):
        if not s.skip: s.t.append(d)

def plain(html):
    p = T(); p.feed(html)
    t = re.sub(r"[ \t]+", " ", "".join(p.t))
    return re.sub(r"\n\s*\n+", "\n\n", t).strip()

def greeting(name):
    name = (name or "").strip()
    return f"Здравствуйте, {name}!" if name else "Здравствуйте!"

def build(to, name, user, html_tpl, logo):
    html = html_tpl.replace("{{greeting}}", greeting(name))
    m = EmailMessage()
    m["Subject"] = SUBJECT
    m["From"] = formataddr((FROM_NAME, user))
    m["To"] = to
    m["Date"] = formatdate(localtime=True)
    m["Message-ID"] = make_msgid(domain=user.split("@")[-1])
    m["List-Unsubscribe"] = f"<{UNSUB.format(u=user)}>"
    m.set_content(plain(html))
    m.add_alternative(html, subtype="html")
    if logo: m.get_payload()[1].add_related(logo, maintype="image", subtype="png", cid="<logo>", filename="logo.png")
    return m

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--test"); ap.add_argument("--name", default="")
    ap.add_argument("--send"); ap.add_argument("--preview", action="store_true"); ap.add_argument("--dry-run", action="store_true"); ap.add_argument("--delay", type=int, default=60)
    a = ap.parse_args()
    user = os.environ["IMAP_USER"]
    html_tpl = open("newsletter.html", encoding="utf-8").read()
    logo = open("logo.png", "rb").read() if os.path.exists("logo.png") else None
    if a.preview:  # просмотр письма в браузере, ничего не отправляется
        import base64, webbrowser
        h = html_tpl.replace("{{greeting}}", greeting(a.name or "Иван Иванов"))
        if logo: h = h.replace("cid:logo", "data:image/png;base64," + base64.b64encode(logo).decode())
        open("preview.html", "w", encoding="utf-8").write(h)
        print("Тема:", SUBJECT); print("От:", FROM_NAME, "<" + user + ">"); print("Открываю preview.html")
        webbrowser.open("file://" + os.path.abspath("preview.html")); return
    if a.dry_run and a.send:  # список тех, кому уйдёт рассылка
        log = "newsletter_sent.json"
        sent = set(json.load(open(log))) if os.path.exists(log) else set()
        rows = [r for r in csv.DictReader(open(a.send, encoding="utf-8-sig")) if r.get("approve", "").strip().lower() == "yes" and r["email"] not in sent]
        print("Тема:", SUBJECT)
        for r in rows: print(r["email"], "|", greeting(r.get("name", "")))
        print("Всего писем:", len(rows), "· время при паузе", a.delay, "сек:", len(rows) * a.delay // 60, "мин"); return
    s = smtplib.SMTP_SSL(os.environ["SMTP_HOST"], 465); s.login(user, os.environ["IMAP_PASS"])
    if a.test:
        s.send_message(build(a.test, a.name, user, html_tpl, logo)); print("Тест отправлен на", a.test); return
    if a.send:
        log = "newsletter_sent.json"
        sent = set(json.load(open(log))) if os.path.exists(log) else set()
        for r in csv.DictReader(open(a.send, encoding="utf-8-sig")):
            if r.get("approve", "").strip().lower() != "yes" or r["email"] in sent: continue
            s.send_message(build(r["email"], r.get("name", ""), user, html_tpl, logo))
            sent.add(r["email"]); json.dump(sorted(sent), open(log, "w")); print("отправлено", r["email"]); time.sleep(a.delay)
        return
    ap.print_help()
main()
