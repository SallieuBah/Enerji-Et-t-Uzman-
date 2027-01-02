"""Gerçek adlı özel veriden sitenin okuduğu anonim veriyi üretir.

    data/private/portfoy-full.js  →  data/portfoy.js
    data/private/vakalar-full.js  →  data/vakalar.js

Tesis adları kimlik koduna (F001, F002 …) çevrilir; site her tesisi türü ve iliyle gösterir
("Gıda tesisi 2 · İstanbul"). Vaka çalışmaları yalnızca tür ve bölgeyle anlatılır. İlçe bilgisi,
tesis adı listeleri ve ekipman markaları çıkarılır. data/private/ klasörü depoya eklenmez.

Kullanım:
    python scripts/anonymize.py
"""
import collections
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PRIVATE = ROOT / "data" / "private"

# Vaka çalışmalarında il yerine gösterilen bölge
REGION = {
    "Marmara": ("Marmara", "Marmara"), "Ege": ("Ege", "Aegean"), "İç Anadolu": ("İç Anadolu", "Central Anatolia"),
    "Akdeniz": ("Akdeniz", "Mediterranean"), "Karadeniz": ("Karadeniz", "Black Sea"),
    "Doğu Anadolu": ("Doğu Anadolu", "Eastern Anatolia"), "Güneydoğu Anadolu": ("Güneydoğu Anadolu", "Southeastern Anatolia"),
}
PROVINCE_REGION = {
    **dict.fromkeys(["İstanbul", "Kocaeli", "Tekirdağ", "Bursa", "Sakarya", "Yalova", "Bilecik", "Kırklareli", "Edirne",
                     "Çanakkale", "Balıkesir"], "Marmara"),
    **dict.fromkeys(["İzmir", "Manisa", "Aydın", "Denizli", "Muğla", "Afyon", "Uşak", "Kütahya"], "Ege"),
    **dict.fromkeys(["Ankara", "Eskişehir", "Konya", "Kayseri", "Aksaray", "Karaman", "Kırıkkale", "Kırşehir", "Nevşehir",
                     "Niğde", "Sivas", "Yozgat", "Çankırı"], "İç Anadolu"),
    **dict.fromkeys(["Adana", "Mersin", "Osmaniye", "Antalya", "Hatay", "Kahramanmaraş", "Isparta", "Burdur"], "Akdeniz"),
    **dict.fromkeys(["Samsun", "Trabzon", "Bolu", "Düzce", "Zonguldak", "Ordu", "Rize", "Giresun"], "Karadeniz"),
    **dict.fromkeys(["Malatya", "Bingöl", "Kars", "Erzurum", "Elazığ", "Van"], "Doğu Anadolu"),
    **dict.fromkeys(["Gaziantep", "Şanlıurfa", "Diyarbakır", "Mardin", "Adıyaman"], "Güneydoğu Anadolu"),
}
# Vaka çalışmalarındaki tesis türü (sektöre göre)
KIND = {
    "Metal, Otomotiv & Makine": ("Metal ve otomotiv tesisi", "Metal & automotive plant"),
    "Otel, Ticari & Kamu": ("Otel ve ticari bina", "Hotel & commercial building"),
    "Gıda & İçecek": ("Gıda tesisi", "Food plant"),
    "Tekstil": ("Tekstil tesisi", "Textile plant"),
    "Kimya, Plastik & İlaç": ("Kimya tesisi", "Chemical plant"),
    "Cam, Seramik, Çimento & Maden": ("Cam, seramik ve çimento tesisi", "Glass, ceramics & cement plant"),
    "Kağıt & Ambalaj": ("Kağıt ve ambalaj tesisi", "Paper & packaging plant"),
    "Diğer Sanayi": ("Sanayi tesisi", "Industrial plant"),
}
BRANDS = r"\b(Climaveneta|Trane)\s*"           # vaka açıklamalarındaki ekipman markaları


def load(path, var):
    t = path.read_text(encoding="utf-8")
    return json.loads(t[t.index("=") + 1:t.rindex(";")])


def save(path, var, obj, note):
    path.write_text(f"// Otomatik üretildi: scripts/anonymize.py · {note}\nwindow.{var}="
                    + json.dumps(obj, ensure_ascii=False, separators=(",", ":")) + ";\n", encoding="utf-8")


def main():
    full = load(PRIVATE / "portfoy-full.js", "PORTFOY")
    ids = {f["n"]: f"F{i + 1:03d}" for i, f in enumerate(full["F"])}

    # Aynı tür ve ildeki tesisleri numarala (yalnız birden fazla varsa)
    group = collections.defaultdict(list)
    for f in full["F"]:
        group[(f["sec"], f["p"] or f["c"])].append(f)
    q = {}
    for fs in group.values():
        if len(fs) > 1:
            for i, f in enumerate(sorted(fs, key=lambda x: -x["k"])):
                q[f["n"]] = i + 1

    F = []
    for f in full["F"]:
        place = f["p"].replace("i", "İ").upper() if f["p"] else f["c"].upper()   # ilçe bilgisi atılır
        F.append(dict(n=ids[f["n"]], q=q.get(f["n"], 0), c=place, t=f["t"], s=f["s"], r=f["r"], a=f["a"], b=f["b"],
                      k=f["k"], sec=f["sec"], sc=f["sc"], p=f["p"]))
    C = [dict(c=c["c"], n=c["n"], d=c["d"]) for c in full["C"]]               # tesis adı listesi atılır
    V = [[d, ids[n], p] for d, n, p in full["V"]]
    R = [[d, ids[n], p] for d, n, p in full["R"]]
    save(ROOT / "data" / "portfoy.js", "PORTFOY", dict(F=F, M=full["M"], C=C, V=V, R=R),
         "anonim portföy (tesis adları yerine kodlar)")

    meta = {f["n"]: f for f in full["F"]}
    cases = []
    for i, v in enumerate(load(PRIVATE / "vakalar-full.js", "VAKALAR")):
        f = meta[v["tesis"]]
        reg = REGION[PROVINCE_REGION.get(f["p"], "Marmara")]
        kind = KIND[f["sec"]]
        evo = [{**e, "d": re.sub(BRANDS, "", e["d"]), "de": re.sub(BRANDS, "", e["de"])} for e in v["evo"]]
        cases.append(dict(id=f"c{i + 1}", fid=ids[v["tesis"]], tesis=dict(tr=f"{kind[0]} · {reg[0]}", en=f"{kind[1]} · {reg[1]}"),
                          sektor=f["sec"], evo=evo))
    save(ROOT / "data" / "vakalar.js", "VAKALAR", cases, "anonim vaka çalışmaları")
    print(f"Anonim veri yazıldı: {len(F)} tesis, {len(cases)} vaka")


if __name__ == "__main__":
    main()
