"""Summarize a decoded AndroidManifest.xml: permissions, exported components,
deep-link schemes, meta-data and security-relevant attributes.

Usage: python -I manifest_report.py <AndroidManifest.xml>
"""
import re
import sys
import xml.etree.ElementTree as ET

ANDROID = "{http://schemas.android.com/apk/res/android}"
path = sys.argv[1]
root = ET.parse(path).getroot()
out = []


def attr(el, name, default=None):
    return el.get(ANDROID + name, default)


def dump_meta_data(el, label):
    for m in el.findall("meta-data"):
        name = attr(m, "name")
        value = attr(m, "value") or attr(m, "resource")
        if value is None:
            value = "<resource>"
        value = str(value)
        if len(value) > 120:
            value = value[:117] + "..."
        out.append(f"    {label} {name} = {value!r}")


out.append("== package ==")
out.append(f"{root.get('package')} versionName={attr(root, 'versionName')} versionCode={attr(root, 'versionCode')}")
out.append(f"compileSdk={attr(root, 'compileSdkVersion')} minSdk={attr(root, 'minSdkVersion')} targetSdk={attr(root, 'targetSdkVersion')}")
for tag in ("uses-sdk",):
    for e in root.findall(tag):
        out.append(f"{tag}: min={attr(e, 'minSdkVersion')} target={attr(e, 'targetSdkVersion')}")

out.append("== application attributes ==")
app = root.find("application")
for k, v in sorted(app.attrib.items()):
    out.append(f"  {k.replace(ANDROID, 'android:')} = {v}")

out.append("== uses-permission (count: %d) ==" % len(root.findall("uses-permission")))
for p in root.findall("uses-permission"):
    n = p.get(ANDROID + "name")
    flags = []
    if attr(p, "maxSdkVersion"):
        flags.append(f"maxSdk={attr(p, 'maxSdkVersion')}")
    if p.get("{http://play.google.com}maxSdkVersion") is not None:
        flags.append("play:maxSdk")
    out.append(f"  {n} {' '.join(flags)}".rstrip())
out.append("== uses-permission-sdk-23 ==")
for p in root.findall("uses-permission-sdk-23"):
    out.append(f"  {p.get(ANDROID + 'name')}")

out.append("== custom permissions (permission / permission-group) ==")
for tag in ("permission", "permission-group"):
    for p in root.findall(tag):
        out.append(f"  [{tag}] {p.get(ANDROID + 'name')} protectionLevel={attr(p, 'protectionLevel')}")

kinds = ("activity", "activity-alias", "service", "receiver", "provider")
out.append("== exported components ==")
for kind in kinds:
    for el in app.findall(kind):
        exported = attr(el, "exported")
        has_filter = el.find("intent-filter") is not None
        if exported == "true" or (exported is None and has_filter):
            name = attr(el, "name")
            perm = attr(el, "permission")
            out.append(f"  [{kind}] {name} exported={exported} filters={has_filter} permission={perm!r}")

out.append("== components with intent filters (schemes / hosts) ==")
for kind in kinds:
    for el in app.findall(kind):
        name = attr(el, "name")
        exported = attr(el, "exported")
        for f in el.findall("intent-filter"):
            schemes = sorted({d.get(ANDROID + "scheme") for d in f.findall("data") if d.get(ANDROID + "scheme")})
            hosts = sorted({d.get(ANDROID + "host") for d in f.findall("data") if d.get(ANDROID + "host")})
            actions = [a.get(ANDROID + "name") for a in f.findall("action")]
            if not schemes and not hosts:
                continue
            out.append(f"  [{kind}] {name} exported={exported} schemes={schemes} hosts={hosts} actions={actions[:3]}")

out.append("== all intent-filter actions (unique) ==")
actions = {}
for kind in kinds:
    for el in app.findall(kind):
        for f in el.findall("intent-filter"):
            for a in f.findall("action"):
                an = a.get(ANDROID + "name")
                actions.setdefault(an, set()).add(attr(el, "name"))
for an, owners in sorted(actions.items()):
    if an.startswith("android.intent.action.") or an.startswith("com.android."):
        continue
    out.append(f"  {an} <- {len(owners)} component(s): {sorted(owners)[:2]}")

out.append("== providers ==")
for el in app.findall("provider"):
    out.append(f"  {attr(el, 'name')} authorities={attr(el, 'authorities')} exported={attr(el, 'exported')} grantUriPermissions={attr(el, 'grantUriPermissions')} read={attr(el, 'readPermission')!r} write={attr(el, 'writePermission')!r}")
    for m in el.findall("meta-data"):
        out.append(f"      child meta {attr(m, 'name')} = {attr(m, 'value')}")

out.append("== meta-data ==")
dump_meta_data(app, "app")
out.append("== meta-data (signing / keys of interest) ==")
for m in app.findall("meta-data"):
    name = (attr(m, "name") or "").lower()
    if re.search(r"key|secret|token|id|app_?key|client|appid|scheme|url", name):
        out.append(f"  {attr(m, 'name')} = {str(attr(m, 'value') or attr(m, 'resource'))[:200]}")

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
text = "\n".join(out) + "\n"
with open(sys.argv[1] + ".report.txt", "w", encoding="utf-8") as fh:
    fh.write(text)
print(text[:100000])
