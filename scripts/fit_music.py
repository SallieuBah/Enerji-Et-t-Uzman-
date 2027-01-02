"""Hazır bir müzik parçasını videonun süresine uydurur.

Parçanın ölçü yapısına uyan bölümleri ek yerleri duyulmayacak şekilde tekrar çaldırır, kalan farkı perdeyi
bozmadan tempoyla kapatır, son saniyelerde tempoyu yumuşakça düşürür ve sesi -14 LUFS'e ayarlar.

Kullanım:
    pip install numpy
    python scripts/fit_music.py muzik.m4a 80 video/muzik-video.wav
Gerekenler: ffmpeg (rubberband ve loudnorm filtreleriyle).
"""
import json
import subprocess
import sys
import tempfile
import wave
from pathlib import Path

import numpy as np

SR = 44100
RIT_SRC = 2.4          # sondaki yavaşlayan bölüm (kaynak saniye)
RIT_TEMPO = .8         # o bölümün temposu
XF = .12               # ek yerlerindeki geçiş (sn)


def run(*args):
    subprocess.run(["ffmpeg", "-v", "error", "-y", *args], check=True)


def read(path):
    w = wave.open(str(path))
    return np.frombuffer(w.readframes(w.getnframes()), "<i2").reshape(-1, 2).astype(float) / 32768


def write(path, x):
    w = wave.open(str(path), "wb")
    w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
    w.writeframes((np.clip(x, -1, 1) * 32767).astype("<i2").tobytes())


def spectra(m, hop=1024, n=4096):
    win = np.hanning(n)
    S = np.array([np.abs(np.fft.rfft(m[i:i + n] * win))[:400] for i in range(0, len(m) - n, hop)])
    S = np.log1p(S * 50)
    return S / (np.linalg.norm(S, axis=1, keepdims=True) + 1e-9), SR / hop


def period(S, fps, lo=6, hi=26, a=16, b=46):
    """Parçanın kendini tekrar ettiği en kısa güçlü aralık (sn)."""
    def score(d):
        ts = np.arange(a, b - d - 2, 1.0)
        w = int(2 * fps)
        return np.mean([(S[int(t * fps):int(t * fps) + w] * S[int((t + d) * fps):int((t + d) * fps) + w]).sum(1).mean()
                        for t in ts]) if len(ts) else 0
    ds = np.arange(lo, hi, .02)
    sc = np.array([score(d) for d in ds])
    best = sc.max()
    return float(ds[np.argmax(sc >= best - .003)])   # en kısa, neredeyse en iyi aralık


def splice_point(S, fps, guess, d, span=1.5):
    """guess civarında, t ile t-d arasındaki benzerliğin en yüksek olduğu an."""
    best = None
    for t in np.arange(guess - span, guess + span, 1 / fps):
        i, j, w = int(t * fps), int((t - d) * fps), int(.5 * fps)
        v = float((S[i:i + w] * S[j:j + w]).sum(1).mean())
        if not best or v > best[0]:
            best = (v, t)
    return best[1]


