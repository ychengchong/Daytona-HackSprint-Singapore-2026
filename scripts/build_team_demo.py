"""Bundle two real, separate sets of TrialRun recordings for a network-free presentation."""

import base64
import json
import sys
from pathlib import Path

root = Path(__file__).resolve().parents[1]
samples = Path(sys.argv[1]) if len(sys.argv) > 1 else root / "demos/samples"
if (samples / "samples").is_dir():
    samples = samples / "samples"
stories = {}
images = {}
for path in samples.glob("*/report.json"):
    r = json.loads(path.read_text(encoding="utf8"))
    if r["status"] not in ("KEPT", "BROKEN"):
        continue
    stories[r["key"] + ("-fixed" if r["fixed"] else "")] = r
    for snap in [r["moment"], *r["copies"]]:
        png = snap["png"]
        assert Path(png).name == png and png.endswith(".png")
        images[r["id"] + "/" + png] = (
            "data:image/png;base64," + base64.b64encode((path.parent / png).read_bytes()).decode()
        )
assert {"shop", "shop-fixed", "loop", "loop-fixed"} <= stories.keys()


def js(data):
    return json.dumps(data, ensure_ascii=True).replace("<", r"\u003c")


report = (root / "trialrun/promises/report.html").read_text(encoding="utf-8-sig")
report = report[: report.index("async function start(fixed)")]
report = report.replace("/runs/${r.id}/${m.png}", '${screens[r.id+"/"+m.png]}')
report = report.replace(
    'href="/runs/${r.id}/${c.png}" target="_blank"', 'href="#" data-receipt="${esc(c.png)}"'
)
report = report.replace(
    "<head>",
    "<head><style>#again{display:none!important}.quiet{cursor:pointer}#preview{border:0;border-radius:15px;padding:12px;max-width:95vw}#preview img{max-height:75vh;max-width:88vw;display:block}#preview::backdrop{background:#0b142bc9}#preview button{background:#101829;color:white;margin:8px}</style>",
)
report = report.replace(
    "Tests check that your code works. TrialRun checks that your app is telling the truth.",
    "Same checkout. Different choices. Compare what the database saved.",
)
report = report.replace(
    "const $ = id", "const stories=" + js(stories) + ", screens=" + js(images) + ";\nconst $ = id"
)
report += """
pick.innerHTML='<option value="shop">FORM Audio</option><option value="loop">Loop Bikes</option>'
function showProof(fixed){
  replay=stories[pick.value+(fixed?'-fixed':'')]
  render()
  clock()
  $('again').hidden=true
  $('go').textContent=fixed?'Show original release':'Show recorded fix →'
  $('go').onclick=()=>showProof(!fixed)
  window.scrollTo(0,0)
}
pick.onchange=()=>showProof(false)
document.addEventListener('click',e=>{
 const link=e.target.closest('[data-receipt]')
 if(!link)return
 e.preventDefault()
 $('proofImage').src=screens[replay.id+'/'+link.dataset.receipt]
 $('preview').showModal()
})
showProof(false)
</script>
<dialog id="preview"><button onclick="document.getElementById('preview').close()">Close ×</button><img id="proofImage" alt="Original receipt screenshot"></dialog>
</body></html>
"""
assert "fetch(" not in report
exports = root / "exports"
exports.mkdir(exist_ok=True)
recording = exports / "TrialRun-demo.html"
customers = (recording if recording.is_file() else root / "demos" / recording.name).read_text(
    encoding="utf-8-sig"
)
assert "/*RECORD*/null" not in customers
wrapper = """<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>TrialRun | Customer journeys & promise verification</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#101929;color:#ebf0fa;font:14px 'Segoe UI',Arial,sans-serif;display:flex;flex-direction:column;height:100vh;height:100dvh}
nav{display:flex;align-items:center;justify-content:center;padding:9px 3%;gap:7px;border-bottom:1px solid #394457}
b{margin-right:auto;display:flex;align-items:center;font-size:15px;letter-spacing:-.3px;gap:9px}
b:before{content:'✓';font-size:17px;color:#14202c;background:#7dedd2;padding:2px 6px;border-radius:7px}
button{color:#d9e0f4;background:transparent;cursor:pointer;border:1px solid #414c63;border-radius:8px;font:600 14px 'Segoe UI',Arial,sans-serif;padding:9px 17px}
button:hover{background:#303c53}button[aria-pressed=true]{background:#87efd4;color:#0c2b2a;border-color:#87efd4}
span{margin-left:auto;color:#c1ccdf;font-size:12px}iframe{width:100%;border:none;flex:1;min-height:0;background:white}iframe[hidden]{display:none}
@media(max-width:780px){nav{padding:7px;gap:4px}button{font-size:12px;padding:8px}nav b,nav span{display:none}}
</style></head>
<body>
<nav><b>TrialRun</b><button aria-pressed="true" id="one" onclick="switchTo(1)">1 · Customer journeys</button>
<button aria-pressed="false" id="two" onclick="switchTo(2)">2 · Promise verification</button>
<span>Recorded runs · Offline</span></nav>
<iframe sandbox="allow-scripts" title="Customer journeys" id="journeys"></iframe>
<iframe sandbox="allow-scripts" title="Promise verification" id="proof" hidden></iframe>
<script>
const el=id=>document.getElementById(id)
function switchTo(i){
 el('journeys').hidden=i!==1;el('proof').hidden=i!==2
 el('one').setAttribute('aria-pressed',i===1);el('two').setAttribute('aria-pressed',i===2)
}
el('journeys').srcdoc=__CUSTOMERS__
el('proof').srcdoc=__PROMISES__
</script></body></html>"""
customers = customers.replace(
    "</style>",
    "@media (max-height:760px){#pitch{padding-top:16px}#pitch h1{font-size:42px;margin-top:14px}.slips{margin:16px 0}.slip{padding:16px 20px}#pitch .bottom{margin-top:4px}}</style>",
)
combined = wrapper.replace("__CUSTOMERS__", js(customers)).replace("__PROMISES__", js(report))
out = exports / "TrialRun-TEAM.html"
out.write_text(combined, encoding="utf8")
print(
    out.name,
    len(combined),
    "bytes",
    len(stories),
    "promise reports",
    len(images),
    "proof screenshots",
)
