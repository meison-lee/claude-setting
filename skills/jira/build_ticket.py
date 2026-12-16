#!/usr/bin/env python3
"""Build a Jira ticket description (ADF) from a ticket JSON file, then create or update the issue.

Usage:
    python3 build_ticket.py ticket.json --dry-run   # render preview, touch nothing
    python3 build_ticket.py ticket.json             # create (no "ticket" key) or update (has "ticket")
    python3 build_ticket.py bug.json --overwrite    # bug-fields mode: replace a non-empty Root Cause / Solution
    python3 build_ticket.py fields.json             # fields-only mode: set assignee / fix versions, nothing else

Env: JIRA_BASE_URL, JIRA_EMAIL, JIRA_API_TOKEN

Ticket JSON schema
------------------
{
  "ticket":     "GAMAPASS-1234",   // present => PUT (update description); absent => POST (create)
  "project":    "GAMAPASS",        // create only, default GAMAPASS
  "issuetype":  "Task",            // create only, default Task
  "summary":    "[BE] ...",        // required on create; on update, optional (present => retitle)

  "background":     [<block>, ...],  // 【背景／目的】 required
  "pending":        ["問題一", ...],  // 【待確認事項】 optional checklist, omit when nothing is blocked
  "implementation": [<block>, ...],  // 【實作方式】 required
  "impact":         [<block>, ...],  // 【影響範圍】 required

  "assignee":     "me",                    // optional, see "Assignee and fix versions"
  "fix_versions": ["gamapass 20261111"]    // optional
}

Assignee and fix versions (optional, in every mode)
---------------------------------------------------
Set them only when the user asked for it; a key that is absent leaves the field alone.

  "assignee":     "me" | an email | a display name | an accountId; null unassigns.
                  Anything but "me" must match exactly one user who can be assigned
                  in the project, otherwise nothing is sent and the candidates are listed.
  "fix_versions": a version name or a list of names. It REPLACES the ticket's fix
                  versions ([] clears them). Each name must already exist in the
                  project, otherwise nothing is sent and the open versions are listed.

Both are looked up in Jira (read-only) during --dry-run too, so the preview shows the
person and versions that will be written.

Fields-only mode: "ticket" plus one or both of these keys, with no description section
and no bug field, PUTs only these fields. The description is left exactly as it was.

Bug-fields mode (a Bug's Root Cause / Solution, never the description)
----------------------------------------------------------------------
{
  "ticket":     "GAMAPASS-1234",   // required
  "root_cause": [<block>, ...],    // customfield_10286 "Root Cause"
  "solution":   [<block>, ...]     // customfield_10283 "Solution"
}
Either key alone is fine. The four description sections must be absent: this mode PUTs
only these two fields, so the reporter's description is left exactly as it was. A field
that already holds text is refused unless --overwrite is passed.

<block> is one of:
  {"p":  "段落文字"}                        paragraph
  {"h":  "小標題"}                          h3 sub-heading inside a section
  {"ul": ["項目", ...]}                     bullet list
  {"ol": ["步驟", ...]}                     numbered list
  {"code": "SELECT 1;", "lang": "sql"}      code block (lang default "text")
  {"tasks": ["待辦", "[x] 已完成", ...]}     checklist (Jira taskList); "[x] " prefix = checked
  {"table": {"headers": ["A", "B"],         table; "headers" optional (renders a
             "rows": [["a1", "b1"], ...]}}     header row). A cell is a string, or a
                                               list of strings for multi-line cells.
  {"panel": "重點提示", "type": "warning"}   callout panel; type in info (default) /
                                               note / success / warning / error.
                                               Value may be a list for multiple lines.
  {"quote": "引用文字"}                      blockquote (string or list of strings)
  {"rule": true}                            horizontal divider (also accepts {"hr": true})

Inline markup inside any string: `code`, **bold**, and [text](https://url) links.
"""
import base64
import json
import os
import re
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request

SECTIONS = [
    ("background", "【背景／目的】"),
    ("pending", "【待確認事項】"),
    ("implementation", "【實作方式】"),
    ("impact", "【影響範圍】"),
]

BUG_FIELDS = [
    ("root_cause", "customfield_10286", "Root Cause"),
    ("solution", "customfield_10283", "Solution"),
]

_lid = [0]


def _next_lid():
    _lid[0] += 1
    return "ci-%d" % _lid[0]


