"""VAT Enerji plan takviminden (Takvim sayfası) Mohamed'in görevlerini okuyup portföy verisini günceller.

Gerçek adlı veri data/private/portfoy-full.js dosyasında tutulur; ardından sitenin okuduğu anonim
data/portfoy.js üretilir (scripts/anonymize.py). Takvim metnini tesis adlarına bağlayan kurallar müşteri adları
içerdiği için data/private/config.json dosyasındadır (data/private/ depoya eklenmez).

Verilen tarihten (varsayılan 2026-01-01) önceki kayıtlar mevcut özel veriden aynen korunur; o tarihten
itibaren saha etüdü ve rapor günleri takvimden yeniden hesaplanır. Tesis konumları "Rapor Takibi" sayfasından alınır.

Kurallar (önceki portföy yöntemiyle aynı):
  * Saha etüdü: tesis adıyla birlikte "Etüt -" ile başlayan kayıt ("Etüt yazılımı" işleri sayılmaz)
  * Rapor: "Rapor" ile başlayan kayıt
  * Tatil, izin, eğitim, revize notu gibi kayıtlar ve güvenli eşleşmeyen tesisler sayılmaz; betik bunları listeler

Kullanım:
    pip install openpyxl
    python scripts/plan_to_data.py "VAT ENERJİ PLANN.xlsx" [2026-01-01]
"""
import collections
import datetime
import json
import re
import sys
from pathlib import Path

import openpyxl

sys.path.insert(0, str(Path(__file__).resolve().parent))
from excel_to_data import OUT as DATA, SCOPES, config, lower_tr, province, sector  # noqa: E402
import anonymize  # noqa: E402

PERSON = "mohamed"

# Takvim metni → tesis adı kuralları, sayılmayacak kayıtlar ve özel kapsamlar: data/private/config.json
# (rules: [desen, [tesis adları]], skip: [desen], scope_override: {tesis: [kapsamlar]}, display: {ad: görünen ad})
CFG = config()
RULES, SKIP, SCOPE_OVERRIDE = CFG["rules"], CFG["skip"], CFG["scope_override"]

up = lambda s: s.replace("i", "İ").replace("ı", "I").upper()
STOP = set(up(w) for w in (
    "rapor raporu etüt etut trafo trafosu elektrik elektirk motoru motor pompa yazılım ile ve termal revize fabrika "
    "fab tesisi tesis gıda kimya tekstil alüminyum yağ sanayi soğutma soğuta kulesi chiller kompresör basınçlı hava "
    "buhar kazan üretim rooftop birleştirme proje icmal blower kişi gelecek").split())


def toks(s):
    return [w for w in re.sub(r"[^0-9A-ZÇĞİÖŞÜ ]", " ", up(s)).split() if w not in STOP and len(w) > 1]


def segments(text):
    """Bir hücreyi görevlere böler: 'Rapor - A / Rapor - B' veya alt alta satırlar."""
    text = text.replace("\n", " / ")
    parts = re.split(r"(?i)\s*/\s*(?=(?:rapor|etüt|etut)\b)|\s+(?=(?:rapor|etüt)\s*-)", text)
    return [re.sub(r"\s+", " ", p).strip(" /") for p in parts if p.strip(" /")]


def kind(seg):
    u = up(seg).strip()
    if re.match(r"^ETÜT\s*[-–]", u) and "YAZILIM" not in u[:25]:
        return "Saha"
    if u.startswith("RAPOR"):
        return "Rapor"
    return None


def read_plan(path, start):
    wb = openpyxl.load_workbook(path, data_only=True)
    ws = wb["Takvim"]
    date_rows = [r for r in range(1, ws.max_row + 1) if isinstance(ws.cell(r, 2).value, datetime.datetime)]
    cells = []
    for r in range(1, ws.max_row + 1):
        a = ws.cell(r, 1).value
        if not (isinstance(a, str) and a.strip().lower() == PERSON):
            continue
        dr = max(x for x in date_rows if x < r)
        for c in range(2, 7):
            d, v = ws.cell(dr, c).value, ws.cell(r, c).value
            if isinstance(d, datetime.datetime) and v not in (None, "") and start <= d.date().isoformat() <= f"{start[:4]}-12-31":
                cells.append((d.date().isoformat(), str(v).strip()))
    places = {}
    for row in wb["Rapor Takibi"].iter_rows(min_row=2, values_only=True):
        if row[3] and row[4]:
            places.setdefault(str(row[3]).strip(), str(row[4]).strip())
    return cells, places


def match(seg, known):
    u = up(seg)
    if any(re.search(p, u) for p in SKIP):
        return []
    for pat, names in RULES:
        if re.search(pat, u):
            return names
    ts = toks(re.sub(r"(?i)^(rapor|etüt)\s*[-–/]*", "", seg))
    best = None
    for name in known:
        ct = toks(name)
        if not ts or not ct:
            continue
        first = any(ts[0] == c or (len(ts[0]) >= 5 and c.startswith(ts[0][:5])) for c in ct)
        hit = sum(len(w) for w in ts if any(w == c or (len(w) >= 5 and c.startswith(w[:5])) for c in ct))
        if first and hit >= 4:
            score = hit / (1 + .15 * len(ct))
            if not best or score > best[0]:
                best = (score, name)
    return [best[1]] if best else []


