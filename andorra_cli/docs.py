"""Living documents — web reports the agent fills in as you chat.

A document is a title plus ordered Markdown sections, persisted as JSON. It is
served as a single styled web page that renders the Markdown in the browser
(headings, tables, Mermaid diagrams, code), **auto-refreshes** so it fills in
live while the agent edits it, and offers Print→PDF and Download→Word. The Python
side only stores Markdown and renders the page shell, so the core stays simple;
the rich rendering happens client-side.
"""
from __future__ import annotations

import html
import json
import os
import os
import time
import uuid
from dataclasses import dataclass, field

#: Public base URL where the document server is reachable. Override with
#: ANDORRA_CLI_DOCS_URL; empty by default, yielding relative ``/d/<id>`` links.
BASE_URL = os.environ.get("ANDORRA_CLI_DOCS_URL", "")


@dataclass
class Document:
    id: str
    title: str
    sections: list[dict] = field(default_factory=list)  # {id, heading, markdown}
    created: float = 0.0
    updated: float = 0.0

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "title": self.title,
            "sections": self.sections,
            "created": self.created,
            "updated": self.updated,
        }

    def markdown(self) -> str:
        parts = [f"# {self.title}"]
        for section in self.sections:
            heading = (section.get("heading") or "").strip()
            body = section.get("markdown") or ""
            parts.append((f"## {heading}\n\n{body}" if heading else body).strip())
        return "\n\n".join(p for p in parts if p)


class DocStore:
    """JSON-file-backed store of living documents."""

    def __init__(self, directory: str, *, clock=time.time) -> None:
        self.directory = directory
        self._clock = clock

    def _path(self, doc_id: str) -> str:
        return os.path.join(self.directory, f"{doc_id}.json")

    def get(self, doc_id: str) -> Document | None:
        try:
            with open(self._path(doc_id), encoding="utf-8") as handle:
                data = json.load(handle)
        except (OSError, ValueError):
            return None
        return Document(**data)

    def save(self, doc: Document) -> Document:
        doc.updated = self._clock()
        os.makedirs(self.directory, exist_ok=True)
        tmp = self._path(doc.id) + ".tmp"
        with open(tmp, "w", encoding="utf-8") as handle:
            json.dump(doc.to_dict(), handle, ensure_ascii=False)
        os.replace(tmp, self._path(doc.id))
        return doc

    def create(self, title: str) -> Document:
        now = self._clock()
        doc = Document(id=uuid.uuid4().hex[:12], title=title or "Document", created=now, updated=now)
        return self.save(doc)

    def add_section(self, doc_id: str, heading: str, markdown: str) -> Document | None:
        doc = self.get(doc_id)
        if doc is None:
            return None
        doc.sections.append({"id": uuid.uuid4().hex[:8], "heading": heading, "markdown": markdown})
        return self.save(doc)

    def update_section(self, doc_id: str, section_id: str, *, heading=None, markdown=None) -> Document | None:
        doc = self.get(doc_id)
        if doc is None:
            return None
        for section in doc.sections:
            if section.get("id") == section_id:
                if heading is not None:
                    section["heading"] = heading
                if markdown is not None:
                    section["markdown"] = markdown
                return self.save(doc)
        return None

    def set_title(self, doc_id: str, title: str) -> Document | None:
        doc = self.get(doc_id)
        if doc is None:
            return None
        doc.title = title
        return self.save(doc)


def url_for(doc_id: str, *, base: str = BASE_URL) -> str:
    return f"{base}/d/{doc_id}"


def raw_payload(doc: Document) -> dict:
    """The JSON the page polls to re-render (title + full Markdown + version)."""
    return {"title": doc.title, "markdown": doc.markdown(), "updated": doc.updated}


def render_page(doc: Document) -> str:
    """Return the full HTML page that renders *doc* and auto-refreshes."""
    initial = json.dumps(raw_payload(doc), ensure_ascii=False)
    title = html.escape(doc.title or "Document")
    return _PAGE.replace("{{TITLE}}", title).replace("{{DOC_ID}}", doc.id).replace(
        "{{INITIAL}}", initial
    )