# ---------------------------------------------------------------- inline markup

_INLINE = re.compile(r"(`[^`]+`|\*\*[^*]+\*\*|\[[^\]]+\]\([^)]+\))")
_LINK = re.compile(r"^\[([^\]]+)\]\(([^)]+)\)$")


def inline(text):
    """Split a string into ADF text nodes, honouring `code`, **bold**, [text](url)."""
    nodes = []
    for part in _INLINE.split(str(text)):
        if not part:
            continue
        if part.startswith("`") and part.endswith("`") and len(part) > 2:
            nodes.append({"type": "text", "text": part[1:-1],
                          "marks": [{"type": "code"}]})
        elif part.startswith("**") and part.endswith("**") and len(part) > 4:
            nodes.append({"type": "text", "text": part[2:-2],
                          "marks": [{"type": "strong"}]})
        elif _LINK.match(part):
            m = _LINK.match(part)
            nodes.append({"type": "text", "text": m.group(1),
                          "marks": [{"type": "link",
                                     "attrs": {"href": m.group(2)}}]})
        else:
            nodes.append({"type": "text", "text": part})
    return nodes or [{"type": "text", "text": ""}]


# ---------------------------------------------------------------- block nodes

def para(text):
    return {"type": "paragraph", "content": inline(text)}


def heading(text, level=3):
    return {"type": "heading", "attrs": {"level": level},
            "content": inline(text)}


def _list(kind, items):
    node = {
        "type": kind,
        "content": [{"type": "listItem", "content": [para(i)]} for i in items],
    }
    if kind == "orderedList":
        node["attrs"] = {"order": 1}
    return node


def code_block(text, lang="text"):
    return {"type": "codeBlock", "attrs": {"language": lang},
            "content": [{"type": "text", "text": text}]}


def task_list(items):
    # an item written "[x] 文字" is a checked (DONE) item; everything else is TODO
    def item(i):
        done = i.startswith("[x] ")
        return {"type": "taskItem",
                "attrs": {"localId": _next_lid(), "state": "DONE" if done else "TODO"},
                "content": inline(i[4:] if done else i)}
    return {
        "type": "taskList",
        "attrs": {"localId": _next_lid()},
        "content": [item(i) for i in items],
    }


def _cell(kind, val):
    body = val if isinstance(val, list) else [val]
    return {"type": kind, "attrs": {},
            "content": [para(v) for v in body] or [para("")]}


def table_node(t):
    if isinstance(t, list):  # bare list of rows, no header
        t = {"rows": t}
    rows = []
    if t.get("headers"):
        rows.append({"type": "tableRow",
                     "content": [_cell("tableHeader", h) for h in t["headers"]]})
    for r in t.get("rows", []):
        rows.append({"type": "tableRow",
                     "content": [_cell("tableCell", c) for c in r]})
    if not rows:
        raise SystemExit("table has no headers/rows")
    return {"type": "table",
            "attrs": {"isNumberColumnEnabled": False, "layout": "default"},
            "content": rows}


_PANEL_TYPES = {"info", "note", "success", "warning", "error"}


def panel_node(val, ptype="info"):
    if ptype not in _PANEL_TYPES:
        raise SystemExit("panel type must be one of %s" % sorted(_PANEL_TYPES))
    body = val if isinstance(val, list) else [val]
    return {"type": "panel", "attrs": {"panelType": ptype},
            "content": [para(v) for v in body]}


def quote_node(val):
    body = val if isinstance(val, list) else [val]
    return {"type": "blockquote", "content": [para(v) for v in body]}


def block(b):
    if not isinstance(b, dict):
        return para(b)
    if "p" in b:
        return para(b["p"])
    if "h" in b:
        return heading(b["h"])
    if "ul" in b:
        return _list("bulletList", b["ul"])
    if "ol" in b:
        return _list("orderedList", b["ol"])
    if "code" in b:
        return code_block(b["code"], b.get("lang", "text"))
    if "tasks" in b:
        return task_list(b["tasks"])
    if "table" in b:
        return table_node(b["table"])
    if "panel" in b:
        return panel_node(b["panel"], b.get("type", "info"))
    if "quote" in b:
        return quote_node(b["quote"])
    if b.get("rule") or b.get("hr"):
        return {"type": "rule"}
    raise SystemExit("unknown block: %s" % json.dumps(b, ensure_ascii=False))


