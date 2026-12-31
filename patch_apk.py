#!/usr/bin/env python3
"""bloczigram: переупаковка готового MargyGram.apk. GPL-2.0-or-later."""
import argparse, io, json, os, re, shutil, struct, subprocess, sys, tempfile, zipfile

OLD_PKG = "cat.narezany.margygram"
OLD_NAME = "Margy Gram"
OLD_GIT = "https://git.narez.xyz/narezany/MargyGram"
OLD_BADGES = "https://margy.narez.xyz/api/gram/badges"
# Строки с этими ключами говорят об авторе и донате: их не переименовываем
KEEP_KEYS = ("MargeletBadge", "MargyBadge", "MargyDonate", "MargeletCat")

u16 = lambda b, o: struct.unpack_from("<H", b, o)[0]
u32 = lambda b, o: struct.unpack_from("<I", b, o)[0]


def warn(m):
    print("  !! " + m, file=sys.stderr)


# ---------------- пул строк (общий для binary XML и resources.arsc) ----------
class Pool:
    def __init__(self, buf, off):
        _, hsize, size, n, nstyle, flags, sstart, ststart = struct.unpack_from("<HHIIIIII", buf, off)
        self.size, self.flags, self.utf8 = size, flags, bool(flags & 0x100)
        chunk = bytes(buf[off:off + size])
        self.raw, self.text = [], []
        for i in range(n):
            p = sstart + u32(chunk, hsize + 4 * i)
            q = p
            if self.utf8:
                q += 2 if chunk[q] & 0x80 else 1
                ln = chunk[q]; q += 1
                if ln & 0x80:
                    ln = ((ln & 0x7F) << 8) | chunk[q]; q += 1
                end = q + ln + 1
                self.text.append(chunk[q:q + ln].decode("utf-8", "surrogatepass"))
            else:
                ln = u16(chunk, q); q += 2
                if ln & 0x8000:
                    ln = ((ln & 0x7FFF) << 16) | u16(chunk, q); q += 2
                end = q + ln * 2 + 2
                self.text.append(chunk[q:q + ln * 2].decode("utf-16-le", "surrogatepass"))
            self.raw.append(chunk[p:end])
        self.style_off = [u32(chunk, hsize + 4 * n + 4 * i) for i in range(nstyle)]
        self.style_data = chunk[ststart:] if nstyle else b""
        self.changed = False

    def set(self, i, s):
        if s == self.text[i]:
            return
        def l8(n):
            return bytes([n]) if n < 128 else bytes([0x80 | (n >> 8), n & 0xFF])
        units = len(s.encode("utf-16-le", "surrogatepass")) // 2
        if self.utf8:
            d = s.encode("utf-8", "surrogatepass")
            self.raw[i] = l8(units) + l8(len(d)) + d + b"\0"
        else:
            head = struct.pack("<H", units) if units < 0x8000 else struct.pack("<HH", 0x8000 | (units >> 16), units & 0xFFFF)
            self.raw[i] = head + s.encode("utf-16-le", "surrogatepass") + b"\0\0"
        self.text[i] = s
        self.changed = True

    def build(self):
        n, ns = len(self.raw), len(self.style_off)
        offs, data = [], bytearray()
        for r in self.raw:
            offs.append(len(data)); data += r
        data += b"\0" * (-len(data) % 4)
        sstart = 28 + 4 * (n + ns)
        ststart = sstart + len(data) if ns else 0
        size = sstart + len(data) + len(self.style_data)
        flags = self.flags & ~1 if self.changed else self.flags
        return (struct.pack("<HHIIIIII", 1, 28, size, n, ns, flags, sstart, ststart)
                + struct.pack("<%dI" % n, *offs) + struct.pack("<%dI" % ns, *self.style_off)
                + bytes(data) + self.style_data)


def replace_first_pool(buf, hsize, pool):
    out = bytearray(buf[:hsize]) + pool.build() + buf[hsize + pool.size:]
    struct.pack_into("<I", out, 4, len(out))
    return out


# ---------------- binary XML ------------------------------------------------
def xml_elements(buf):
    """(имя, [(атрибут, тип, значение, смещение значения)])"""
    pool = Pool(buf, 8)
    o = 8
    while o < len(buf):
        typ, hs, size = struct.unpack_from("<HHI", buf, o)
        if typ == 0x0102:
            ext = o + hs
            name = pool.text[u32(buf, ext + 4)]
            astart, asize, acount = struct.unpack_from("<HHH", buf, ext + 8)
            attrs = []
            for i in range(acount):
                a = ext + astart + i * asize
                attrs.append((pool.text[u32(buf, a + 4)], buf[a + 15], u32(buf, a + 16), a + 16))
            yield name, attrs
        o += size


