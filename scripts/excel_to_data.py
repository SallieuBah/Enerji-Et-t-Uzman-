"""Portföy Excel dosyasını gerçek adlı özel veri dosyasına (data/private/portfoy-full.js) dönüştürür,
ardından sitenin okuduğu anonim data/portfoy.js dosyasını üretir (scripts/anonymize.py).

Tesis adlarından sektör çıkaran anahtar kelimeler müşteri adları içerdiği için depoda değil,
data/private/config.json dosyasında durur (data/private/ depoya eklenmez).

Kullanım:
    pip install openpyxl
    python scripts/excel_to_data.py Mohamed_Enerji_Etut_Fabrika_Portfoyu.xlsx
"""
import collections
import json
import sys
from pathlib import Path

import openpyxl

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "private" / "portfoy-full.js"
CONFIG = ROOT / "data" / "private" / "config.json"



def config():
    """Müşteri adlarını içeren özel ayarlar (sektör anahtar kelimeleri, takvim eşleştirme kuralları)."""
    if not CONFIG.exists():
        sys.exit(f"{CONFIG} bulunamadı. Bu dosya müşteri adlarını içerdiği için depoda tutulmaz; yedeğinizden geri koyun.")
    return json.loads(CONFIG.read_text(encoding="utf-8"))

# Rapor görev metninde geçen kelimeye göre kapsam etiketi
SCOPES = [("Trafo", ["trafo"]), ("Elektrik Motoru", ["motor"]), ("Pompa", ["pompa"]),
          ("Termal Kamera", ["termal"]), ("Buhar Sistemleri", ["buhar"]), ("Basınçlı Hava", ["hava", "basınçlı"]),
          ("Chiller", ["chiller"]), ("Soğutma Kulesi", ["soğutma kulesi", "soğuta kulesi"])]


# Excel'deki ilçe / serbest konum yazımlarını il adına çevirir
ALIASES = {"GEBZE": "Kocaeli", "ÇERKEZKÖY": "Tekirdağ", "ÇORLU": "Tekirdağ", "BODRUM": "Muğla",
           "İSTANBUL/AVCILAR": "İstanbul", "AFYON": "Afyon"}


def province(konum):
    key = konum.strip().replace("i", "İ").replace("ı", "I").upper()
    if key in ("AZERBAYCAN", "BELİRTİLMEMİŞ"):
        return None
    if key in ALIASES:
        return ALIASES[key]
    return key[0] + lower_tr(key[1:])


def lower_tr(s):
    return s.replace("İ", "i").replace("I", "ı").lower()


def sector(name):
    low = lower_tr(name)
    for title, keys in config()["sectors"]:
        if any(k in low for k in keys):
            return title
    return "Diğer Sanayi"


def iso(d):
    dd, mm, yy = d.split(".")
    return f"{yy}-{mm}-{dd}"


def rows(wb, sheet, first_header):
    out, header = [], None
    for r in wb[sheet].iter_rows(values_only=True):
        if header is None:
            if r[0] == first_header:
                header = [c for c in r if c is not None]
            continue
        if r[0] is not None:
            out.append(dict(zip(header, r)))
    return out


def main(path):
    wb = openpyxl.load_workbook(path, data_only=True)
    facilities = rows(wb, "Portföy Özeti", "Fabrika / Tesis")
    cities = rows(wb, "Şehir Özeti", "Şehir")
    tasks = rows(wb, "Görev Kayıtları", "Tarih")

    by_facility = collections.defaultdict(list)
    for t in tasks:
        by_facility[t["Fabrika / Tesis"]].append(t)

    F = []
    for f in facilities:
        name = f["Fabrika / Tesis"]
        scope = set()
        for t in by_facility[name]:
            text = lower_tr(t["Takvimdeki Görev Metni"])
            if t["Görev"] == "Rapor":
                scope.update(k for k, keys in SCOPES if any(x in text for x in keys))
        F.append(dict(n=name.strip(), c=f["Konum"], y=f["Liste Yılı"], t=f["Görev Özeti"], s=f["Saha Günü"],
                      r=f["Rapor Günü"], a=iso(f["İlk Görev"]), b=iso(f["Son Görev"]), k=f["Kanıt Kaydı"],
                      sec=sector(name), sc=sorted(scope), p=province(f["Konum"])))

    # Aylık saha / rapor günleri, boş aylar dahil
    month = collections.defaultdict(lambda: [0, 0])
    for t in tasks:
        month[iso(t["Tarih"])[:7]][0 if t["Görev"] == "Saha Etüdü" else 1] += 1
    keys = sorted(month)
    y, m = map(int, keys[0].split("-"))
    M = []
    while f"{y}-{m:02d}" <= keys[-1]:
        k = f"{y}-{m:02d}"
        M.append([k] + month.get(k, [0, 0]))
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)

    C = [dict(c=c["Şehir"], n=c["Fabrika / Tesis Sayısı"], d=c["Saha Etüdü Günü"],
              f=c["Ziyaret Edilen Fabrikalar / Tesisler"]) for c in cities]

    # Saha ziyaretleri tarih sırasıyla; il, Şehir Özeti sayfasındaki tesis listesinden alınır
    facility_city = {name.strip(): province(c["c"]) for c in C for name in c["f"].split(", ")}
    V = sorted([iso(t["Tarih"]), t["Fabrika / Tesis"].strip(),
                facility_city.get(t["Fabrika / Tesis"].strip()) or province(t["Konum"])]
               for t in tasks if t["Görev"] == "Saha Etüdü")

    # Rapor günleri tarih sırasıyla; il, saha etüdü yapılan tesiste saha ilinden, diğerlerinde portföy konumundan alınır
    facility_prov = {f["n"]: f["p"] for f in F}
    R = sorted([iso(t["Tarih"]), t["Fabrika / Tesis"].strip(),
                facility_city.get(t["Fabrika / Tesis"].strip()) or facility_prov.get(t["Fabrika / Tesis"].strip())]
               for t in tasks if t["Görev"] == "Rapor")

    data = json.dumps(dict(F=F, M=M, C=C, V=V, R=R), ensure_ascii=False, separators=(",", ":"), default=str)
    OUT.write_text("// Otomatik üretildi: scripts/excel_to_data.py\nwindow.PORTFOY=" + data + ";\n", encoding="utf-8")
    print(f"{OUT} yazıldı: {len(F)} tesis, {len(tasks)} görev günü, {len(C)} il")
    import anonymize
    anonymize.main()


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
