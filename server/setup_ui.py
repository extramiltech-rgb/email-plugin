"""Local web UI for configuring email accounts.

Served on 127.0.0.1 with a random port and a one-time token, so only this
machine (and only someone holding the URL) can use it. Passwords go from the
browser straight to accounts.json and never pass through Claude's chat.
Nothing here may print to stdout: stdout is the MCP channel.
"""
import json
import secrets
import threading
import os
import subprocess
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs

_server = None
_token = None


PAGE = r"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Email Setup</title>
<style>
:root{--bg:#f6f7f9;--card:#fff;--fg:#1d2330;--mut:#667085;--bd:#d8dce3;--ac:#2f5bd3;--ok:#137a3f;--bad:#b42318}
@media(prefers-color-scheme:dark){:root{--bg:#14171c;--card:#1d2128;--fg:#e8eaee;--mut:#9aa3b2;--bd:#323844;--ac:#7c9cff;--ok:#4cc27e;--bad:#ff7a6e}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--fg);font:15px/1.5 system-ui,sans-serif}
main{max-width:760px;margin:0 auto;padding:24px 16px}h1{font-size:22px;margin:0 0 4px}p.sub{color:var(--mut);margin:0 0 20px}
.card{background:var(--card);border:1px solid var(--bd);border-radius:10px;padding:18px;margin-bottom:18px}
h2{font-size:16px;margin:0 0 12px}label{display:block;font-size:13px;color:var(--mut);margin-bottom:4px}
input,select{width:100%;padding:8px 10px;border:1px solid var(--bd);border-radius:6px;background:var(--bg);color:var(--fg);font:inherit}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:12px}.row{margin-bottom:12px}
.server{display:grid;grid-template-columns:2fr 1fr 1fr;gap:8px}
button{padding:8px 14px;border-radius:6px;border:1px solid var(--bd);background:var(--card);color:var(--fg);font:inherit;cursor:pointer}
button.pri{background:var(--ac);border-color:var(--ac);color:#fff}button:disabled{opacity:.6}
table{width:100%;border-collapse:collapse}td,th{text-align:left;padding:8px 6px;border-top:1px solid var(--bd);font-size:14px;vertical-align:top}
th{color:var(--mut);font-weight:500;border-top:0}.acts button{padding:4px 8px;font-size:13px;margin:0 4px 4px 0}
#msg{margin-top:12px;white-space:pre-wrap;font-size:14px}.ok{color:var(--ok)}.bad{color:var(--bad)}.mut{color:var(--mut);font-size:13px}
.hide{display:none}
</style></head><body><main>
<h1>Email accounts</h1><p class="sub">Settings are saved on this computer in <code id="path"></code>. Passwords are stored encrypted and never go into the Claude chat. Each account keeps its sent log and saved mail in its own folder.</p>

<div class="card"><h2>Saved accounts</h2><div id="list" class="mut">Loading…</div></div>

<form class="card" id="f"><h2 id="ftitle">Add an account</h2>
<div class="grid">
 <div class="row"><label>Provider</label><select name="provider" id="provider">
  <option value="cpanel">cPanel / web hosting</option><option value="gmail">Gmail</option>
  <option value="outlook">Outlook / Microsoft 365</option><option value="custom">Other (enter servers)</option></select></div>
 <div class="row"><label>Account name (a short label)</label><input name="name" required placeholder="work" pattern="[A-Za-z0-9][A-Za-z0-9_.\-]*" title="Letters, digits, dot, dash or underscore"></div>
 <div class="row"><label>Email address</label><input name="email" id="email" type="email" required placeholder="you@yourdomain.com"></div>
 <div class="row"><label>Password <span id="pwhint"></span></label><input name="password" type="password" autocomplete="new-password"></div>
 <div class="row"><label>Display name (optional)</label><input name="display_name" placeholder="Jane Doe"></div>
 <div class="row"><label>Login username (blank = email address)</label><input name="username"></div>
</div>
<div class="row"><label>Outgoing mail server (SMTP): host, port, security</label><div class="server">
 <input name="smtp_host" id="smtp_host"><input name="smtp_port" id="smtp_port" type="number">
 <select name="smtp_security" id="smtp_security"><option>ssl</option><option>starttls</option><option>none</option></select></div></div>
<div class="row"><label>Incoming mail server (IMAP): host, port, security</label><div class="server">
 <input name="imap_host" id="imap_host"><input name="imap_port" id="imap_port" type="number">
 <select name="imap_security" id="imap_security"><option>ssl</option><option>starttls</option><option>none</option></select></div></div>
<p class="mut" id="hint"></p>
<div class="row"><label><input type="checkbox" name="make_default" style="width:auto"> Make this the default account</label></div>
<button class="pri" type="submit" id="save">Save and test</button> <button type="button" id="reset">Clear form</button>
<div id="msg"></div></form>
<p class="mut">You can close this tab when you're done. The page stops working when Claude Code exits.</p>
</main><script>
const T=new URLSearchParams(location.search).get("t"), $=id=>document.getElementById(id), f=$("f");
const api=(p,b)=>fetch(p+"?t="+T,{method:b?"POST":"GET",headers:{"Content-Type":"application/json"},body:b&&JSON.stringify(b)}).then(r=>r.json());
const P={cpanel:d=>["mail."+d,465,"ssl","mail."+d,993,"ssl"],gmail:()=>["smtp.gmail.com",465,"ssl","imap.gmail.com",993,"ssl"],
 outlook:()=>["smtp.office365.com",587,"starttls","outlook.office365.com",993,"ssl"]};
const H={cpanel:"cPanel: use the full email address and mailbox password. If the connection test reports a certificate error, use the server hostname shown in cPanel → Email Accounts → Connect Devices.",
 gmail:"Gmail: you need an App Password (Google Account → Security → App passwords). Your normal password won't work.",
 outlook:"Microsoft 365 often blocks password login (basic auth). An app password may work if your admin allows it.",custom:"Enter the server details from your email provider."};
let editing=false;
function preset(){const p=$("provider").value,d=($("email").value.split("@")[1]||"yourdomain.com");$("hint").textContent=H[p];
 if(P[p]){const v=P[p](d);["smtp_host","smtp_port","smtp_security","imap_host","imap_port","imap_security"].forEach((k,i)=>$(k).value=v[i]);}}
$("provider").onchange=preset;$("email").oninput=()=>{if($("provider").value=="cpanel")preset()};
function esc(s){return String(s??"").replace(/[&<>"]/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]))}
async function load(){const d=await api("/api/accounts");$("path").textContent=d.file;
 if(!d.accounts.length){$("list").textContent="None yet. Add one below.";return}
 $("list").innerHTML="<table><tr><th>Name</th><th>Email</th><th>Servers</th><th></th></tr>"+d.accounts.map(a=>
 `<tr><td>${esc(a.name)}${a.default?' <span class="mut">(default)</span>':''}</td><td>${esc(a.email)}</td>
 <td class="mut">SMTP ${esc(a.smtp_host)}:${a.smtp_port}<br>IMAP ${esc(a.imap_host)}:${a.imap_port}<br>Folder: mailboxes/${esc(a.name)}</td>
 <td class="acts"><button data-a="edit" data-n="${esc(a.name)}">Edit</button><button data-a="test" data-n="${esc(a.name)}">Test</button>
 ${a.default?'':`<button data-a="default" data-n="${esc(a.name)}">Make default</button>`}<button data-a="delete" data-n="${esc(a.name)}">Delete</button></td></tr>`).join("")+"</table>";
 $("list").querySelectorAll("button").forEach(b=>b.onclick=()=>act(b.dataset.a,b.dataset.n,d.accounts.find(x=>x.name==b.dataset.n)));}
function show(r){const m=$("msg");if(r.error){m.className="bad";m.textContent=r.error;return}
 const t=r.test||{};const ok=t.smtp=="OK"&&t.imap=="OK";m.className=ok?"ok":"bad";
 m.textContent=(r.saved?"Saved. ":"")+"Sending (SMTP): "+t.smtp+"\nReading (IMAP): "+t.imap+(ok?"\nAll set. Go back to Claude and ask it to send or check email.":"")}
async function act(a,n,acc){
 if(a=="delete"&&!confirm("Delete account "+n+"?\n\nThis also permanently deletes its folder (mailboxes/"+n+"): sent log, saved emails, attachments and drafts."))return;
 if(a=="edit"){editing=true;$("ftitle").textContent="Edit "+n;for(const k in acc){const el=f.elements[k];if(el&&el.type!="checkbox")el.value=acc[k]??""}
  f.elements.password.value="";$("pwhint").textContent="(leave blank to keep the saved one)";f.elements.name.readOnly=true;$("hint").textContent=H[acc.provider]||"";f.scrollIntoView();return}
 if(a=="test"){$("msg").className="mut";$("msg").textContent="Testing "+n+"…";f.scrollIntoView();show({test:await api("/api/test",{account:n})});return}
 await api("/api/"+a,{name:n});load();}
f.onsubmit=async e=>{e.preventDefault();const b=Object.fromEntries(new FormData(f));b.make_default=f.elements.make_default.checked;
 if(!editing&&!b.password){show({error:"Please enter the password."});return}
 $("save").disabled=true;$("msg").className="mut";$("msg").textContent="Saving and testing the connection…";
 try{show(await api("/api/save",b))}catch(x){show({error:String(x)})}$("save").disabled=false;load();};
$("reset").onclick=()=>{f.reset();editing=false;f.elements.name.readOnly=false;$("ftitle").textContent="Add an account";$("pwhint").textContent="";$("msg").textContent="";preset()};
preset();load();
</script></body></html>"""


def _make_handler(core):
    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):  # keep stdout clean for MCP
            pass

        def _ok(self):
            qs = parse_qs(urlparse(self.path).query)
            host = (self.headers.get("Host") or "").split(":")[0]
            return qs.get("t", [""])[0] == _token and host in ("127.0.0.1", "localhost")

        def _send(self, code, body, ctype="application/json"):
            data = body.encode() if isinstance(body, str) else json.dumps(body).encode()
            self.send_response(code)
            self.send_header("Content-Type", ctype + "; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):
            if not self._ok():
                return self._send(403, {"error": "Invalid or expired link. Ask Claude to open the setup page again."})
            path = urlparse(self.path).path
            if path == "/":
                return self._send(200, PAGE, "text/html")
            if path == "/api/accounts":
                data = core.load_accounts()
                rows = []
                for n, a in data["accounts"].items():
                    r = {k: v for k, v in a.items() if k not in ("password", "password_enc")}
                    r.update(name=n, default=n == data.get("default"))
                    rows.append(r)
                return self._send(200, {"file": str(core.HOME), "accounts": rows})
            self._send(404, {"error": "not found"})

        def do_POST(self):
            if not self._ok() or self.headers.get("Content-Type", "").split(";")[0] != "application/json":
                return self._send(403, {"error": "forbidden"})
            try:
                body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
                path = urlparse(self.path).path
                if path == "/api/save":
                    for k in ("smtp_port", "imap_port"):
                        if body.get(k) not in (None, ""):
                            body[k] = int(body[k])
                    saved = core.t_configure(body)
                    return self._send(200, {**saved, "test": core.t_test({"account": body["name"]})})
                if path == "/api/test":
                    return self._send(200, core.t_test({"account": body["account"]}))
                if path == "/api/delete":
                    return self._send(200, core.t_remove({"name": body["name"]}))
                if path == "/api/default":
                    data = core.load_accounts()
                    if body["name"] in data["accounts"]:
                        data["default"] = body["name"]
                        core.save_accounts(data)
                    return self._send(200, {"default": data["default"]})
                self._send(404, {"error": "not found"})
            except Exception as e:
                self._send(400, {"error": f"{type(e).__name__}: {e}"})
    return H


def _open_browser(url):
    """Open the default browser without letting it write to our stdout."""
    try:
        if sys.platform == "win32":
            os.startfile(url)
            return True
        cmd = ["open", url] if sys.platform == "darwin" else ["xdg-open", url]
        subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                         stderr=subprocess.DEVNULL, start_new_session=True)
        return True
    except Exception:
        return False


def open_ui(core, open_browser=True):
    """Start (once) the setup server and return its URL."""
    global _server, _token
    if _server is None:
        _token = secrets.token_urlsafe(16)
        _server = ThreadingHTTPServer(("127.0.0.1", 0), _make_handler(core))
        threading.Thread(target=_server.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{_server.server_address[1]}/?t={_token}"
    opened = False
    if open_browser:
        opened = _open_browser(url)
    return url, opened