_PAGE = """<!doctype html>
<html lang="ca">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>{{TITLE}}</title>
<script src="https://cdnjs.cloudflare.com/ajax/libs/marked/12.0.2/marked.min.js"></script>
<script src="https://cdnjs.cloudflare.com/ajax/libs/dompurify/3.0.9/purify.min.js"></script>
<script src="https://cdnjs.cloudflare.com/ajax/libs/mermaid/10.9.0/mermaid.min.js"></script>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Fraunces:opsz,wght@9..144,500;9..144,700&family=Inter:wght@400;500;600&family=JetBrains+Mono:wght@400;600&display=swap">
<style>
 :root{--bg:#f6f5f2;--surface:#fff;--ink:#17181c;--muted:#5c616b;--line:#e4e2dc;--accent:#1a4f9c;--accent-soft:#e8eef7}
 @media(prefers-color-scheme:dark){:root{--bg:#0e0f13;--surface:#16181d;--ink:#e9e9e6;--muted:#9aa0ab;--line:#272a31;--accent:#79a4e8;--accent-soft:#17243a}}
 *{box-sizing:border-box}
 body{margin:0;background:var(--bg);color:var(--ink);font-family:Inter,system-ui,sans-serif;line-height:1.6}
 .bar{position:sticky;top:0;z-index:9;display:flex;gap:10px;align-items:center;justify-content:space-between;
   padding:10px max(16px,env(safe-area-inset-left)) 10px max(16px,env(safe-area-inset-left));
   background:var(--surface);border-bottom:1px solid var(--line)}
 .bar .st{font-family:"JetBrains Mono",monospace;font-size:.72rem;color:var(--muted);display:flex;gap:.5em;align-items:center}
 .bar .dot{width:.5em;height:.5em;border-radius:50%;background:#2f9e57;display:inline-block}
 .bar button{font:inherit;font-size:.82rem;cursor:pointer;background:var(--accent-soft);color:var(--accent);
   border:1px solid var(--line);border-radius:8px;padding:.45em .8em}
 main{max-width:860px;margin:0 auto;padding:28px max(18px,env(safe-area-inset-left)) 80px}
 .doc h1{font-family:Fraunces,serif;font-weight:700;font-size:clamp(1.9rem,5vw,2.8rem);line-height:1.1;letter-spacing:-.02em;margin:.2em 0 .5em}
 .doc h2{font-family:Fraunces,serif;font-weight:600;font-size:1.5rem;margin:1.6em 0 .4em;padding-bottom:.2em;border-bottom:1px solid var(--line)}
 .doc h3{font-weight:600;font-size:1.15rem;margin:1.2em 0 .3em}
 .doc p,.doc li{font-size:1.02rem}
 .doc a{color:var(--accent)}
 .doc code{font-family:"JetBrains Mono",monospace;font-size:.9em;background:var(--accent-soft);padding:.1em .35em;border-radius:5px}
 .doc pre{background:#11131a;color:#e7e9ee;padding:14px;border-radius:12px;overflow-x:auto}
 .doc pre code{background:none;color:inherit;padding:0}
 .doc table{border-collapse:collapse;width:100%;overflow-x:auto;display:block}
 .doc th,.doc td{border:1px solid var(--line);padding:.5em .7em;text-align:left}
 .doc blockquote{border-left:3px solid var(--accent);margin:1em 0;padding:.2em 1em;color:var(--muted)}
 .doc .mermaid{background:var(--surface);border:1px solid var(--line);border-radius:12px;padding:14px;text-align:center}
 .empty{color:var(--muted);font-style:italic}
 @media print{.bar{display:none}main{max-width:none;padding:0}body{background:#fff}}
</style>
</head>
<body>
 <div class="bar">
   <span class="st"><span class="dot"></span><span id="status">en directe</span></span>
   <span>
     <button onclick="window.print()">🖨️ PDF</button>
     <button onclick="downloadWord()">⬇️ Word</button>
   </span>
 </div>
 <main><article class="doc" id="doc"></article></main>
<script>
 const DOC_ID="{{DOC_ID}}";
 let current=null;
 mermaid.initialize({startOnLoad:false, theme: matchMedia('(prefers-color-scheme: dark)').matches?'dark':'default'});
 function render(payload){
   current=payload;
   document.title=payload.title||"Document";
   const md=(payload.markdown||"").trim();
   const el=document.getElementById('doc');
   if(!md){el.innerHTML='<p class="empty">Aquest document encara s\\'està redactant… s\\'actualitzarà sol.</p>';return;}
   let html=marked.parse(md,{breaks:true,gfm:true});
   html=html.replace(/<pre><code class="language-mermaid">([\\s\\S]*?)<\\/code><\\/pre>/g,
     (m,code)=>'<div class="mermaid">'+code.replace(/&lt;/g,'<').replace(/&gt;/g,'>').replace(/&amp;/g,'&')+'</div>');
   el.innerHTML=DOMPurify.sanitize(html,{ADD_TAGS:['foreignobject'],ADD_ATTR:['target']});
   try{mermaid.run({querySelector:'.mermaid'});}catch(e){}
 }
 function downloadWord(){
   const head='<html xmlns:o="urn:schemas-microsoft-com:office:office" xmlns:w="urn:schemas-microsoft-com:office:word"><head><meta charset="utf-8"></head><body>';
   const blob=new Blob(['\\ufeff',head,document.getElementById('doc').innerHTML,'</body></html>'],{type:'application/msword'});
   const a=document.createElement('a');a.href=URL.createObjectURL(blob);
   a.download=((current&&current.title)||'document').replace(/[^a-z0-9]+/gi,'_')+'.doc';a.click();
 }
 async function poll(){
   try{
     const r=await fetch('/d/'+DOC_ID+'/raw',{cache:'no-store'});
     if(r.ok){const p=await r.json();
       if(!current||p.updated!==current.updated){render(p);
         const s=document.getElementById('status');s.textContent='actualitzat '+new Date().toLocaleTimeString();
         setTimeout(()=>s.textContent='en directe',2500);}}
   }catch(e){}
   setTimeout(poll,4000);
 }
 render({{INITIAL}});
 poll();
</script>
</body>
</html>"""
