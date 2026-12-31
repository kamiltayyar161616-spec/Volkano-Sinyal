"""Taşıma envanteri: sunucuda ne çalışıyor, ne kadar yer tutuyor. SADECE OKUR. Şifre/anahtar yazmaz (gizlenir)."""
import glob, json, os, re, subprocess
def sh(k, t=120):
    try: return subprocess.run(k, shell=True, capture_output=True, text=True, timeout=t).stdout.strip()
    except Exception as e: return f"okunamadı: {type(e).__name__}"
giz = lambda s: re.sub(r"(?i)((?:key|token|pass\w*|sifre|secret|auth|pwd)\w*\s*[=:]\s*)[^\s'\"]+", r"\1***", re.sub(r"(://[^:/\s]+:)[^@\s]+@", r"\1***@", re.sub(r"\b[A-Za-z0-9_\-]{28,}\b", "***", s)))
def b(ad, s): print(f"\n== {ad}\n{giz(s)[:3500]}")
b("MAKİNE", sh("uname -m; . /etc/os-release; echo $PRETTY_NAME; nproc; free -m | sed -n 2,3p; df -h / | tail -1; uptime -p"))
b("SÜRÜMLER", sh("python3 -V; node -v; pm2 -v 2>/dev/null | tail -1; nginx -v 2>&1; psql --version; docker --version; which chromium google-chrome chromium-browser ffmpeg xvfb-run"))
S = [os.path.basename(p) for p in glob.glob("/etc/systemd/system/*.service") if not os.path.islink(p)]
L = []
for s in sorted(S):
    t = open(f"/etc/systemd/system/{s}", errors="ignore").read(); g = lambda k: (re.search(rf"^{k}=(.*)$", t, re.M) or [None, ""])[1]
    L.append(f"{sh('systemctl is-active ' + s):9} {s[:-8]} | {g('WorkingDirectory')} | {g('ExecStart')[:90]}" + (" | ortam: " + ",".join(sorted(set(re.findall(r'Environment="?(\w+)=', t)))) if "Environment=" in t else ""))
print("\n== SERVİSLER", len(L)); print(giz("\n".join(L)))
try: b("PM2", "\n".join(f"{p['pm2_env']['status']} {p['name']} | {p['pm2_env'].get('pm_cwd')} | {os.path.basename(p['pm2_env'].get('pm_exec_path', ''))} | {p['monit']['memory'] // 2 ** 20} MB" for p in json.loads(sh("pm2 jlist"))))
except Exception as e: print("pm2 okunamadı", type(e).__name__)
b("CRON", sh("crontab -l | grep -v '^#' | cut -c1-170"))
b("ZAMANLAYICILAR", sh("ls /etc/systemd/system/*.timer | xargs -n1 basename"))
b("AÇIK KAPILAR", sh("ss -ltnp | awk 'NR>1{print $4,$6}' | cut -c1-90"))
b("KLASÖRLER", sh("du -xsh /root/* /opt/* /var/www/* /var/lib/postgresql 2>/dev/null | sort -rh | head -25", 300))
b("GİZLİ KLASÖRLER", sh("du -xsh /root/.[a-z]* 2>/dev/null | sort -rh | head -8", 300))
b("EN BÜYÜK VERİ DOSYALARI", sh("find /root /var/lib -xdev -type f -size +60M -printf '%s %p\\n' 2>/dev/null | sort -rn | head -22 | awk '{printf \"%d MB %s\\n\",$1/1048576,$2}'", 300))
b("POSTGRES", sh("sudo -u postgres psql -Atc \"select datname, pg_size_pretty(pg_database_size(datname)) from pg_database where not datistemplate\""))
b("PYTHON PAKETLERİ", sh("pip list --format=freeze 2>/dev/null | grep -iE 'flask|httpx|requests|curl|playwright|selenium|numpy|pandas|websocket|gunicorn|psycopg|lxml|bs4|beautifulsoup|signalr|aiohttp|cloudscraper' | tr '\\n' ' '"))
b("SADECE x86 OLABİLECEK PROGRAMLAR", sh("find /root /opt -xdev -type f \\( -name '*.so' -o -name '*.node' -o -perm -u+x \\) -size +200k 2>/dev/null | grep -v '/proc' | xargs -r file 2>/dev/null | grep -i 'x86-64' | cut -d: -f1 | sed -E 's#(.*/(node_modules|site-packages)/[^/]+).*#\\1#' | sort -u | head -30", 300))
print("\nBİTTİ")