def build_doc(spec):
    content = []
    for key, title in SECTIONS:
        body = spec.get(key)
        if not body:
            continue
        content.append(heading(title, 2))
        if key == "pending":
            # a bare list of strings is shorthand for a checklist
            content.append(task_list(body) if isinstance(body[0], str)
                           else block(body[0]))
            for b in (body[1:] if not isinstance(body[0], str) else []):
                content.append(block(b))
        else:
            content.extend(block(b) for b in body)
    if not content:
        raise SystemExit("nothing to write: no section content found")
    return {"type": "doc", "version": 1, "content": content}


# ---------------------------------------------------------------- preview

def preview(spec, doc, header=True):
    def flat(n):
        if n.get("type") == "text":
            t = n["text"]
            marks = {m["type"]: m for m in n.get("marks", [])}
            if "link" in marks:
                t = "[%s](%s)" % (t, marks["link"]["attrs"]["href"])
            if "code" in marks:
                return "`%s`" % t
            if "strong" in marks:
                return "**%s**" % t
            return t
        return "".join(flat(c) for c in n.get("content", []) or [])

    if not header:
        pass
    elif spec.get("ticket"):
        print("UPDATE %s (description will be OVERWRITTEN)" % spec["ticket"])
    else:
        print("CREATE %s / %s" % (spec.get("project", "GAMAPASS"),
                                  spec.get("issuetype", "Task")))
        print("SUMMARY: %s" % spec.get("summary", "(missing!)"))
    print("-" * 72)
    for n in doc["content"]:
        t = n["type"]
        if t == "heading":
            print("\n%s %s" % ("#" * n["attrs"]["level"], flat(n)))
        elif t == "paragraph":
            print(flat(n))
        elif t in ("bulletList", "orderedList"):
            for i, item in enumerate(n["content"], 1):
                mark = "-" if t == "bulletList" else "%d." % i
                print("  %s %s" % (mark, flat(item)))
        elif t == "taskList":
            for item in n["content"]:
                done = item["attrs"].get("state") == "DONE"
                print("  [%s] %s" % ("x" if done else " ", flat(item)))
        elif t == "codeBlock":
            print("```%s\n%s\n```" % (n["attrs"].get("language", ""), flat(n)))
        elif t == "table":
            for ri, row in enumerate(n["content"]):
                cells = [flat(c) for c in row["content"]]
                print("  | " + " | ".join(cells) + " |")
                if ri == 0 and row["content"][0]["type"] == "tableHeader":
                    print("  | " + " | ".join(["---"] * len(cells)) + " |")
        elif t == "panel":
            print("[%s] %s" % (n["attrs"].get("panelType", "info").upper(), flat(n)))
        elif t == "blockquote":
            print("> %s" % flat(n))
        elif t == "rule":
            print("---")
    print("-" * 72)


# ---------------------------------------------------------------- jira api

JIRA_VARS = ("JIRA_BASE_URL", "JIRA_EMAIL", "JIRA_API_TOKEN")


def load_env_from_zshrc():
    # Non-interactive shells never source ~/.zshrc, where the JIRA_* vars are
    # exported — ask an interactive zsh for them. Marker prefixes keep the
    # values separable from any noise ~/.zshrc prints on startup.
    script = ";".join('printf "JV_%s=%%s\\n" "$%s"' % (k, k) for k in JIRA_VARS)
    try:
        out = subprocess.run(["zsh", "-ic", script], capture_output=True,
                             text=True, timeout=15).stdout
    except Exception:
        return
    for line in out.splitlines():
        for k in JIRA_VARS:
            prefix = "JV_%s=" % k
            if line.startswith(prefix) and line[len(prefix):]:
                os.environ.setdefault(k, line[len(prefix):])


def env():
    if not all(os.environ.get(k) for k in JIRA_VARS):
        load_env_from_zshrc()
    missing = [k for k in JIRA_VARS if not os.environ.get(k)]
    if missing:
        raise SystemExit("missing env var: %s (export it in ~/.zshrc or ~/.zshenv)"
                         % ", ".join(missing))
    base = os.environ["JIRA_BASE_URL"].rstrip("/")
    auth = base64.b64encode(
        ("%s:%s" % (os.environ["JIRA_EMAIL"],
                    os.environ["JIRA_API_TOKEN"])).encode()).decode()
    return base, auth


