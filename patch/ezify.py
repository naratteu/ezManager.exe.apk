#!/usr/bin/env python3
"""Turn a patched Winlator source tree into a separate app that wraps one exe.

Run from the Winlator app checkout:

    python3 ezify.py --id exe.ezmanagr --label ezManager --exe path/to/ezManager.exe

Winlator has its data path (/data/data/com.winlator/...) baked into the source and into the binaries of the
bundled Wine environment, so the application ID cannot simply be changed in Gradle: every occurrence is rewritten
here. The binaries hold that path in fixed-size fields, which is why the new ID must be exactly as long as the
old one (12 characters). The archives are patched as a byte stream, without unpacking them.
"""
import argparse, io, pathlib, re, subprocess, tempfile

OLD = b"com.winlator"
args = argparse.ArgumentParser()
args.add_argument("--id", required=True, help="application ID, exactly %d characters, e.g. exe.ezmanagr" % len(OLD))
args.add_argument("--label", required=True, help="app name shown in the launcher")
args.add_argument("--exe", help="exe to take the launcher icon from")
args = args.parse_args()
NEW = args.id.encode()
if len(NEW) != len(OLD) or not re.fullmatch(r"[a-z][a-z0-9_]*(\.[a-z][a-z0-9_]*)+", args.id):
    raise SystemExit("--id must be a valid application ID of exactly %d characters (got %r)" % (len(OLD), args.id))
main = pathlib.Path("app/src/main")


def retar(data):
    """Replace OLD with NEW in a tar stream and fix the checksum of every header the replacement touched."""
    data, pos = bytearray(data.replace(OLD, NEW)), 0
    while pos + 512 <= len(data) and any(data[pos:pos + 512]):
        header = data[pos:pos + 512]
        size = int(header[124:136].rstrip(b"\0 ") or b"0", 8)
        data[pos + 148:pos + 156] = b"%06o\0 " % sum(header[:148] + b" " * 8 + header[156:])
        pos += 512 + (size + 511) // 512 * 512
    return bytes(data)


# 1. Application ID (the Java namespace stays com.winlator) and the paths / authority derived from it.
gradle = pathlib.Path("app/build.gradle")
gradle.write_text(gradle.read_text().replace("applicationId 'com.winlator'", "applicationId '%s'" % args.id))
for f in [*main.rglob("*.java"), *main.rglob("*.h"), *main.rglob("*.c"), *main.rglob("*.cpp"), main / "AndroidManifest.xml"]:
    s = f.read_text(errors="surrogateescape")
    t = re.sub(r"(/data/(?:data|user/0)/)com\.winlator|com\.winlator(\.FileProvider)",
               lambda m: (m[1] or "") + args.id + (m[2] or ""), s)
    if t != s: f.write_text(t, errors="surrogateescape")

# 2. The same path inside the bundled archives (Wine, Box64, graphics drivers).
for f in sorted(main.rglob("*.tzst")):
    data = subprocess.run(["zstd", "-dc", str(f)], check=True, capture_output=True).stdout
    if OLD not in data: continue
    with tempfile.NamedTemporaryFile() as tmp:  # from a file, so the frame records its size (the installer's progress bar needs it)
        tmp.write(retar(data)); tmp.flush()
        subprocess.run(["zstd", "-q", "-19", "-T0", "-f", tmp.name, "-o", str(f)], check=True)
    subprocess.run("zstd -dc '%s' | tar -t > /dev/null" % f, shell=True, check=True)  # still a readable archive
    print("rewrote", f, data.count(OLD))

# 3. Name.
strings = main / "res/values/strings.xml"
strings.write_text(re.sub(r'(<string name="app_name">)[^<]*', lambda m: m[1] + args.label, strings.read_text()))

# 4. Launcher icon: the largest icon found in the exe.
if args.exe:
    import pefile
    from PIL import Image
    pe, best = pefile.PE(args.exe), None
    icons = next(e for e in pe.DIRECTORY_ENTRY_RESOURCE.entries if e.id == pefile.RESOURCE_TYPE["RT_ICON"])
    for entry in icons.directory.entries:
        d = entry.directory.entries[0].data.struct
        raw = pe.get_data(d.OffsetToData, d.Size)
        if raw[:4] != b"\x89PNG":  # a bare DIB: wrap it in a one-image .ico so Pillow can read it
            width, height, bpp = raw[4], int.from_bytes(raw[8:12], "little") // 2 % 256, raw[14]
            raw = (b"\0\0\1\0\1\0" + bytes([width, height, 0, 0]) + (1).to_bytes(2, "little") + bpp.to_bytes(2, "little") +
                   len(raw).to_bytes(4, "little") + (22).to_bytes(4, "little") + raw)
        try: img = Image.open(io.BytesIO(raw)).convert("RGBA")
        except Exception: continue
        if best is None or img.width > best.width: best = img
    for name, px in {"mdpi": 48, "hdpi": 72, "xhdpi": 96, "xxhdpi": 144, "xxxhdpi": 192}.items():
        out = best.resize((px, px), Image.LANCZOS)
        for f in ("ic_launcher.png", "ic_launcher_round.png"): out.save(main / "res" / ("mipmap-" + name) / f)
    for f in (main / "res/mipmap-anydpi-v26").glob("ic_launcher*.xml"): f.unlink()  # drop the adaptive icon so the PNGs are used
    print("icon", best.size)