def patch_manifest(data, cfg):
    buf = bytearray(data)
    for name, attrs in xml_elements(buf):
        if name == "manifest":
            for an, typ, val, off in attrs:
                if an == "versionCode":
                    struct.pack_into("<I", buf, off, val + int(cfg["BUILD_NUMBER"]))
    pool = Pool(buf, 8)
    for i, s in enumerate(pool.text):
        if re.fullmatch(r"\.[A-Za-z_][\w.$]*", s):     # относительное имя класса
            s = OLD_PKG + s
            pool.set(i, s)
            continue
        pool.set(i, s.replace(OLD_PKG, cfg["PACKAGE"]).replace(OLD_NAME, cfg["APP_NAME"]))
    return bytes(replace_first_pool(buf, 8, pool))


def patch_xml(data, cfg):
    if data[:2] != b"\x03\x00":
        return data
    pool = Pool(data, 8)
    for i, s in enumerate(pool.text):
        pool.set(i, s.replace(OLD_PKG, cfg["PACKAGE"]))
    return bytes(replace_first_pool(bytearray(data), 8, pool)) if pool.changed else data


# ---------------- resources.arsc -------------------------------------------
def arsc_entries(buf):
    """(тип, ключ, dpi, тип значения, значение, смещение значения)"""
    o = u16(buf, 2) + Pool(buf, u16(buf, 2)).size
    while o < len(buf):
        typ, hs, size = struct.unpack_from("<HHI", buf, o)
        if typ == 0x0200:
            types = Pool(buf, o + u32(buf, o + 268))
            keys = Pool(buf, o + u32(buf, o + 276))
            c = o + hs
            while c < o + size:
                ct, chs, cs = struct.unpack_from("<HHI", buf, c)
                if ct == 0x0201:
                    tid, flags = buf[c + 8], buf[c + 9]
                    count, start = u32(buf, c + 12), u32(buf, c + 16)
                    dpi = u16(buf, c + 34)
                    for i in range(count):
                        if flags & 1:                       # sparse
                            eo = u16(buf, c + chs + 4 * i + 2) * 4
                        elif flags & 2:                     # offset16
                            eo = u16(buf, c + chs + 2 * i)
                            if eo == 0xFFFF:
                                continue
                            eo *= 4
                        else:
                            eo = u32(buf, c + chs + 4 * i)
                            if eo == 0xFFFFFFFF:
                                continue
                        e = c + start + eo
                        eflags = u16(buf, e + 2)
                        if eflags & 8:                      # compact
                            key, vt, val, voff = u16(buf, e), eflags >> 8, u32(buf, e + 4), e + 4
                        elif eflags & 1:                    # составной ресурс
                            continue
                        else:
                            v = e + u16(buf, e)
                            key, vt, val, voff = u32(buf, e + 4), buf[v + 3], u32(buf, v + 4), v + 4
                        yield types.text[tid - 1], keys.text[key], dpi, vt, val, voff
                c += cs
        o += size


def patch_arsc(data, cfg):
    buf = bytearray(data)
    head = u16(buf, 2)
    pool = Pool(buf, head)
    keep, appname = set(), set()
    for typ, key, _, vt, val, _ in arsc_entries(buf):
        if typ == "string" and vt == 3:
            if key.startswith(KEEP_KEYS):
                keep.add(val)
            if key in ("AppName", "AppNameBeta"):
                appname.add(val)
    for i, s in enumerate(pool.text):
        if i in appname:
            pool.set(i, cfg["APP_NAME"])
        elif s.startswith("res/") or i in keep:
            continue
        elif OLD_NAME in s and "@narezany" in s and len(s) > 80:
            pool.set(i, "%s — неофициальный фан-форк / unofficial fan fork.\n\n%s" % (cfg["APP_NAME"], s))
        else:
            s = s.replace("git.narez.xyz/narezany/MargyGram", "github.com/%s/bloczigram" % cfg["GH_USER"])
            s = s.replace("@margy_underground", "").replace("margy_underground", "")
            pool.set(i, s.replace(OLD_NAME, cfg["APP_NAME"]).replace(OLD_PKG, cfg["PACKAGE"]))
    o = head + pool.size
    while o < len(buf):
        typ, hs, size = struct.unpack_from("<HHI", buf, o)
        if typ == 0x0200:
            old = buf[o + 12:o + 268].decode("utf-16-le").split("\0")[0]
            if old == OLD_PKG:
                buf[o + 12:o + 268] = cfg["PACKAGE"].encode("utf-16-le").ljust(256, b"\0")
        o += size
    return bytes(replace_first_pool(buf, head, pool)), appname