def main(path, start="2026-01-01"):
    t = DATA.read_text(encoding="utf-8")
    old = json.loads(t[t.index("=") + 1:t.rindex(";")])
    cells, places = read_plan(path, start)

    meta = {f["n"]: f for f in old["F"]}                          # mevcut tesis bilgileri
    konum = {n: f["c"] for n, f in meta.items()}
    for n, k in places.items():
        konum.setdefault(n, k)
    # Rapor Takibi'ndeki uzun adları portföyde kullanılan kısa adlarla eşle
    display = CFG["display"]
    for a, b in display.items():
        if a in konum:
            konum.setdefault(b, konum[a])
    known = list(konum)

    V = [v for v in old["V"] if v[0] < start]
    R = [r for r in old["R"] if r[0] < start]
    texts = collections.defaultdict(list)
    skipped = []
    field_city = {}
    for d, cell in cells:
        for seg in segments(cell):
            k = kind(seg)
            if not k:
                skipped.append((d, seg))
                continue
            names = match(seg, known)
            if not names:
                skipped.append((d, seg))
                continue
            for n in names:
                n = display.get(n, n)
                p = province(konum.get(n, "Belirtilmemiş"))
                (V if k == "Saha" else R).append([d, n, p])
                texts[n].append((k, seg))

    # Saha etüdü yapılan tesisin raporları da saha iline yazılır (önceki yöntemle aynı)
    seen = {n: p for _, n, p in V}
    R = [[d, n, seen.get(n, p)] for d, n, p in R]

    # Tesis listesini tüm kayıtlardan yeniden kur
    rec = collections.defaultdict(lambda: {"s": 0, "r": 0, "d": []})
    for d, n, p in V:
        rec[n]["s"] += 1; rec[n]["d"].append(d); field_city[n] = p
    for d, n, p in R:
        rec[n]["r"] += 1; rec[n]["d"].append(d)
    F = []
    for n, x in rec.items():
        m = meta.get(n, {})
        sc = set(m.get("sc", []))
        for k, seg in texts.get(n, []):
            low = lower_tr(seg)
            if k == "Rapor":
                sc.update(s for s, keys in SCOPES if any(w in low for w in keys))
                if re.fullmatch(r"(?i)rapor\s*-\s*" + re.escape(n.split()[0]) + r"\S*", seg.strip()) and n in SCOPE_OVERRIDE:
                    sc.update(SCOPE_OVERRIDE[n])
        c = m.get("c") or konum.get(n, "Belirtilmemiş").upper()
        ds = sorted(x["d"])
        F.append(dict(n=n, c=c, y=m.get("y", int(ds[0][:4])),
                      t="Saha Etüdü + Rapor" if x["s"] and x["r"] else ("Saha Etüdü" if x["s"] else "Rapor"),
                      s=x["s"], r=x["r"], a=ds[0], b=ds[-1], k=x["s"] + x["r"],
                      sec=m.get("sec") or sector(n), sc=sorted(sc), p=m.get("p") or province(c)))
    F.sort(key=lambda f: (-(f["s"] > 0 and f["r"] > 0), -f["s"], -f["k"], f["n"]))

    # İl özeti (yalnız saha etüdü), aylık görev günleri
    city = collections.defaultdict(lambda: {"f": set(), "d": 0})
    for d, n, p in V:
        city[p]["f"].add(n); city[p]["d"] += 1
    C = sorted([dict(c=up(p), n=len(v["f"]), d=v["d"], f=", ".join(sorted(v["f"], key=lower_tr))) for p, v in city.items()],
               key=lambda c: (-c["n"], -c["d"], c["c"]))
    month = collections.defaultdict(lambda: [0, 0])
    for d, *_ in V:
        month[d[:7]][0] += 1
    for d, *_ in R:
        month[d[:7]][1] += 1
    keys = sorted(month)
    y, mth = map(int, keys[0].split("-"))
    M = []
    while f"{y}-{mth:02d}" <= keys[-1]:
        k = f"{y}-{mth:02d}"
        M.append([k] + month.get(k, [0, 0]))
        y, mth = (y + 1, 1) if mth == 12 else (y, mth + 1)

    data = dict(F=F, M=M, C=C, V=sorted(V), R=sorted(R))
    DATA.write_text("// Otomatik üretildi: scripts/excel_to_data.py + scripts/plan_to_data.py\nwindow.PORTFOY="
                    + json.dumps(data, ensure_ascii=False, separators=(",", ":")) + ";\n", encoding="utf-8")
    print(f"{DATA} yazıldı: {len(F)} tesis, {len(V)} saha + {len(R)} rapor günü, {len(C)} il")
    anonymize.main()
    print(f"Sayılmayan {len(skipped)} kayıt:")
    for d, s in skipped:
        print("  ", d, s)


if __name__ == "__main__":
    if len(sys.argv) not in (2, 3):
        sys.exit(__doc__)
    main(*sys.argv[1:])
