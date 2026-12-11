"""Шаг 1: читает ящик (только чтение), группирует по контактам, классифицирует. -> contacts.csv
Устойчив к обрывам: переподключается, читает только первые 300 КБ письма, кэширует в cache.json."""
import csv, email, os, sys, json, time, collections
from email.utils import getaddresses
from common import *

FOLDERS = os.getenv("FOLDERS", "INBOX,Sent").split(",")
MAX_PER = int(os.getenv("MAX_MSGS_PER_CONTACT", "6"))
CACHE = "cache.json"

def fetch_one(state, folder, i):
    for attempt in range(4):
        try:
            if state["m"] is None:
                state["m"] = imap_connect()
                state["m"].select(f'"{folder}"', readonly=True)
            _, d = state["m"].fetch(i, "(BODY.PEEK[]<0.300000>)")
            return d[0][1]
        except Exception as e:
            print("  обрыв, переподключаюсь:", type(e).__name__)
            try: state["m"].logout()
            except Exception: pass
            state["m"] = None
            time.sleep(2 + attempt * 3)
    return None

def main():
    if "--folders" in sys.argv:
        for f in imap_connect().list()[1]: print(f.decode())
        return
    cache = json.load(open(CACHE)) if os.path.exists(CACHE) else {}
    state = {"m": None}
    for folder in FOLDERS:
        state["m"] = None
        m = imap_connect(); typ, _ = m.select(f'"{folder}"', readonly=True)
        if typ != "OK": print("нет папки", folder); continue
        ids = m.search(None, "ALL")[1][0].split(); m.logout()
        print(folder, len(ids), "писем")
        direction = "ИСХ" if folder.lower().startswith(("sent", "отправ")) else "ВХ"
        for n, i in enumerate(ids, 1):
            key = f"{folder}:{i.decode()}"
            if key in cache: continue
            raw = fetch_one(state, folder, i)
            if raw is None: cache[key] = None; continue
            msg = email.message_from_bytes(raw)
            addrs = getaddresses(msg.get_all("From", []) + msg.get_all("To", []) + msg.get_all("Cc", []))
            cache[key] = {"dir": direction, "date": msg.get("Date", ""), "subj": dh(msg.get("Subject")),
                          "body": body_text(msg), "addrs": [a.lower() for _, a in addrs if a]}
            if n % 25 == 0:
                json.dump(cache, open(CACHE, "w"), ensure_ascii=False); print(f"  {folder}: {n}/{len(ids)}")
    json.dump(cache, open(CACHE, "w"), ensure_ascii=False)

    own = own_domains()
    threads = collections.defaultdict(list)
    for v in cache.values():
        if not v: continue
        for a in set(v["addrs"]):
            if a.split("@")[-1] in own or SKIP_PATTERNS.search(a): continue
            threads[a].append((v["date"], v["dir"], v["subj"], v["body"]))
    sysmsg = ("Ты менеджер по продажам компании. По переписке определи, потенциальный ли клиент контакт. "
              "Верни JSON: {\"status\":\"lead|client|vendor|spam|other\",\"score\":0-10,"
              "\"company\":\"\",\"reason\":\"1 предложение\",\"quote\":\"короткая цитата\","
              "\"interest\":\"что интересовало\",\"do_not_contact\":true|false,"
              "\"stage\":\"active_deal|followup_no_reply|inbound_unanswered|tender_invite|refused|other\"}. "
              "stage: active_deal — идёт живой диалог, клиент ждёт или обсуждает встречу/демо/КП; followup_no_reply — писали мы, ответа нет; "
              "inbound_unanswered — клиент писал, мы не ответили; tender_invite — приглашение подать ТКП/участвовать в закупке; refused — отказ. "
              "do_not_contact=true если просили не писать/отписаться.\n" + "Факты о продукте (не выдумывай других):\n" + open("product_facts.txt", encoding="utf-8").read())
    rows = []
    for addr, items in threads.items():
        if not any(d == "ВХ" for _, d, _, _ in items): continue
        items = items[-MAX_PER:]
        txt = "\n\n".join(f"[{d}] {dt} | {s}\n{b}" for dt, d, s, b in items)
        try: r = parse_json(llm(sysmsg, f"Контакт: {addr}\n\n{txt}"))
        except Exception as e: r = {"status": "error", "reason": str(e)[:200]}
        rows.append({"email": addr, **{k: r.get(k, "") for k in ("status","stage","score","company","reason","quote","interest","do_not_contact")},
                     "last_date": items[-1][0], "thread": txt[:3000]})
        print(addr, r.get("status"), r.get("score"))
    with open("contacts.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)
    print("Готово: contacts.csv")
main()