# ---------------- иконки ----------------------------------------------------
def patch_icons(z, arsc, cfg, icon_dir, out):
    pool = Pool(arsc, u16(arsc, 2))
    have = {os.path.splitext(f)[0]: os.path.join(icon_dir, f) for f in os.listdir(icon_dir)
            if f.lower().endswith((".png", ".webp", ".jpg", ".jpeg"))} if os.path.isdir(icon_dir) else {}
    fallback = {"margelet_foreground": "foreground", "ic_launcher": "icon", "ic_launcher_round": "icon",
                "ic_launcher_sa": "icon"}
    done = 0
    for typ, key, _, vt, val, _ in arsc_entries(arsc):
        if vt != 3 or typ not in ("mipmap", "drawable"):
            continue
        path = pool.text[val]
        src = have.get(key) or have.get(fallback.get(key, ""))
        if src and path in z.namelist() and not path.endswith(".xml"):
            from PIL import Image
            with Image.open(io.BytesIO(z.read(path))) as orig:
                size, fmt = orig.size, orig.format
            b = io.BytesIO()
            Image.open(src).convert("RGBA").resize(size, Image.LANCZOS).save(b, fmt)
            out[path] = b.getvalue(); done += 1
        elif cfg["ICON_BG"] and key in ("margelet_background", "icon_background_sa") and path.endswith(".xml") and path in z.namelist():
            x = bytearray(out.get(path) or z.read(path))
            for _, attrs in xml_elements(x):
                for _, t, _, off in attrs:
                    if 0x1C <= t <= 0x1F:
                        struct.pack_into("<I", x, off, 0xFF000000 | int(cfg["ICON_BG"], 16))
            out[path] = bytes(x)
    if have and not done:
        warn("иконки из icon_out не подошли: нужны foreground.png и icon.png")
    print("  иконок заменено:", done)


# ---------------- DEX через baksmali/smali ----------------------------------
def dex_classes(d):
    s_off, t_off = u32(d, 0x3C), u32(d, 0x44)
    n, c_off = u32(d, 0x60), u32(d, 0x64)
    res = set()
    for i in range(n):
        t = u32(d, c_off + 32 * i)
        p = u32(d, s_off + 4 * u32(d, t_off + 4 * t))
        while d[p] & 0x80:
            p += 1
        p += 1
        res.add(d[p:d.index(b"\0", p)])
    return res


ESC = {"n": "\n", "t": "\t", "r": "\r", "b": "\b", "f": "\f", "'": "'", '"': '"', "\\": "\\"}


def unesc(s):
    return re.sub(r"\\(u[0-9a-fA-F]{4}|.)",
                  lambda m: chr(int(m[1][1:], 16)) if m[1][0] == "u" else ESC.get(m[1], m[1]), s)


def esc(s):
    out = []
    for ch in s:
        if ch in "\\\"'":
            out.append("\\" + ch)
        elif ch == "\n":
            out.append("\\n")
        elif 32 <= ord(ch) < 127:
            out.append(ch)
        else:
            raw = ch.encode("utf-16-be", "surrogatepass")
            out += ["\\u%04x" % int.from_bytes(raw[i:i + 2], "big") for i in range(0, len(raw), 2)]
    return "".join(out)


STR = re.compile(r'^(\s*(?:const-string(?:/jumbo)? [vp]\d+, |\.field .*:Ljava/lang/String; = ))"(.*)"$', re.M)


