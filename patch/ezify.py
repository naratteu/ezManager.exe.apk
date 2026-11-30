#!/usr/bin/env python3
"""Turn a patched Winlator source tree into a separate "ezManager" app.

Run from the Winlator app checkout:  python3 ezify.py path/to/ezManager.exe

Winlator has its data path (/data/data/com.winlator/...) baked into the source and into the binaries of the
bundled Wine environment, so the application ID cannot simply be changed in Gradle. Every occurrence is rewritten
here. The new ID is an anagram of the old one on purpose: same length keeps the binaries valid, and same bytes
keep the tar header checksums valid, so the archives can be rewritten as a byte stream without unpacking them.
"""
import io, pathlib, re, subprocess, sys, tempfile

OLD, NEW, LABEL = b"com.winlator", b"com.rotalniw", "ezManager"
assert len(OLD) == len(NEW) and sorted(OLD) == sorted(NEW)
main = pathlib.Path("app/src/main")

# 1. Application ID (the Java namespace stays com.winlator) and the paths / authority derived from it.
gradle = pathlib.Path("app/build.gradle")
gradle.write_text(gradle.read_text().replace("applicationId 'com.winlator'", "applicationId '%s'" % NEW.decode()))
for f in [*main.rglob("*.java"), *main.rglob("*.h"), *main.rglob("*.c"), *main.rglob("*.cpp"), main / "AndroidManifest.xml"]:
    s = f.read_text(errors="surrogateescape")
    t = re.sub(r"(/data/(?:data|user/0)/)com\.winlator|com\.winlator(\.FileProvider)",
               lambda m: (m[1] or "") + NEW.decode() + (m[2] or ""), s)
    if t != s: f.write_text(t, errors="surrogateescape")

# 2. The same path inside the bundled archives (Wine, Box64, graphics drivers).
for f in main.rglob("*.tzst"):
    data = subprocess.run(["zstd", "-dc", str(f)], check=True, capture_output=True).stdout
    if OLD not in data: continue
    with tempfile.NamedTemporaryFile() as tmp:  # from a file, so the frame records its size (the installer's progress bar needs it)
        tmp.write(data.replace(OLD, NEW)); tmp.flush()
        subprocess.run(["zstd", "-q", "-19", "-T0", "-f", tmp.name, "-o", str(f)], check=True)
    print("rewrote", f, data.count(OLD))

# 3. Name.
strings = main / "res/values/strings.xml"
strings.write_text(re.sub(r'(<string name="app_name">)[^<]*', r"\g<1>" + LABEL, strings.read_text()))

# 4. Launcher icon: the largest icon found in the exe.
if len(sys.argv) > 1:
    import pefile
    from PIL import Image
    pe = pefile.PE(sys.argv[1])
    icons = next(e for e in pe.DIRECTORY_ENTRY_RESOURCE.entries if e.id == pefile.RESOURCE_TYPE["RT_ICON"])
    best = None
    for entry in icons.directory.entries:
        d = entry.directory.entries[0].data.struct
        raw = pe.get_data(d.OffsetToData, d.Size)
        if raw[:4] != b"\x89PNG":  # a bare DIB: wrap it in a one-image .ico so Pillow can read it
            w, h, bpp = raw[4], raw[8] // 2 if raw[9] == 0 else 0, raw[14]
            raw = (b"\0\0\1\0\1\0" + bytes([w, int.from_bytes(raw[8:12], "little") // 2 % 256, 0, 0]) +
                   (1).to_bytes(2, "little") + bpp.to_bytes(2, "little") + len(raw).to_bytes(4, "little") + (22).to_bytes(4, "little") + raw)
        try: img = Image.open(io.BytesIO(raw)).convert("RGBA")
        except Exception: continue
        if best is None or img.width > best.width: best = img
    for name, px in {"mdpi": 48, "hdpi": 72, "xhdpi": 96, "xxhdpi": 144, "xxxhdpi": 192}.items():
        out = best.resize((px, px), Image.NEAREST if best.width < 64 else Image.LANCZOS)
        for f in ("ic_launcher.png", "ic_launcher_round.png"): out.save(main / "res" / ("mipmap-" + name) / f)
    for f in (main / "res/mipmap-anydpi-v26").glob("ic_launcher*.xml"): f.unlink()  # drop the adaptive icon so the PNGs are used
    print("icon", best.size)
