#!/usr/bin/env python3
"""Aurora Gaming'in Counter-Strike maçlarını abone olunabilir bir .ics takvimine dönüştürür.

Kaynak: Liquipedia'nın yaklaşan/son maçlar sayfası (Liquipedia:Matches), resmi MediaWiki
API'si üzerinden. HLTV otomatik erişimi engellediği için kullanılmıyor.

Liquipedia sayfası yalnızca yaklaşan ve son birkaç günün maçlarını gösterir; bu yüzden
biten maçlar docs/aurora.json dosyasında saklanır ve takvimde kalmaya devam eder.

Kullanım:
    python3 aurora_takvim.py      # docs/aurora.ics ve docs/aurora.json üretir

Sadece Python standart kütüphanesi kullanılır.
"""

import gzip
import hashlib
import html
import json
import re
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

TAKIM = "Aurora Gaming"
KISA_AD = "Aurora"
API = "https://liquipedia.net/counterstrike/api.php?action=parse&page=Liquipedia:Matches&prop=text&format=json"
# Takımın maç geçmişi: haftalık çalışmada, maçlar sayfasından düşmüş biten maçları yakalar.
GECMIS_API = "https://liquipedia.net/counterstrike/api.php?action=parse&page=Aurora_Gaming/Matches&prop=text&format=json"
SITE = "https://liquipedia.net"
# Liquipedia API kuralları: kimliği belli bir User-Agent ve gzip zorunlu.
USER_AGENT = "aurora-takvim/1.0 (https://github.com/anlkurt/aurora-takvim)"
HATIRLATMALAR = [("-PT1H", "1 saat"), ("-PT5M", "5 dakika")]
SERI_SURESI = {"Bo1": 1, "Bo2": 2, "Bo3": 3, "Bo5": 5}  # saat
KLASOR = Path(__file__).resolve().parent / "docs"
ICS = KLASOR / "aurora.ics"
ARSIV = KLASOR / "aurora.json"


def getir(url, deneme=4):
    for i in range(deneme):
        bekle = 60 * 2 ** i  # Liquipedia parse isteklerinde en az 30 sn aralık istiyor
        try:
            req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept-Encoding": "gzip"})
            with urllib.request.urlopen(req, timeout=30) as r:
                veri = r.read()
                return gzip.decompress(veri) if r.headers.get("Content-Encoding") == "gzip" else veri
        except urllib.error.HTTPError as e:
            govde = e.read()
            if e.headers.get("Content-Encoding") == "gzip":
                govde = gzip.decompress(govde)
            print("HTTP {} (Retry-After: {}): {}".format(
                e.code, e.headers.get("Retry-After"), temiz(govde.decode("utf-8", "replace"))[:300]),
                file=sys.stderr)
            if e.headers.get("Retry-After", "").isdigit():
                bekle = min(int(e.headers["Retry-After"]), 300)
            hata = e
        except Exception as e:
            hata = e
        if i == deneme - 1:
            raise RuntimeError("{} alınamadı: {}".format(url, hata))
        print("{} sn sonra tekrar denenecek".format(bekle), file=sys.stderr)
        time.sleep(bekle)


def temiz(metin):
    return html.unescape(re.sub(r"<[^>]+>", "", metin)).strip()


def rakip_adi(blok):
    """Bir rakip bloğundan takımın tam adını çıkarır (TBD gibi yer tutucular dahil)."""
    m = re.search(r'<div class="team-name">(.*?)</div>', blok, re.S)
    if not m:
        m = re.search(r'<span class="name[^"]*"[^>]*>(.*?)</span>', blok, re.S)
    return (temiz(m.group(1)) if m else "") or "TBD"