def patch_smali(path, text, cfg, hits):
    raw = "https://raw.githubusercontent.com/%s/bloczigram/main/" % cfg["GH_USER"]
    repo = "https://github.com/%s/bloczigram" % cfg["GH_USER"]
    exact = {OLD_GIT + "/raw/branch/main/": (raw, "version"), OLD_BADGES: (raw + "badges.json", "badges"),
             OLD_GIT: (repo, "source"), "git.narez.xyz/narezany/MargyGram": (repo[8:], "source_label")}
    base = os.path.basename(path)

    def sub(m):
        s = unesc(m[2])
        if s in exact:
            new, tag = exact[s]; hits.add(tag)
        elif base == "MargeletUpdate.smali" and s == "2.0":
            new = cfg["VERSION"]; hits.add("update_version")
        else:
            new = s.replace(OLD_PKG, cfg["PACKAGE"])
            if new != s:
                hits.add("package")
            if OLD_NAME in new:
                new = new.replace(OLD_NAME, cfg["APP_NAME"]); hits.add("name")
        return m[0] if new == s else '%s"%s"' % (m[1], esc(new))

    text = STR.sub(sub, text)

    if base == "BuildVars.smali" and cfg["API_ID"] and cfg["API_HASH"]:
        for field, kind, line, tag in (
                ("APP_ID:I", "sput", "const {r}, %d" % int(cfg["API_ID"]), "api_id"),
                ("APP_HASH:Ljava/lang/String;", "sput-object", 'const-string {r}, "%s"' % esc(cfg["API_HASH"]), "api_hash")):
            m = re.search(r"^(\s*)%s ([vp]\d+), \S+->%s$" % (kind, re.escape(field)), text, re.M)
            if m:       # значение кладётся прямо перед записью в поле
                text = text[:m.start()] + m[1] + line.format(r=m[2]) + "\n\n" + text[m.start():]
                hits.add(tag)

    if cfg["ACCENT"] and base == "Theme.smali":
        new = int("ff" + cfg["ACCENT"], 16) - (1 << 32)
        text, n = re.subn(r"(?<![\w-])-0xb547bf(?!\w)", "-0x%x" % -new, text)
        if n:
            hits.add("accent")
    if cfg["ACCENT"] and base == "MargyYou.smali":
        # Material You выключен по умолчанию, иначе обои перекрасят акцент
        a = text.find('"material_you"')
        m = a >= 0 and re.compile(r"invoke-interface \{\S+, \S+, ([vp]\d+)\}, Landroid/content/SharedPreferences;->getBoolean").search(text, a)
        if m:
            head = text[:m.start()]
            found = list(re.finditer(r"const/4 %s, 0x1\b" % m[1], head))
            if found:
                f = found[-1]
                text = head[:f.start()] + "const/4 %s, 0x0" % m[1] + head[f.end():] + text[m.start():]
                hits.add("material_you_off")

    if base == "MargeletGroup.smali":
        text, n1 = re.subn(r'const-string ([vp]\d+), "margy_underground"', r'const-string \1, ""', text)
        text, n2 = re.subn(
            r'(\.method public static resolve\(Lorg/telegram/margelet/MargeletGroup\$Peer;\)V\s*\.registers \d+).*?(\.end method)',
            r'\1\n    if-eqz p0, :done\n    const-wide/16 v0, 0x0\n    invoke-interface {p0, v0, v1}, Lorg/telegram/margelet/MargeletGroup$Peer;->onPeer(J)V\n    :done\n    return-void\n\2',
            text, flags=re.S
        )
        if n1 or n2:
            hits.add("no_underground")

    if base == "MargeletConfig.smali":
        for mname in ("bannersEnabled", "wallEnabled"):
            text, n = re.subn(
                r'(\.method public static %s\(\)Z\s*\.registers \d+).*?(\.end method)' % mname,
                r'\1\n    const/4 v0, 0x0\n    return v0\n\2',
                text, flags=re.S
            )
            if n:
                hits.add("disable_" + mname)

    if base == "MargeletProfileActivity.smali":
        def drop_item(m):
            block = m.group(0)
            if re.search(r'const/4 [vp]\d+, 0x[13456]\b', block):
                hits.add("hide_wall_banner_ui")
                return ""
            return block
        text = re.sub(
            r'invoke-static \{[^}]+\}, Lorg/telegram/ui/MargyRowCell\$Factory;->(?:of|check|withAction)\([^\n]+\n\s*move-result-object ([vp]\d+)\n\s*invoke-virtual \{p1, \1\}, Ljava/util/ArrayList;->add\(Ljava/lang/Object;\)Z',
            drop_item, text
        )

    return text


def java(main, *args):
    cp = os.environ.get("SMALI_CP") or os.path.join(os.path.dirname(os.path.abspath(__file__)), "tools", "smali", "*")
    heap = os.environ.get("JAVA_HEAP", "1536m")
    subprocess.run(["java", "-Xmx" + heap, "-cp", cp, main, *args], check=True)