def call(method, path, auth, base, body=None):
    req = urllib.request.Request(
        base + path,
        data=json.dumps(body).encode("utf-8") if body is not None else None,
        headers={"Authorization": "Basic " + auth,
                 "Content-Type": "application/json",
                 "Accept": "application/json"},
        method=method,
    )
    try:
        with urllib.request.urlopen(req) as resp:
            raw = resp.read().decode("utf-8")
            return json.loads(raw) if raw.strip() else {}
    except urllib.error.HTTPError as e:
        print("HTTP %s on %s %s" % (e.code, method, path), file=sys.stderr)
        print(e.read().decode("utf-8"), file=sys.stderr)
        raise SystemExit(1)


# ---------------------------------------------------------------- assignee / fix versions

EXTRA_KEYS = ("assignee", "fix_versions")


def has_extras(spec):
    return any(k in spec for k in EXTRA_KEYS)


def project_of(spec):
    if spec.get("ticket"):
        return spec["ticket"].rsplit("-", 1)[0]
    return spec.get("project", "GAMAPASS")


def _user_label(u):
    email = u.get("emailAddress")
    return "%s <%s>" % (u.get("displayName"), email) if email else u.get("displayName")


def resolve_assignee(want, spec, auth, base):
    """Return (Jira field value, label for the preview)."""
    if want is None:
        return None, "(unassigned)"
    if not isinstance(want, str) or not want.strip():
        raise SystemExit("\"assignee\" must be \"me\", an email, a display name, "
                         "an accountId, or null to unassign")
    want = want.strip()
    if want.lower() == "me":
        me = call("GET", "/rest/api/3/myself", auth, base)
        return {"accountId": me["accountId"]}, _user_label(me)

    scope = ("issueKey=" + spec["ticket"]) if spec.get("ticket") \
        else ("project=" + project_of(spec))
    found = call("GET", "/rest/api/3/user/assignable/search?%s&maxResults=50&query=%s"
                 % (scope, urllib.parse.quote(want)), auth, base)
    found = [u for u in found if u.get("active", True)]
    if not found:  # the search does not match on accountId
        found = [u for u in call(
            "GET", "/rest/api/3/user/assignable/search?%s&maxResults=50&accountId=%s"
            % (scope, urllib.parse.quote(want)), auth, base) if u.get("active", True)]
    exact = [u for u in found
             if want.lower() in ((u.get("displayName") or "").lower(),
                                 (u.get("emailAddress") or "").lower(),
                                 (u.get("accountId") or "").lower())]
    picked = exact if exact else found
    if len(picked) != 1:
        lines = "".join("\n  - %s (accountId %s)" % (_user_label(u), u["accountId"])
                        for u in picked)
        raise SystemExit("assignee \"%s\" matches %d assignable users in %s; nothing sent.%s"
                         % (want, len(picked), project_of(spec), lines))
    return {"accountId": picked[0]["accountId"]}, _user_label(picked[0])


def resolve_fix_versions(want, spec, auth, base):
    """Return (Jira field value, label for the preview)."""
    names = [want] if isinstance(want, str) else want
    if not isinstance(names, list) or not all(isinstance(n, str) and n.strip()
                                              for n in names):
        raise SystemExit("\"fix_versions\" must be a version name or a list of names")
    if not names:
        return [], "(none)"
    project = project_of(spec)
    versions = call("GET", "/rest/api/3/project/%s/versions" % project, auth, base)
    by_name = {v["name"]: v for v in versions}
    unknown = [n for n in names if n.strip() not in by_name]
    if unknown:
        open_names = [v["name"] for v in versions
                      if not v.get("released") and not v.get("archived")]
        raise SystemExit("fix version not found in %s: %s; nothing sent.\n"
                         "Unreleased versions:%s"
                         % (project, ", ".join(unknown),
                            "".join("\n  - " + n for n in open_names) or " (none)"))
    picked = [by_name[n.strip()] for n in names]
    return [{"id": v["id"]} for v in picked], ", ".join(v["name"] for v in picked)


