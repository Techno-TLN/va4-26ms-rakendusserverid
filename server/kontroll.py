#!/usr/bin/env python3
"""
K-TVA4-26MS kursuseserveri automaatne kontroll.

Käivitub systemd timeriga iga 5 minuti järel (vt paigalda-kontroll.sh) ja teeb:
  * igale õpilasele lehe  http(s)://<kasutaja>.<domeen>/kontroll
  * õpetajale koondlehe   http(s)://<domeen>/koond/   (kooli võrk + parool)
  * CSV                    /var/lib/kursus/kontroll/koond/kontroll.csv

Käsitsi:  sudo kursus-kontroll          (teeb sama ja prindib tabeli)
          sudo kursus-kontroll --vaikne (ainult failid, timer kasutab seda)

Automaatse deploy tuvastus: õpilase kasutajaga on serverisse sisse logitud
GitHub Actionsi IP-lt (vahemikud: https://api.github.com/meta, "actions")
või kommentaariga deploy-võtmega. Skript ainult loeb, õpilaste faile ei muuda.
Ainult Pythoni standardteek.
"""
import csv
import datetime as dt
import html
import ipaddress
import json
import os
import pwd
import re
import subprocess
import sys
import tempfile
import urllib.request

# --- Seaded -----------------------------------------------------------------
ALATES = os.environ.get("KONTROLL_ALATES", "2026-10-01")
KOOLI_VORK = ipaddress.ip_network(os.environ.get("KONTROLL_KOOLI_VORK", "193.40.160.0/26"))
REPO = "https://github.com/Techno-TLN/va4-26ms-rakendusserverid/blob/main"
VALJUND = os.environ.get("KONTROLL_VALJUND", "/var/lib/kursus/kontroll")
WWW = os.environ.get("KONTROLL_WWW", "/var/www")
DOMEENI_FAIL = os.environ.get("KONTROLL_DOMEEN_FAIL", "/etc/kursus-domeen")
META_VAHEMALU = os.environ.get("KONTROLL_META", "/var/lib/kursus/github-meta.json")
LOGI_FAIL = os.environ.get("KONTROLL_LOGI")          # testimiseks: journalctl väljundi asemel fail
HTTP_VALJAS = os.environ.get("KONTROLL_HTTP") == "0"  # testimiseks: HTTP-kontrollid välja
TZ = dt.timezone(dt.timedelta(hours=2))               # Europe/Tallinn talvel; ainult kuvamiseks

ACCEPTED = re.compile(
    r"^(\S+)\s+\S+\s+\S+:\s+Accepted publickey for (\S+) from (\S+) port \d+ \S+: \S+ (\S+)")


# --- Abifunktsioonid --------------------------------------------------------
def loe(path, vaikimisi=""):
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            return f.read()
    except OSError:
        return vaikimisi