def patch_dex(name, data, cfg, tmp, hits):
    version = int(data[4:7])
    api = {35: "23", 37: "25", 38: "26"}.get(version, "28")
    d = os.path.join(tmp, name[:-4])
    src, res = d + ".dex", d + ".out.dex"
    with open(src, "wb") as f:
        f.write(data)
    print("  %s: разбираю" % name, flush=True)
    java("org.jf.baksmali.Main", "d", "-a", api, "-j", "2", "-o", d, src)
    changed = False
    for root, _, files in os.walk(d):
        for fn in files:
            p = os.path.join(root, fn)
            with open(p, encoding="utf-8") as f:
                t = f.read()
            n = patch_smali(p, t, cfg, hits)
            if n != t:
                changed = True
                with open(p, "w", encoding="utf-8") as f:
                    f.write(n)
    if changed:
        print("  %s: собираю обратно" % name, flush=True)
        java("org.jf.smali.Main", "a", "-a", api, "-j", "2", "-o", res, d)
        with open(res, "rb") as f:
            data = f.read()
    shutil.rmtree(d)
    return data


def wanted(data, cfg):
    needles = [OLD_PKG, OLD_NAME, "git.narez.xyz/narezany/MargyGram", OLD_BADGES]
    if any(n.encode() in data for n in needles):
        return True
    classes = []
    if cfg["API_ID"]:
        classes.append(b"Lorg/telegram/messenger/BuildVars;")
    if cfg["ACCENT"]:
        classes += [b"Lorg/telegram/ui/ActionBar/Theme;", b"Lorg/telegram/margelet/MargyYou;", b"Lorg/telegram/margelet/MargeletGroup;", b"Lorg/telegram/margelet/MargeletConfig;", b"Lorg/telegram/ui/MargeletProfileActivity;"]
    return bool(classes) and not dex_classes(data).isdisjoint(classes)


def load_cfg(path):
    cfg = {}
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith("#"):
                k, _, v = line.partition("=")
                cfg[k.strip()] = v.strip()
    if not re.fullmatch(r"[A-Za-z0-9-]{1,39}", cfg.get("GH_USER", "")) or cfg["GH_USER"] == "CHANGE_ME":
        sys.exit("Впиши свой ник GitHub в GH_USER (config.env)")
    for k in ("ACCENT", "ICON_BG"):
        if cfg.get(k) and not re.fullmatch(r"[0-9a-fA-F]{6}", cfg[k]):
            sys.exit(k + ": нужно 6 hex-знаков, например E5393A")
    return cfg


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("input"); ap.add_argument("output")
    ap.add_argument("--config", default="config.env")
    ap.add_argument("--icons", default="icon_out")
    a = ap.parse_args()
    cfg = load_cfg(a.config)
    hits, out = set(), {}
    with zipfile.ZipFile(a.input) as z, tempfile.TemporaryDirectory(dir=os.path.dirname(os.path.abspath(a.output))) as tmp:
        names = z.namelist()
        print("[1/4] манифест и ресурсы")
        out["AndroidManifest.xml"] = patch_manifest(z.read("AndroidManifest.xml"), cfg)
        arsc = z.read("resources.arsc")
        out["resources.arsc"], appname = patch_arsc(arsc, cfg)
        if not appname:
            warn("в resources.arsc не найден ключ AppName")
        for n in names:
            if n.startswith("res/") and n.endswith(".xml"):
                d = z.read(n)
                p = patch_xml(d, cfg)
                if p != d:
                    out[n] = p
        print("[2/4] иконки")
        patch_icons(z, arsc, cfg, a.icons, out)
        print("[3/4] код (на телефоне это долго)")
        for n in names:
            if re.fullmatch(r"classes\d*\.dex", n):
                d = z.read(n)
                if wanted(d, cfg):
                    out[n] = patch_dex(n, d, cfg, tmp, hits)
        must = {"version", "badges", "name"}
        if must - hits:
            sys.exit("Не нашлись обязательные места в коде: %s. Это не тот APK или другая версия." % ", ".join(sorted(must - hits)))
        optional = {"source", "update_version"}
        if cfg["API_ID"]:
            optional |= {"api_id", "api_hash"}
        if cfg["ACCENT"]:
            optional |= {"accent", "material_you_off"}
        for m in sorted(optional - hits):
            warn("не применилось: " + m)
        print("[4/4] упаковка")
        with zipfile.ZipFile(a.output, "w") as w:
            for info in z.infolist():
                n = info.filename
                if re.fullmatch(r"META-INF/(MANIFEST\.MF|[^/]+\.(SF|RSA|DSA|EC))", n):
                    continue
                zi = zipfile.ZipInfo(n, info.date_time)
                zi.compress_type, zi.external_attr = info.compress_type, info.external_attr
                w.writestr(zi, out[n] if n in out else z.read(n))
    print("Готово:", a.output, "| применено:", ", ".join(sorted(hits)))


if __name__ == "__main__":
    main()