def resolve_extras(spec):
    """Look up assignee / fix versions (read-only) and print what will be written."""
    if not has_extras(spec):
        return {}
    base, auth = env()
    fields = {}
    if "assignee" in spec:
        fields["assignee"], label = resolve_assignee(spec["assignee"], spec, auth, base)
        print("ASSIGNEE: %s" % label)
    if "fix_versions" in spec:
        fields["fixVersions"], label = resolve_fix_versions(
            spec["fix_versions"], spec, auth, base)
        print("FIX VERSIONS: %s (replaces the current ones)" % label)
    return fields


def run_fields_only(spec, dry):
    print("UPDATE %s: only %s; description untouched"
          % (spec["ticket"], ", ".join(k for k in EXTRA_KEYS if k in spec)))
    fields = resolve_extras(spec)
    if dry:
        print("dry run — nothing sent")
        return
    base, auth = env()
    call("PUT", "/rest/api/3/issue/" + spec["ticket"], auth, base, {"fields": fields})
    print("UPDATED:", spec["ticket"])
    print("URL:", base + "/browse/" + spec["ticket"])


def run_bug_fields(spec, dry, overwrite):
    if not spec.get("ticket"):
        raise SystemExit("bug-fields mode requires \"ticket\"")
    mixed = [k for k, _ in SECTIONS if spec.get(k)]
    if mixed:
        raise SystemExit("bug-fields mode never writes the description; remove: %s"
                         % ", ".join(mixed))

    docs = {}
    for key, field_id, label in BUG_FIELDS:
        if spec.get(key):
            docs[field_id] = {"type": "doc", "version": 1,
                              "content": [block(b) for b in spec[key]]}
            print("\n## %s (%s)" % (label, field_id))
            preview(spec, docs[field_id], header=False)
    print("UPDATE %s — only %s; description untouched"
          % (spec["ticket"],
             ", ".join(list(docs) + [k for k in EXTRA_KEYS if k in spec])))
    extra = resolve_extras(spec)
    if dry:
        print("dry run — nothing sent")
        return

    base, auth = env()
    path = "/rest/api/3/issue/" + spec["ticket"]
    current = call("GET", path + "?fields=" + ",".join(docs), auth, base)["fields"]
    filled = [f for f in docs if current.get(f)]
    if filled and not overwrite:
        raise SystemExit("already filled: %s — read it, then rerun with --overwrite "
                         "to replace it" % ", ".join(filled))
    call("PUT", path, auth, base, {"fields": dict(docs, **extra)})
    print("UPDATED:", spec["ticket"])
    print("URL:", base + "/browse/" + spec["ticket"])


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("-")]
    dry = "--dry-run" in sys.argv
    if not args:
        raise SystemExit(__doc__)

    with open(args[0], encoding="utf-8") as f:
        spec = json.load(f)

    if any(spec.get(k) for k, _, _ in BUG_FIELDS):
        run_bug_fields(spec, dry, "--overwrite" in sys.argv)
        return

    if (spec.get("ticket") and has_extras(spec)
            and not any(spec.get(k) for k, _ in SECTIONS)):
        run_fields_only(spec, dry)
        return

    missing = [k for k in ("background", "implementation", "impact")
               if not spec.get(k)]
    if missing:
        raise SystemExit("required section(s) missing: %s "
                         "(骨架三段皆為必填)" % ", ".join(missing))

    doc = build_doc(spec)
    preview(spec, doc)
    extra = resolve_extras(spec)
    if dry:
        print("dry run — nothing sent")
        return

    base, auth = env()
    if spec.get("ticket"):
        fields = dict(extra, description=doc)
        if spec.get("summary"):  # optional on update — omit to keep the title
            fields["summary"] = spec["summary"]
        call("PUT", "/rest/api/3/issue/" + spec["ticket"], auth, base,
             {"fields": fields})
        key = spec["ticket"]
        print("UPDATED:", key)
    else:
        if not spec.get("summary"):
            raise SystemExit("create requires \"summary\"")
        me = call("GET", "/rest/api/3/myself", auth, base)
        out = call("POST", "/rest/api/3/issue", auth, base, {"fields": dict(extra, **{
            "project": {"key": spec.get("project", "GAMAPASS")},
            "issuetype": {"name": spec.get("issuetype", "Task")},
            "reporter": {"id": me["accountId"]},
            "summary": spec["summary"],
            "description": doc,
        })})
        key = out["key"]
        print("CREATED:", key)
    print("URL:", base + "/browse/" + key)


if __name__ == "__main__":
    main()
