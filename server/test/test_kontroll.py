#!/usr/bin/env python3
"""
kontroll.py testid võltsandmetega (ei vaja serverit, nginxi ega sudo-t).

Käivitamine (Linux või WSL, vaja python3 ja ssh-keygen):
    python3 -m unittest discover -s server/test -v

Ehitab ajutise kausta, kus on õpilaste /var/www ja kodukaustad, passwd-fail,
SSH-logi ja GitHub Actionsi IP-vahemikud, ning kontrollib CSV tulemust.
"""
import csv
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

SIIN = os.path.dirname(os.path.abspath(__file__))
KONTROLL = os.path.join(SIIN, "..", "kontroll.py")
DEMOLEHT = os.path.join(SIIN, "..", "..", "naide", "demoleht")
def loe(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


ACTIONS_IP = "4.148.0.10"        # kuulub testis Actionsi vahemikku 4.148.0.0/16
KOOLI_IP = "193.40.160.10"


@unittest.skipUnless(shutil.which("ssh-keygen") and os.name == "posix", "vaja Linuxit/WSL-i ja ssh-keygen'i")
class KontrollTest(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="kontroll-test-")
        t = cls.tmp
        www, home, out = (os.path.join(t, x) for x in ("www", "home", "out"))
        os.makedirs(out)

        opilased = {
            # kasutaja: (uid, nimi)
            "mari": (1001, "Mari Maasikas"),   # deploy-võtmega, kõik kohustuslik tehtud
            "jaan": (1002, "Jaan Tamm"),     # Actionsi IP-lt, nimi jaluses puudu
            "liis": (1003, "Liis Kask"),     # ainult käsitsi SSH, leht algne
            "peeter": (1004, "Peeter Puu"),  # deploy töötab, demo puudu
        }
        with open(os.path.join(t, "passwd"), "w") as f:
            f.write("root:x:0:0:root:/root:/bin/bash\n")
            for u, (uid, nimi) in opilased.items():
                f.write(f"{u}:x:{uid}:{uid}:{nimi}:{home}/{u}:/bin/bash\n")
                os.makedirs(os.path.join(www, u))
                os.makedirs(os.path.join(home, u, ".ssh"))
            f.write(f"ilmawww:x:1005:1005:Ilma Kaustata:{home}/ilmawww:/bin/bash\n")

        def kirjuta(path, sisu):
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w", encoding="utf-8") as f:
                f.write(sisu)

        kirjuta(f"{www}/liis/index.html", "<h1>Liis – ootab deploy'd</h1>")
        kirjuta(f"{www}/peeter/index.html", "<h1>Peeter</h1>")
        kirjuta(f"{www}/peeter/teine.html", "<p>alamleht</p>")
        for u, nimi in (("mari", "Mari"), ("jaan", None)):
            kirjuta(f"{www}/{u}/index.html", '<a href="demo/">Kohvik Kase leht</a>')
            for fn in os.listdir(DEMOLEHT):
                src = os.path.join(DEMOLEHT, fn)
                if os.path.isfile(src):
                    sisu = loe(src)
                    if nimi:
                        sisu = sisu.replace("SINU NIMI", nimi)
                    kirjuta(f"{www}/{u}/demo/{fn}", sisu)

        # Mari deploy-võti (kommentaariga), Jaan ja Peeter ainult GitHubi võti (kommentaarita)
        votmefail = os.path.join(t, "deploy")
        subprocess.run(["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-C", "github-deploy",
                        "-f", votmefail], check=True)
        avalik = loe(votmefail + ".pub").strip()
        fp = subprocess.run(["ssh-keygen", "-lf", votmefail + ".pub"], capture_output=True,
                            text=True, check=True).stdout.split()[1]
        kirjuta(f"{home}/mari/.ssh/authorized_keys", avalik + "\n")
        kirjuta(f"{home}/jaan/.ssh/authorized_keys", "ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIGphYW4=\n")

        logi = [
            f"2026-12-03T14:17:22+0200 kursus-tva4 sshd-session[11]: Accepted publickey for mari from {KOOLI_IP} port 5 ssh2: ED25519 {fp}",
            f"2026-12-03T15:00:00+0200 kursus-tva4 sshd-session[12]: Accepted publickey for jaan from {ACTIONS_IP} port 5 ssh2: ED25519 SHA256:jaan",
            f"2026-12-03T15:05:00+0200 kursus-tva4 sshd-session[13]: Accepted publickey for liis from {KOOLI_IP} port 5 ssh2: ED25519 SHA256:liis",
            f"2026-12-04T09:00:00+0200 kursus-tva4 sshd-session[14]: Accepted publickey for peeter from {ACTIONS_IP} port 5 ssh2: ED25519 SHA256:peeter",
            f"2026-12-04T10:00:00+0200 kursus-tva4 sshd-session[15]: Accepted publickey for peeter from {ACTIONS_IP} port 5 ssh2: ED25519 SHA256:peeter",
            "2026-12-04T10:01:00+0200 kursus-tva4 sshd-session[16]: Failed publickey for mari from 1.2.3.4 port 5 ssh2",
        ]
        kirjuta(os.path.join(t, "sshlog"), "\n".join(logi) + "\n")
        kirjuta(os.path.join(t, "meta.json"), json.dumps({"actions": ["4.148.0.0/16", "2a01:111:f403::/48"]}))
        kirjuta(os.path.join(t, "domeen"), "193.40.160.3.sslip.io\n")

        env = dict(os.environ, KONTROLL_PASSWD=f"{t}/passwd", KONTROLL_WWW=www, KONTROLL_VALJUND=out,
                   KONTROLL_LOGI=f"{t}/sshlog", KONTROLL_META=f"{t}/meta.json",
                   KONTROLL_DOMEEN_FAIL=f"{t}/domeen", KONTROLL_HTTP="0")
        cls.proc = subprocess.run([sys.executable, KONTROLL], env=env, capture_output=True, text=True)
        cls.out = out
        with open(os.path.join(out, "koond", "kontroll.csv"), encoding="utf-8-sig") as f:
            cls.rid = {r["kasutaja"]: r for r in csv.DictReader(f, delimiter=";")}

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def test_kaivitus_onnestub(self):
        self.assertEqual(self.proc.returncode, 0, self.proc.stderr)
        self.assertIn("A: 2", self.proc.stdout)

    def test_ainult_www_kaustaga_kasutajad(self):
        self.assertEqual(sorted(self.rid), ["jaan", "liis", "mari", "peeter"])

    def test_deploy_votmega(self):
        r = self.rid["mari"]
        self.assertEqual((r["cd"], r["deploysid"], r["ettepanek"], r["puudu"]), ("1", "1", "A", ""))

    def test_actionsi_ip_ilma_deploy_votmeta(self):
        r = self.rid["jaan"]
        self.assertEqual((r["cd"], r["ettepanek"], r["nimi_ok"]), ("1", "A", "0"))
        self.assertIn("nimi jaluses", r["puudu"])

    def test_kasitsi_ssh_ei_ole_deploy(self):
        r = self.rid["liis"]
        self.assertEqual((r["ssh"], r["cd"], r["ssh_kasitsi"], r["leht"], r["ettepanek"]),
                         ("1", "0", "1", "0", "MA"))

    def test_demo_puudu(self):
        r = self.rid["peeter"]
        self.assertEqual((r["leht"], r["alam"], r["cd"], r["deploysid"], r["demo"]), ("1", "1", "1", "2", "0"))
        self.assertEqual(r["viimane_deploy"], "2026-12-04 10:00")
        self.assertEqual(r["puudu"], "Kohvik Kase leht")

    def test_lehed_tekivad(self):
        for u in self.rid:
            leht = loe(os.path.join(self.out, "opilased", f"{u}.html"))
            self.assertIn("<h1>", leht)
        liis = loe(os.path.join(self.out, "opilased", "liis.html"))
        self.assertIn("puudu 3 sammu", liis)
        koond = loe(os.path.join(self.out, "koond", "index.html"))
        self.assertIn("kohustuslik osa valmis 2", koond)


if __name__ == "__main__":
    unittest.main()