def main(src, target, out):
    target = float(target)
    tmp = Path(tempfile.mkdtemp())
    run("-i", src, "-ac", "2", "-ar", str(SR), str(tmp / "src.wav"))
    x = read(tmp / "src.wav")
    L = len(x) / SR
    S, fps = spectra(x.mean(1))
    p = period(S, fps)

    # Kaç ölçü grubu eklenecek: hedefin biraz altında kalacak şekilde (fark tempoyla kapanır)
    need = target - (RIT_SRC / RIT_TEMPO - RIT_SRC) - L
    loops = []
    for d in (2 * p, p, p, 2 * p):
        if sum(loops) + d <= need + .5:
            loops.append(d)
    # Ek yerlerini parçanın ikinci yarısına yay, sondan önce bitir
    guesses = np.linspace(L * .72, L - 6, len(loops)) if loops else []
    plan, pos = [], 0.0
    for g, d in zip(guesses, loops):
        t = splice_point(S, fps, g, d)
        plan.append((pos, t)); pos = t - d
    plan.append((pos, L))
    print(f"tekrar aralığı {p:.2f} sn; bölümler (kaynak sn): " + ", ".join(f"{a:.2f}-{b:.2f}" for a, b in plan))

    xf = int(XF * SR)
    fade_in, fade_out = np.sin(np.linspace(0, np.pi / 2, xf))[:, None], np.cos(np.linspace(0, np.pi / 2, xf))[:, None]
    y = x[int(plan[0][0] * SR):int(plan[0][1] * SR) + xf].copy()
    for a, b in plan[1:]:
        seg = x[int(a * SR):int(b * SR) + xf].copy()
        y[-xf:] = y[-xf:] * fade_out + seg[:xf] * fade_in
        y = np.concatenate([y, seg[xf:]])
    y = y[:-xf] if len(plan) > 1 else y
    spliced = len(y) / SR

    # Gövdeyi sabit tempoyla, son RIT_SRC saniyeyi yavaş tempoyla gerdir
    body, tail = y[:-int(RIT_SRC * SR)], y[-int(RIT_SRC * SR):]
    tempo = (spliced - RIT_SRC) / (target - RIT_SRC / RIT_TEMPO)
    write(tmp / "body.wav", body); write(tmp / "tail.wav", tail)
    run("-i", str(tmp / "body.wav"), "-af", f"rubberband=tempo={tempo:.5f}", str(tmp / "body2.wav"))
    # Sondaki yavaşlama kademeli: tempo 1'den RIT_TEMPO'ya iner
    parts, n = [], 6
    for k in range(n):
        seg = tail[int(k * len(tail) / n):int((k + 1) * len(tail) / n)]
        write(tmp / f"t{k}.wav", seg)
        tk = tempo + (RIT_TEMPO - tempo) * ((k + .5) / n) ** .8
        run("-i", str(tmp / f"t{k}.wav"), "-af", f"rubberband=tempo={tk:.4f}", str(tmp / f"t{k}s.wav"))
        parts.append(read(tmp / f"t{k}s.wav"))
    z = read(tmp / "body2.wav")
    for seg in parts:
        k2 = min(int(.02 * SR), len(seg) // 4, len(z) // 4)
        z[-k2:] = z[-k2:] * np.linspace(1, 0, k2)[:, None] + seg[:k2] * np.linspace(0, 1, k2)[:, None]
        z = np.concatenate([z, seg[k2:]])
    n = int(target * SR)
    z = z[:n] if len(z) >= n else np.concatenate([z, np.zeros((n - len(z), 2))])
    f = int(1.2 * SR)
    z[-f:] *= np.linspace(1, 0, f)[:, None] ** 1.5           # temiz bitiş
    write(tmp / "fit.wav", z)
    # İki geçişli, doğrusal ses seviyesi ayarı: parçanın kendi yükselişi (dinamiği) korunur
    probe = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(tmp / "fit.wav"), "-af",
                            "loudnorm=I=-14:TP=-1.5:LRA=20:print_format=json", "-f", "null", "-"],
                           capture_output=True, text=True).stderr
    meas = json.loads(probe[probe.rindex("{"):probe.rindex("}") + 1])
    run("-i", str(tmp / "fit.wav"), "-af",
        "loudnorm=I=-14:TP=-1.5:LRA=20:linear=true:measured_I={input_i}:measured_TP={input_tp}:"
        "measured_LRA={input_lra}:measured_thresh={input_thresh}:offset={target_offset}".format(**meas),
        "-ar", str(SR), out)
    print(f"{out} yazıldı: {target:.0f} sn, gövde temposu x{tempo:.3f}, son {RIT_SRC / RIT_TEMPO:.1f} sn yavaşlıyor")


if __name__ == "__main__":
    if len(sys.argv) != 4:
        sys.exit(__doc__)
    main(*sys.argv[1:])