def maclari_ayikla(sayfa):
    # Her maç bir "match-ticker-card" kartıdır (Liquipedia Aralık 2026'da yapıyı değiştirdi).
    bloklar = re.split(r'(?=<div class="match-ticker-card" )', sayfa)[1:]
    if not bloklar:
        raise RuntimeError("Liquipedia sayfasında hiç maç bulunamadı; sayfa yapısı değişmiş olabilir")
    maclar = []
    for b in bloklar:
        rakipler = re.split(r'<div class="match-ticker-card&#95;&#95;opponent(?: winner)?">', b)[1:3]
        if len(rakipler) != 2:
            continue
        adlar = [rakip_adi(r) for r in rakipler]
        if TAKIM not in adlar:
            continue
        ts = re.search(r'data-match-timestamp="(\d+)"', b)
        if not ts:
            continue
        skorlar = [temiz(r.group(1)) for r in re.finditer(r'opponent-score">(.*?)</div>', b, re.S)]
        baslik = re.search(r'&#95;&#95;header">.*?</span></span><div>(.*?)</div>', b, re.S)
        seri = re.search(r"\b(Bo\d)\b", temiz(baslik.group(1))) if baslik else None
        turnuva = re.search(r'match-ticker-card-tournament-name"><a href="([^"]+)"[^>]*>(.*?)</a>', b, re.S)
        biz = adlar.index(TAKIM)
        bitti = 'data-finished="finished"' in b
        maclar.append({
            "baslangic": int(ts.group(1)),
            "rakip": adlar[1 - biz],
            "skor": "{}-{}".format(skorlar[biz], skorlar[1 - biz]) if bitti and len(skorlar) == 2 else None,
            "seri": seri.group(1) if seri else "",
            "turnuva": temiz(turnuva.group(2)) if turnuva else "",
            "link": SITE + html.unescape(turnuva.group(1)) if turnuva else "",
            "bitti": bitti,
        })
    return maclar


def gecmis_ayikla(sayfa, alt_sinir):
    """Takımın maç geçmişi tablosundan alt_sinir'dan sonra biten maçları çıkarır."""
    maclar = []
    for satir in re.findall(r'<tr class="table2&#95;&#95;row--body[^"]*">(.*?)</tr>', sayfa, re.S):
        hucre = re.findall(r'<td[^>]*>(.*?)</td>', satir, re.S)
        ts = re.search(r'data-timestamp="(\d+)"', satir)
        if not ts or len(hucre) < 9 or int(ts.group(1)) < alt_sinir:
            continue
        skor = re.findall(r'<span[^>]*>(\d+)</span>', hucre[7])
        rakip = re.search(r'data-sort-value="([^"]+)"', satir.split("<td", 9)[9])
        turnuva = re.search(r'<a href="([^"]+)"[^>]*>(.*?)</a>', hucre[5], re.S)
        if len(skor) != 2 or not rakip or not turnuva:
            continue  # henüz oynanmamış maç
        maclar.append({
            "baslangic": int(ts.group(1)),
            "rakip": html.unescape(rakip.group(1)),
            "skor": "{}-{}".format(*skor),
            "seri": {1: "Bo1", 2: "Bo3", 3: "Bo5"}.get(max(int(x) for x in skor), ""),
            "turnuva": temiz(turnuva.group(2)),
            "link": SITE + html.unescape(turnuva.group(1)),
            "bitti": True,
        })
    return maclar


def mac_kimligi(m):
    ham = "{}|{}|{}".format(m["baslangic"], m["rakip"], m["turnuva"])
    return hashlib.sha1(ham.encode("utf-8")).hexdigest()[:16]


# ---------------------------------------------------------------- ICS

def kacis(metin):
    return metin.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", "\\n")


def katla(satir):
    b = satir.encode("utf-8")
    parcalar = []
    while len(b) > 75:
        kes = 75 if not parcalar else 74
        while (b[kes] & 0xC0) == 0x80:
            kes -= 1
        parcalar.append(b[:kes].decode("utf-8"))
        b = b[kes:]
    parcalar.append(b.decode("utf-8"))
    return "\r\n ".join(parcalar)