def kirjuta(path, sisu):
    """Kirjutab faili aatomiliselt (õpilane ei näe kunagi poolikut lehte)."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(path))
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(sisu)
    os.chmod(tmp, 0o644)
    os.replace(tmp, path)


def http_get(url, host=None, timeout=3):
    if HTTP_VALJAS:
        return None, ""
    req = urllib.request.Request(url, headers={"User-Agent": "kursus-kontroll"})
    if host:
        req.add_header("Host", host)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read(200_000).decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, ""
    except Exception:
        return None, ""


def github_actions_vorgud():
    """GitHub Actionsi IP-vahemikud, vahemälus kuni 1 päev."""
    andmed = None
    try:
        vanus = dt.datetime.now().timestamp() - os.path.getmtime(META_VAHEMALU)
    except OSError:
        vanus = None
    if vanus is None or vanus > 86400:
        try:
            req = urllib.request.Request("https://api.github.com/meta",
                                         headers={"User-Agent": "kursus-kontroll"})
            with urllib.request.urlopen(req, timeout=10) as r:
                andmed = json.loads(r.read().decode())
            kirjuta(META_VAHEMALU, json.dumps({"actions": andmed.get("actions", [])}))
        except Exception:
            andmed = None
    if andmed is None:
        try:
            andmed = json.loads(loe(META_VAHEMALU, "{}"))
        except ValueError:
            andmed = {}
    vorgud = []
    for c in andmed.get("actions", []):
        try:
            vorgud.append(ipaddress.ip_network(c, strict=False))
        except ValueError:
            pass
    return vorgud


def ssh_logid():
    """[(aeg, kasutaja, ip, sõrmejälg)] alates ALATES."""
    if LOGI_FAIL:
        tekst = loe(LOGI_FAIL)
    else:
        try:
            tekst = subprocess.run(
                ["journalctl", "--since", ALATES, "-t", "sshd", "-t", "sshd-session",
                 "-o", "short-iso", "--no-pager", "-q"],
                capture_output=True, text=True, timeout=120).stdout
        except Exception:
            tekst = ""
    tulemus = []
    for rida in tekst.splitlines():
        m = ACCEPTED.match(rida)
        if m:
            tulemus.append(m.groups())
    return tulemus


def deploy_votmed(kodu):
    """Kommentaariga võtmete sõrmejäljed (GitHubist võetud võtmetel kommentaari pole)."""
    fps = set()
    for rida in loe(os.path.join(kodu, ".ssh/authorized_keys")).splitlines():
        osad = rida.split()
        if len(osad) < 3 or rida.startswith("#"):
            continue
        try:
            r = subprocess.run(["ssh-keygen", "-lf", "/dev/stdin"], input=rida + "\n",
                               capture_output=True, text=True, timeout=5)
            fp = r.stdout.split()[1] if r.returncode == 0 else None
        except Exception:
            fp = None
        if fp:
            fps.add(fp)
    return fps


def failid(juur, valja=None):
    for d, alamkaustad, nimed in os.walk(juur):
        if valja and os.path.abspath(d).startswith(os.path.abspath(valja)):
            alamkaustad[:] = []
            continue
        for n in nimed:
            yield os.path.join(d, n)


def aeg_txt(ts):
    if not ts:
        return "–"
    return dt.datetime.fromtimestamp(ts, TZ).strftime("%d.%m %H:%M")


# --- Ühe õpilase kontroll ---------------------------------------------------
def kontrolli(u, nimi, kodu, uid, domeen, logid, actions):
    www = os.path.join(WWW, u)
    demo = os.path.join(www, "demo")
    port = 2000 + uid
    r = {"kasutaja": u, "nimi": nimi, "port": port}

    minu = [l for l in logid if l[1] == u]
    fps = deploy_votmed(kodu)
    auto = []
    for aeg, _, ip, fp in minu:
        try:
            a = ipaddress.ip_address(ip.split("%")[0])
        except ValueError:
            a = None
        if fp in fps or (a and any(a in v for v in actions)):
            auto.append(aeg)
    r["ssh"] = len(minu) > 0
    r["ssh_kasitsi"] = len(minu) - len(auto)
    r["deploysid"] = len(auto)
    r["viimane_deploy"] = max(auto)[:16].replace("T", " ") if auto else ""
    r["cd"] = len(auto) > 0

    index = loe(os.path.join(www, "index.html"))
    r["leht"] = bool(index) and "ootab deploy'd" not in index
    pohifailid = list(failid(www, valja=demo))
    html_arv = sum(1 for f in pohifailid if f.lower().endswith(".html"))
    pilte = sum(1 for f in pohifailid if re.search(r"\.(png|jpe?g|gif|svg|webp)$", f, re.I))
    r["alam"] = html_arv >= 2 or pilte >= 1

    demo_html = [f for f in failid(demo) if f.endswith(".html")] if os.path.isdir(demo) else []
    r["demo"] = os.path.isfile(os.path.join(demo, "index.html"))
    r["nimi_ok"] = r["demo"] and not any("SINU NIMI" in loe(f) for f in demo_html)
    r["link"] = bool(re.search(r'href="(\./)?demo/?', index))

    unit = os.path.join(kodu, ".config/systemd/user/notes.service")
    wants = os.path.join(kodu, ".config/systemd/user/default.target.wants/notes.service")
    r["teenus"] = os.path.isfile(unit) and os.path.lexists(wants)
    st, body = http_get(f"http://127.0.0.1:{port}/api/health")
    r["api"] = st == 200 and '"ok"' in body
    r["sonum"] = False
    if r["api"]:
        st, body = http_get(f"http://127.0.0.1:{port}/api/notes")
        r["sonum"] = st == 200 and '"text"' in body
    st, body = http_get("http://127.0.0.1/app/", host=f"{u}.{domeen}")
    r["app"] = st == 200 and "kohvik" in body.lower()

    ajad = [os.path.getmtime(f) for f in failid(www) if os.path.isfile(f)]
    r["muudetud"] = aeg_txt(max(ajad)) if ajad else "–"

    puudu = []
    if not r["leht"]:
        puudu.append("leht serverisse")
    if not r["cd"]:
        puudu.append("automaatne deploy")
    if not r["demo"]:
        puudu.append("Kohvik Kase leht")
    r["valmis"] = not puudu
    r["ettepanek"] = "A" if r["valmis"] else "MA"
    if r["demo"] and not r["nimi_ok"]:
        puudu.append("(nimi jaluses)")
    if r["demo"] and not r["link"]:
        puudu.append("(link avalehelt)")
    r["puudu"] = ", ".join(puudu)
    return r


# --- Õpilase leht -----------------------------------------------------------
CSS = """
:root{--ok:#1a7f37;--viga:#b42318;--hall:#5b6470;--joon:#e3e6ea;--taust:#f6f7f9}
*{box-sizing:border-box}body{margin:0;font:16px/1.5 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;
color:#1d2329;background:var(--taust)}main{max-width:760px;margin:0 auto;padding:24px 16px 48px}
h1{font-size:1.5rem;margin:0 0 4px}.vaike{color:var(--hall);font-size:.9rem}
.kokku{margin:20px 0;padding:16px 18px;border-radius:10px;background:#fff;border:1px solid var(--joon)}
.kokku.ok{border-left:6px solid var(--ok)}.kokku.pole{border-left:6px solid var(--viga)}
h2{font-size:1.05rem;margin:28px 0 8px}ol{list-style:none;padding:0;margin:0}
li{background:#fff;border:1px solid var(--joon);border-radius:10px;padding:12px 14px;margin:8px 0;
display:grid;grid-template-columns:28px 1fr;gap:4px 10px}
.m{font-weight:700;font-size:1.1rem;line-height:1.4}.m.ok{color:var(--ok)}.m.viga{color:var(--viga)}
.m.info{color:var(--hall)}.t{font-weight:600}.j{grid-column:2;color:#3a424b;font-size:.95rem}
a{color:#0b5cad;overflow-wrap:anywhere}code{overflow-wrap:anywhere;background:#eef0f3;padding:1px 5px;border-radius:4px;font-size:.88em}
table{border-collapse:collapse;width:100%;background:#fff;font-size:.86rem}
th,td{border-bottom:1px solid var(--joon);padding:6px 8px;text-align:left;white-space:nowrap}
th{position:sticky;top:0;background:#fff;z-index:1}td.c{text-align:center}
.j1{color:var(--ok);font-weight:700}.j0{color:#c8ccd2}
"""


def leht_algus(pealkiri):
    return (f'<!DOCTYPE html><html lang="et"><head><meta charset="utf-8">'
            f'<meta name="viewport" content="width=device-width,initial-scale=1">'
            f'<meta http-equiv="refresh" content="300"><title>{html.escape(pealkiri)}</title>'
            f'<style>{CSS}</style></head><body><main>')


def samm(ok, pealkiri, juhis, info=False):
    if ok:
        klass, mark = "ok", "✓"
    elif info:
        klass, mark = "info", "○"
    else:
        klass, mark = "viga", "✗"
    j = "" if ok else f'<div class="j">{juhis}</div>'
    return f'<li><span class="m {klass}">{mark}</span><span class="t">{pealkiri}</span>{j}</li>'


def proto():
    return "https" if os.path.exists("/etc/letsencrypt/live/kursus/fullchain.pem") else "http"


def opilase_leht(r, domeen, kontrollitud):
    u = r["kasutaja"]
    aadress = f"{proto()}://{u}.{domeen}"
    e = html.escape
    t01, t02, t03, isets = (f'{REPO}/tunnid/01.md', f'{REPO}/tunnid/02.md',
                            f'{REPO}/tunnid/03.md', f'{REPO}/tunnid/iseseisev-too.md')
    kohustuslik = [
        samm(r["ssh"], "Oled SSH-ga serverisse sisse loginud",
             f'Logi sisse: <code>ssh {e(u)}@{e(domeen)}</code>. Kui tuleb <code>Permission denied (publickey)</code>, '
             f'kontrolli, et sinu võti on GitHubis (<code>https://github.com/&lt;kasutaja&gt;.keys</code>). '
             f'<a href="{t01}#harjutus-3--ssh-kursuseserverisse">01.md, harjutus 3</a>'),
        samm(r["leht"], f'Sinu leht on serveris: <a href="{aadress}">{e(aadress)}</a>',
             f'Praegu on seal ikka „ootab deploy\'d“. Pane oma <code>public/</code> kausta sisu serverisse kausta '
             f'<code>/var/www/{e(u)}/</code> (<code>index.html</code> peab olema otse seal). '
             f'<a href="{t01}#harjutus-4--käsitsi-deploy">01.md, harjutus 4</a>'),
        samm(r["cd"], "Leht jõuab serverisse automaatselt (GitHub Actions)"
             + (f' <span class="vaike">– viimati {e(r["viimane_deploy"])}, kokku {r["deploysid"]}×</span>' if r["cd"] else ""),
             'Serverisse pole veel kordagi GitHub Actionsist sisse logitud. Tee deploy-võti, Secrets ja '
             '<code>.github/workflows/deploy.yml</code>, siis tee muudatus PR-ina ja merge. '
             f'Kontroll: repo <b>Actions</b> vaates on <b>Deploy</b> roheline. <a href="{t02}">02.md, harjutused 1–3</a>'),
        samm(r["demo"], f'Kohvik Kase leht on serveris: <a href="{aadress}/demo/">{e(aadress)}/demo/</a>',
             f'Kopeeri <code>naide/demoleht/</code> <b>sisu</b> oma repo kausta <code>public/demo/</code> ja vii see '
             f'serverisse haru → PR → CI → merge kaudu. <a href="{isets}#1-tase-kohustuslik-2-h-näidisleht-serverisse">Iseseisev töö, 1. tase</a>'),
    ]
    taiendav = [
        samm(r["nimi_ok"], "Kohvik Kase lehe jaluses on sinu nimi",
             'Asenda tekst <code>SINU NIMI</code> oma nimega kõigis kolmes HTML-failis.' if r["demo"]
             else "Tuleb koos Kohvik Kase lehega.", info=not r["demo"]),
        samm(r["link"], "Avalehelt on link Kohvik Kase lehele",
             'Lisa faili <code>public/index.html</code>: <code>&lt;a href="demo/"&gt;Kohvik Kase leht&lt;/a&gt;</code>'),
        samm(r["alam"], "Lehel on alamleht või pilt (1. kodutöö)",
             f'Lisa lehele vähemalt üks alamleht ja pilt. <a href="{t01}#kodutöö">01.md, kodutöö</a>', info=True),
        samm(r["teenus"], "API teenus <code>notes</code> on serveris lubatud",
             f'Tee <code>~/.config/systemd/user/notes.service</code> ja <code>systemctl --user enable --now notes</code>. '
             f'Sinu port on <b>{r["port"]}</b>. <a href="{t03}#harjutus-2--serveris-teenusena">03.md, harjutus 2</a>', info=True),
        samm(r["api"], f'API vastab: <a href="{aadress}/api/health">{e(aadress)}/api/health</a>',
             'Rakendus ei vasta. Serveris: <code>systemctl --user status notes</code> ja '
             '<code>journalctl --user -u notes -n 30</code>.' if r["teenus"]
             else "Lisaülesanne (variant A ja B vajavad seda).", info=not r["teenus"]),
        samm(r["sonum"], "Kontaktivorm on salvestanud vähemalt ühe sõnumi (variant A)",
             f'Ava <code>{e(aadress)}/demo/kontakt.html</code> ja saada vorm.', info=True),
        samm(r["app"], f'Leht töötab Node.js rakendusena: <a href="{aadress}/app/">{e(aadress)}/app/</a> (variant B)',
             f'<a href="{isets}#variant-b-34-tase-2-h-leht-nodejs-rakendusena">Iseseisev töö, variant B</a>', info=True),
    ]
    if r["valmis"]:
        kokku = '<div class="kokku ok"><b>Kohustuslik osa on tehtud.</b> Lisaülesanded on allpool.</div>'
    else:
        n = sum(1 for k in ("leht", "cd", "demo") if not r[k])
        kokku = (f'<div class="kokku pole"><b>Kohustuslikust osast on puudu {n} '
                 f'{"samm" if n == 1 else "sammu"}.</b> Tee need järjest ülevalt alla. '
                 f'Kui oled sammu teinud, oota kuni 5 minutit ja värskenda lehte.</div>')
    return (leht_algus(f"Kontroll – {r['nimi']}")
            + f'<h1>{e(r["nimi"])}</h1><div class="vaike">K-TVA4-26MS · Rakendusserverid · '
              f'kasutaja <code>{e(u)}</code> · kontrollitud {kontrollitud} (uueneb iga 5 min)</div>'
            + kokku + '<h2>Kohustuslik</h2><ol>' + "".join(kohustuslik) + '</ol>'
            + '<h2>Lisaks</h2><ol>' + "".join(taiendav) + '</ol>'
            + f'<p class="vaike">Juhendid: <a href="{REPO.replace("/blob/main", "")}">kursuse repo</a>. '
              'See leht näitab, mida server näeb – GitHubi poolt ta ei kontrolli.</p></main></body></html>')


# --- Koondleht --------------------------------------------------------------
VEERUD = [("ssh", "SSH"), ("leht", "Leht"), ("alam", "Alam"), ("cd", "CD"), ("demo", "Demo"),
          ("nimi_ok", "Nimi"), ("link", "Link"), ("teenus", "Teenus"), ("api", "API"),
          ("sonum", "Sõnum"), ("app", "App")]


def koondleht(tulemused, domeen, kontrollitud):
    e = html.escape
    a = sum(1 for r in tulemused if r["valmis"])
    read = []
    for r in tulemused:
        u = r["kasutaja"]
        lahtrid = "".join(f'<td class="c {"j1" if r[k] else "j0"}">{"✓" if r[k] else "·"}</td>' for k, _ in VEERUD)
        read.append(
            f'<tr><td><a href="{proto()}://{u}.{domeen}/kontroll">{e(r["nimi"])}</a></td>'
            f'<td><a href="{proto()}://{u}.{domeen}/">{e(u)}</a></td>{lahtrid}'
            f'<td class="c">{r["deploysid"]}</td><td>{e(r["viimane_deploy"] or "–")}</td>'
            f'<td>{e(r["muudetud"])}</td><td class="c"><b>{r["ettepanek"]}</b></td>'
            f'<td style="white-space:normal">{e(r["puudu"])}</td></tr>')
    pais = "".join(f"<th>{n}</th>" for _, n in VEERUD)
    return (leht_algus("K-TVA4-26MS koond").replace('<main>', '<main style="max-width:1400px">')
            + f'<h1>K-TVA4-26MS · koond</h1><div class="vaike">Kontrollitud {kontrollitud} · '
              f'kasutajaid serveris {len(tulemused)} · kohustuslik osa valmis {a} · '
              f'<a href="kontroll.csv">CSV</a></div>'
            + '<p class="vaike">A = leht serveris + automaatne deploy (GitHub Actionsi IP või deploy-võti) '
              '+ Kohvik Kase leht /demo/. Tahvli õppijad, kellel serveris kasutajat pole, siin ei kajastu.</p>'
            + f'<div style="overflow:auto;max-height:80vh"><table><thead><tr><th>Nimi</th><th>Kasutaja</th>{pais}'
              '<th>Deploy</th><th>Viimane deploy</th><th>Muudetud</th><th>Hinne</th><th>Puudu</th></tr></thead><tbody>'
            + "".join(read) + '</tbody></table></div></main></body></html>')


# --- Põhiosa ----------------------------------------------------------------
def opilased():
    kasutajad = pwd.getpwall()
    if os.environ.get("KONTROLL_PASSWD"):  # testimiseks
        kasutajad = [pwd.struct_passwd(l.split(":")[:7]) for l in loe(os.environ["KONTROLL_PASSWD"]).splitlines() if l]
        kasutajad = [p._replace(pw_uid=int(p.pw_uid)) if hasattr(p, "_replace") else
                     pwd.struct_passwd((p[0], p[1], int(p[2]), int(p[3]), p[4], p[5], p[6])) for p in kasutajad]
    for p in sorted(kasutajad, key=lambda p: p.pw_gecos.lower()):
        if 1001 <= p.pw_uid < 60000 and os.path.isdir(os.path.join(WWW, p.pw_name)):
            yield p.pw_name, (p.pw_gecos.split(",")[0] or p.pw_name), p.pw_dir, p.pw_uid


def main():
    vaikne = "--vaikne" in sys.argv
    domeen = loe(DOMEENI_FAIL, "193.40.160.3.sslip.io").strip()
    logid = ssh_logid()
    actions = github_actions_vorgud()
    kontrollitud = dt.datetime.now(TZ).strftime("%d.%m.%Y %H:%M")

    tulemused = [kontrolli(u, n, k, uid, domeen, logid, actions) for u, n, k, uid in opilased()]

    for r in tulemused:
        kirjuta(os.path.join(VALJUND, "opilased", f'{r["kasutaja"]}.html'),
                opilase_leht(r, domeen, kontrollitud))
    kirjuta(os.path.join(VALJUND, "koond", "index.html"), koondleht(tulemused, domeen, kontrollitud))

    veerud = ["kasutaja", "nimi", "port"] + [k for k, _ in VEERUD] + \
             ["deploysid", "ssh_kasitsi", "viimane_deploy", "muudetud", "ettepanek", "puudu"]
    fd, tmp = tempfile.mkstemp(dir=os.path.join(VALJUND, "koond"))
    with os.fdopen(fd, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=veerud, delimiter=";", extrasaction="ignore")
        w.writeheader()
        for r in tulemused:
            w.writerow({k: (int(v) if isinstance(v, bool) else v) for k, v in r.items()})
    os.chmod(tmp, 0o644)
    os.replace(tmp, os.path.join(VALJUND, "koond", "kontroll.csv"))

    if not vaikne:
        print(f"{'KASUTAJA':<15}{'NIMI':<26}" + "".join(f"{n:>7}" for _, n in VEERUD)
              + f"{'DEPL':>6}  HNE PUUDU")
        for r in tulemused:
            print(f"{r['kasutaja']:<15}{r['nimi'][:25]:<26}"
                  + "".join(f"{int(r[k]):>7}" for k, _ in VEERUD)
                  + f"{r['deploysid']:>6}  {r['ettepanek']:<3} {r['puudu']}")
        print(f"\nA: {sum(r['valmis'] for r in tulemused)}  MA: {sum(not r['valmis'] for r in tulemused)}"
              f"  SSH-logi kirjeid: {len(logid)}  GitHub Actionsi võrke: {len(actions)}")
        print(f"Koond: {VALJUND}/koond/   CSV: {VALJUND}/koond/kontroll.csv")


if __name__ == "__main__":
    main()
