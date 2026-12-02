"""Small static pages (privacy, terms, 404) kept inside Python so a deploy can't miss them."""
SITE_URL = "https://gluco-lab.onrender.com"

_CSS = """
:root{--bg:#fffbf0;--fg:#241d0c;--mut:#5c5336;--card:#fff;--line:#e8dfc3;--gold:#F8B715}
@media (prefers-color-scheme:dark){:root{--bg:#18150f;--fg:#f6efd9;--mut:#c9bf9f;--card:#221e15;--line:#3a3322}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--fg);font:16px/1.65 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;
padding:max(20px,env(safe-area-inset-top)) max(18px,env(safe-area-inset-right)) 48px max(18px,env(safe-area-inset-left))}
main{max-width:720px;margin:0 auto}a{color:inherit;text-underline-offset:3px}
.back{display:inline-block;margin:6px 0 22px;font-weight:600}
h1{font-size:clamp(28px,6vw,38px);line-height:1.15;letter-spacing:-.02em;margin:0 0 6px;text-wrap:balance}
h2{font-size:19px;margin:30px 0 6px}p,li{color:var(--fg)}.mut{color:var(--mut)}li{margin:4px 0}
.note{background:var(--card);border:1px solid var(--line);border-left:5px solid var(--gold);border-radius:12px;padding:12px 16px;margin:20px 0}
.btn{display:inline-block;margin-top:18px;padding:12px 20px;border-radius:999px;background:var(--gold);color:#241d0c;font-weight:700;text-decoration:none}
.logo{width:56px;height:56px;border-radius:50%;background:var(--gold);display:grid;place-items:center;font-weight:800;color:#241d0c;margin-bottom:14px}
footer{margin-top:40px;color:var(--mut);font-size:14px}
"""


def _page(title, desc, body, path):
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<title>{title} | GLUCOLAB</title><meta name="description" content="{desc}">
<link rel="canonical" href="{SITE_URL}{path}">
<meta property="og:title" content="{title} | GLUCOLAB"><meta property="og:description" content="{desc}">
<meta property="og:image" content="{SITE_URL}/social-preview.jpg"><meta name="twitter:card" content="summary_large_image">
<style>{_CSS}</style></head><body><main>
<a class="back" href="/">&larr; Back to GLUCOLAB</a>
{body}
<footer>&copy; 2026 GLUCOLAB &middot; by Mahmoud Abiad &middot; <a href="/privacy">Privacy</a> &middot; <a href="/terms">Terms</a></footer>
</main></body></html>"""


PRIVACY = _page("Privacy", "How GLUCOLAB handles the glucose and pump files you upload: processed in memory, not stored, no accounts, no cookies, no tracking.", """
<h1>Privacy</h1><p class="mut">Last updated: December 2026</p>
<div class="note"><strong>Short version:</strong> your files are analysed while you wait and are not saved. There are no accounts, no cookies and no advertising or analytics trackers.</div>
<h2>What you upload</h2>
<p>When you press analyse, your glucose and pump files are sent to the GLUCOLAB server over an encrypted connection. They are read in memory, the results are sent back to your browser, and the files and results are not written to a database or to disk by the app.</p>
<h2>What stays on your device</h2>
<ul><li>Your theme choice (light or dark).</li><li>A "remember" setting and the colour given to each person's name, so the same name keeps the same colour.</li></ul>
<p>These live in your browser's local storage, never leave your device and can be cleared in your browser settings. GLUCOLAB sets no cookies.</p>
<h2>What the host may keep</h2>
<p>The site runs on Render. Like any web host it may keep routine technical logs (such as IP address, time and requested page) for security and operation. GLUCOLAB does not add file contents to those logs, and it does not use analytics or advertising services.</p>
<h2>Please use test or de-identified data</h2>
<p>GLUCOLAB is a student project. Prefer your own data or de-identified files, and do not upload other people's identifiable health records without their permission.</p>
<h2>Third-party links</h2>
<p>Download guides link to device makers' own websites. Their privacy rules apply there, not here.</p>
<h2>Contact</h2>
<p>Questions or deletion requests: contact Mahmoud Abiad through the project's GitHub page, <a href="https://github.com/MahmoudWhite/GLUCO_LAB" rel="noopener">github.com/MahmoudWhite/GLUCO_LAB</a>.</p>
<p class="mut">This page is a plain-language description of how the app works, not legal advice.</p>
""", "/privacy")

TERMS = _page("Terms of use", "Terms for using GLUCOLAB: an educational pattern-exploration tool that does not give medical advice or pump settings.", """
<h1>Terms of use</h1><p class="mut">Last updated: December 2026</p>
<div class="note"><strong>Not medical advice.</strong> GLUCOLAB is exploratory software. Nothing it shows is a diagnosis, a treatment recommendation or a pump setting.</div>
<h2>What GLUCOLAB is</h2>
<p>A student project (BIF 243) that draws patterns from glucose and pump files you provide, so you can discuss them with your care team.</p>
<h2>Medical use</h2>
<ul><li>Simulated U/h values are illustrations only. Do not program them into a pump or change any insulin dose because of this site.</li><li>Always talk to a qualified diabetes clinician before changing therapy.</li><li>In an emergency, contact your local emergency services.</li></ul>
<h2>Your data</h2>
<p>Only upload files you have the right to use. See the <a href="/privacy">Privacy</a> page for how files are handled.</p>
<h2>No warranty</h2>
<p>The service is provided as is, may be slow or offline (the free host sleeps when idle), and may contain errors. Imports depend on device file formats that manufacturers can change. To the extent the law allows, the author is not liable for loss or harm from using the site.</p>
<h2>Fair use</h2>
<p>Please do not try to overload, probe or abuse the service. Requests are rate limited.</p>
<h2>Changes</h2>
<p>These terms may be updated; the date above shows the latest version.</p>
<p class="mut">This page is a plain-language description, not legal advice.</p>
""", "/terms")

NOT_FOUND = _page("Page not found", "This GLUCOLAB page does not exist.", """
<div class="logo">-_-</div><h1>Page not found</h1>
<p class="mut">That page does not exist or has moved.</p><a class="btn" href="/">Go to GLUCOLAB</a>
""", "/404").replace('<meta name="description"', '<meta name="robots" content="noindex"><meta name="description"', 1)

ROBOTS = f"User-agent: *\nAllow: /\nDisallow: /api/\n\nSitemap: {SITE_URL}/sitemap.xml\n"

_URLS = ["/", "/how-to/libre", "/how-to/pump", "/history", "/privacy", "/terms"]
SITEMAP = ('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
           + "".join(f"<url><loc>{SITE_URL}{u}</loc></url>\n" for u in _URLS) + "</urlset>\n")