def ics_olustur(maclar):
    simdi = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    s = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//aurora-takvim//TR",
        "CALSCALE:GREGORIAN",
        "METHOD:PUBLISH",
        "X-WR-CALNAME:Aurora - CS2",
        "X-WR-TIMEZONE:Europe/Istanbul",
        "REFRESH-INTERVAL;VALUE=DURATION:PT1H",
        "X-PUBLISHED-TTL:PT1H",
    ]
    for m in maclar:
        bas = datetime.fromtimestamp(m["baslangic"], timezone.utc)
        bitis = bas + timedelta(hours=SERI_SURESI.get(m["seri"], 2))
        if m["skor"]:
            baslik = "{} {} {}".format(KISA_AD, m["skor"], m["rakip"])
        else:
            baslik = "{} vs {}".format(KISA_AD, m["rakip"])
        aciklama = [x for x in (m["turnuva"], m["seri"], m["link"]) if x]
        aciklama.append("Kaynak: Liquipedia (CC-BY-SA)")
        s += [
            "BEGIN:VEVENT",
            "UID:{}@aurora-takvim".format(mac_kimligi(m)),
            "DTSTAMP:" + simdi,
            "DTSTART:" + bas.strftime("%Y%m%dT%H%M%SZ"),
            "DTEND:" + bitis.strftime("%Y%m%dT%H%M%SZ"),
            "SUMMARY:" + kacis(baslik),
            "LOCATION:" + kacis(m["turnuva"]),
            "DESCRIPTION:" + kacis("\n".join(aciklama)),
        ]
        if m["link"]:
            s.append("URL:" + m["link"])
        if not m["bitti"]:
            for tetik, sure in HATIRLATMALAR:
                s += [
                    "BEGIN:VALARM",
                    "ACTION:DISPLAY",
                    "DESCRIPTION:" + kacis("{} {} sonra başlıyor".format(baslik, sure)),
                    "TRIGGER:" + tetik,
                    "END:VALARM",
                ]
        s.append("END:VEVENT")
    s.append("END:VCALENDAR")
    return "\r\n".join(katla(x) for x in s) + "\r\n"


def main():
    sayfa = json.loads(getir(API))["parse"]["text"]["*"]
    guncel = maclari_ayikla(sayfa)

    # Biten maçlar arşivde kalır; yaklaşan maçlar her seferinde sayfadan yeniden alınır
    # (saat değişen veya rakibi belli olan maçlar böylece eskisinin yerine geçer).
    arsiv = json.loads(ARSIV.read_text(encoding="utf-8")) if ARSIV.exists() else []
    gecmis = {mac_kimligi(m): m for m in arsiv}
    for m in guncel:
        if m["bitti"]:
            gecmis[mac_kimligi(m)] = m

    # Hafta içinde biten ve maçlar sayfasından düşen maçları takımın geçmişinden tamamla.
    time.sleep(30)  # Liquipedia parse istekleri arasında 30 sn istiyor
    bilinen = {(m["baslangic"], m["rakip"]) for m in gecmis.values()}
    alt_sinir = int(time.time()) - 60 * 24 * 3600
    for m in gecmis_ayikla(json.loads(getir(GECMIS_API))["parse"]["text"]["*"], alt_sinir):
        if (m["baslangic"], m["rakip"]) not in bilinen:
            gecmis[mac_kimligi(m)] = m
    bitenler = {(m["baslangic"], m["rakip"]) for m in gecmis.values()}
    guncel = [m for m in guncel if m["bitti"] or (m["baslangic"], m["rakip"]) not in bitenler]
    # Aynı maç sayfada birden çok bölümde (ör. "Upcoming" ve filtreli listeler) görünebilir.
    yaklasan = list({mac_kimligi(m): m for m in guncel if not m["bitti"]}.values())
    tum = sorted(list(gecmis.values()) + yaklasan, key=lambda m: m["baslangic"])

    KLASOR.mkdir(parents=True, exist_ok=True)
    ARSIV.write_text(json.dumps(sorted(gecmis.values(), key=lambda m: m["baslangic"]),
                                ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    with open(ICS, "w", encoding="utf-8", newline="") as f:
        f.write(ics_olustur(tum))
    print("{}: {} maç ({} yaklaşan, {} biten)".format(ICS, len(tum), len(yaklasan), len(gecmis)))


if __name__ == "__main__":
    sys.exit(main())
