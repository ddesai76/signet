#!/usr/bin/env python3

# vscode.py:      BUILDS SIGNET'S VS CODE EXTENSION FROM SIGNET'S OWN WORD LISTS
# AUTHOR:         DANIEL DESAI
# UPDATED:        2026-12-23
# VERSION:        26.b.0.1.9.12
#
# python3 tools/vscode.py DEST: DEST a folder writes the extension's files (release.sh keeps tools/vscode-signet);
# DEST a .vsix writes the package, which release.yml attaches to the GitHub release and publishes when it has tokens.
# Colors come from the user's theme: the grammar names what each token is. Three Starfire themes come with it.

import json
import os
import sys
import zipfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import signet  # noqa: E402  (the repo's signet.py, beside tools/)

_VSC_THEMES = {          # Starfire's dark themes: (label, background, ink, accents or None for one ink)
    "dark": ("Starfire Dark", "#080908", "#b8ffd0", {"comment": "#618a6b", "keyword": "#B388FF", "type": "#6B7BFF",
             "name": "#00A3E0", "signal": "#FD3DB5", "file": "#D6455D", "number": "#FFB300", "string": "#39ff14",
             "panel": "#0c0e0c", "hi": "#101310", "line": "#243520", "line2": "#405a3a", "accent": "#00A3E0",
             "error": "#ff2800", "warning": "#e8c000"}),
    "retro": ("Starfire Retro", "#0B0A0C", "#FFB300", None),
    "nvis": ("Starfire NVIS", "#0B0A0C", "#39FF14", None),
}


def _vsc_version() -> str:
    """VS Code wants x.y.z: 26.b.0.1.N.M is 26.0.(N*10+M), as on PyPI; stable 26.0.1.9 is 26.1.9, above every beta;
    27.1.0.0 is 27.1.0."""
    parts = signet.VERSION.split(".")
    if parts[1] == "b":
        n = [int(x) for x in parts[4:]] + [0]
        return f"{parts[0]}.0.{n[0] * 10 + n[1]}"
    if parts[:2] == ["26", "0"]:
        return ".".join([parts[0]] + parts[2:4])
    return ".".join(parts[:3])


def _vsc_grammar() -> dict:
    words = lambda ws: r"\b(?:" + "|".join(sorted(ws, key=lambda w: (-len(w), w))) + r")\b"
    control = sorted(signet._KEYWORDS - {"and", "or", "not", "xor", "belongs", "befits", "ex", "ab", "ad", "true", "false",
                                  "complete", "failed", "broken", "running", "in"})
    builtins = sorted(set(signet._BUILTINS) - signet._KEYWORDS - {"im", "unity"})
    types = sorted(signet._TYPE_WORDS - {"fixed", "units", "real"})
    ty = r"\b(?:" + "|".join(types) + r")::(?:[A-Za-z0-9_]+::)*"
    port = {"begin": r"^\s*(#)\s*(signet:)", "end": r"$", "name": "meta.ports.signet",
            "beginCaptures": {"1": {"name": "comment.line.number-sign.signet"}, "2": {"name": "keyword.other.ports.signet"}},
            "patterns": [{"match": r"\b(?:in|out|celerity|window)\b", "name": "keyword.other.ports.signet"},
                         {"match": ty, "name": "storage.type.signet"}, {"include": "#literals"},
                         {"match": r"\b[A-Za-z_]\w*\b", "name": "variable.other.port.signet"}]}
    return {
        "$schema": "https://raw.githubusercontent.com/martinring/tmlanguage/master/tmlanguage.json",
        "name": "Signet", "scopeName": "source.signet", "fileTypes": ["sg", "signet"],
        "patterns": [port, {"include": "#comments"}, {"include": "#code"}],
        "repository": {
            "comments": {"patterns": [
                {"begin": r"^\s*comment\s*$", "end": r"^\s*end\s+comment\s*$", "name": "comment.block.signet"},
                {"match": r"#.*$", "name": "comment.line.number-sign.signet"}]},
            "literals": {"patterns": [
                {"match": r"'[^'\n]*'|\"[^\"\n]*\"", "name": "string.quoted.signet"},
                {"match": r"\bhex::(?:0[xX])?[0-9A-Fa-f]+\b", "name": "constant.numeric.hex.signet"},
                {"match": r"\bbits::\d+::[01]+\b", "name": "constant.numeric.bits.signet"},
                {"match": r"(?<![\w.])(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?(?:im|i)\b", "name": "constant.numeric.complex.signet"},
                {"match": r"(?<![\w.])(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?(?![\w.])", "name": "constant.numeric.signet"},
                {"match": r"\b(?:true|false|im)\b", "name": "constant.language.signet"}]},
            "code": {"patterns": [
                {"match": r"(?i)\b(function|subprocess)\s+([A-Za-z_]\w*)",
                 "captures": {"1": {"name": "keyword.control.signet"}, "2": {"name": "entity.name.function.definition.signet"}}},
                {"match": r"'[^'\n]*'|\"[^\"\n]*\"", "name": "string.quoted.signet"},
                {"match": r"(?:\b[A-Za-z0-9_-]+:)?\b[A-Za-z0-9_-]+(?:\.[A-Za-z0-9_-]+)*!", "name": "variable.other.signal.signet"},
                {"match": r"\b[A-Za-z0-9_-]+:\$[A-Za-z_]\w*|\$(?!sample\b)[A-Za-z_]\w*", "name": "variable.parameter.signet"},
                {"match": r"(?:\b[A-Za-z0-9_-]+:)?\b[A-Za-z0-9_-]+(?:\.[A-Za-z0-9_-]+)*\.(?:csv|tsv|txt|json|png|jpe?g|gif|svg|dat|bin|h5|mat)\b",
                 "name": "string.unquoted.path.signet"},
                {"match": r"\b[A-Za-z0-9_-]+:[A-Za-z_]\w*\b", "name": "variable.other.port.signet"},
                {"include": "#literals"},
                {"match": r"\bbits::\d+\b|" + ty, "name": "storage.type.signet"},
                {"match": r"(?:[$@]|\b)sample(?=\s*\()|\b(?:" + "|".join(builtins) + r")\b", "name": "support.function.builtin.signet"},
                {"match": r"\b(?:complete|failed|broken|running)(?=\s*\()", "name": "support.function.builtin.signet"},
                {"match": r"\b(?:ex|ab|ad)\b(?=\s+[\w$])", "name": "keyword.other.case.signet"},
                {"match": r"\b(?:and|or|not|xor|belongs|befits)\b", "name": "keyword.operator.word.signet"},
                {"match": words(control + ["status"]), "name": "keyword.control.signet"},
                {"match": r"\b[A-Za-z_]\w*(?=\s*\()", "name": "entity.name.function.signet"},
                {"match": r"\b[A-Za-z0-9_-]+(?:\.[A-Za-z_]\w*)+\b", "name": "variable.other.port.signet"},
                {"match": r"\*\*|\\\\|\.[*/+\-]|==|/=|<=|>=|<<|>>|[-+*/<>=|&~@‾]", "name": "keyword.operator.signet"},
                {"match": r"\b[A-Za-z_]\w*\b", "name": "variable.other.signet"}]}}}


def _vsc_theme(key: str) -> dict:
    label, bg, ink, acc = _VSC_THEMES[key]
    mono = acc is None
    a = acc or dict({k: ink for k in ("comment", "keyword", "type", "name", "signal", "file", "number", "string",
                                       "accent", "error", "warning", "line", "line2")}, panel=bg, hi=bg)
    tok = lambda scope, color, style="": {"scope": scope, "settings": dict({"foreground": color}, **({"fontStyle": style} if style else {}))}
    colors = {
        "editor.background": bg, "editor.foreground": ink, "editorCursor.foreground": a["accent"],
        "editor.lineHighlightBackground": a["hi"], "editor.selectionBackground": a["accent"] + "40",
        "editorLineNumber.foreground": a["comment"] + ("80" if mono else ""), "editorLineNumber.activeForeground": ink,
        "editorIndentGuide.background1": a["line"] + ("40" if mono else ""), "editorWhitespace.foreground": a["line"] + "60",
        "editorError.foreground": a["error"], "editorWarning.foreground": a["warning"],
        "foreground": ink, "focusBorder": a["accent"], "widget.border": a["line2"],
        "sideBar.background": a["panel"], "sideBar.foreground": ink, "sideBarSectionHeader.background": a["panel"],
        "activityBar.background": bg, "activityBar.foreground": a["accent"], "activityBarBadge.background": a["accent"],
        "activityBarBadge.foreground": bg, "titleBar.activeBackground": bg, "titleBar.activeForeground": ink,
        "statusBar.background": bg, "statusBar.foreground": ink, "statusBar.border": a["line"],
        "tab.activeBackground": a["hi"], "tab.inactiveBackground": bg, "tab.activeForeground": ink,
        "tab.inactiveForeground": a["comment"] + ("99" if mono else ""), "tab.border": a["line"], "tab.activeBorderTop": a["accent"],
        "editorGroupHeader.tabsBackground": bg, "panel.background": bg, "panel.border": a["line"],
        "terminal.background": bg, "terminal.foreground": ink, "input.background": a["panel"], "input.border": a["line2"],
        "button.background": a["accent"], "button.foreground": bg, "list.activeSelectionBackground": a["accent"] + "40",
        "list.hoverBackground": a["hi"] if not mono else ink + "20", "badge.background": a["accent"], "badge.foreground": bg,
        "scrollbarSlider.background": a["line2"] + "60", "dropdown.background": a["panel"]}
    k = "bold" if mono else ""
    return {"name": label, "type": "dark", "semanticHighlighting": False, "colors": colors, "tokenColors": [
        tok(["comment", "punctuation.definition.comment"], a["comment"], "italic" if mono else ""),
        tok(["keyword", "keyword.control", "keyword.other", "storage.modifier", "support.function", "support.function.builtin"], a["keyword"], k),
        tok(["keyword.operator", "punctuation"], ink),
        tok(["storage.type", "entity.name.type", "support.type"], a["type"], "italic" if mono else ""),
        tok(["variable", "entity.name.function", "variable.other.port"], a["name"]),
        tok(["variable.other.signal"], a["signal"], "underline" if mono else ""),
        tok(["variable.parameter"], a["name"], "italic" if mono else ""),
        tok(["string.unquoted.path"], a["file"], "underline" if mono else ""),
        tok(["constant", "constant.numeric", "constant.language"], a["number"]),
        tok(["string"], a["string"]),
        tok(["meta.ports"], ink)]}


def _vsc_icon(n: int = 256) -> bytes:
    """The extension's icon as an RGBA PNG: a flat amber chevron on a dark rounded tile, at the bow-shock logo's
    shield angle, 59.7 deg from the flow axis."""
    import math, struct, zlib
    amber, tile, r = (0xFF, 0xB3, 0x00), (0x0B, 0x0C, 0x10), 0.16 * n         # Starfire amber; aerothermal plot ground
    ti = to = math.tan(math.radians(59.7))
    t = 0.17 * n
    cy = n / 2
    ax = n / 2 + (t + cy / ti) / 2                                             # outer tip: centers the chevron's width
    rows, k = [], 4                                                            # 4 x 4 samples a pixel
    for y in range(n):
        row = bytearray([0])
        for x in range(n):
            a = c = 0
            for j in range(k):
                py = y + (j + 0.5) / k
                dy = abs(py - cy)
                lo, hi = ax - t - dy / ti, ax - dy / to                        # the band's edges at this height
                for i in range(k):
                    px = x + (i + 0.5) / k
                    qx, qy = min(max(px, r), n - r), min(max(py, r), n - r)
                    if (px - qx) ** 2 + (py - qy) ** 2 <= r * r:               # in the tile
                        a += 1
                        c += lo <= px <= hi
            mix = c / a if a else 0.0
            row += bytes(round(tile[m] + (amber[m] - tile[m]) * mix) for m in range(3)) + bytes([round(255 * a / (k * k))])
        rows.append(bytes(row))
    chunk = lambda kind, data: struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", n, n, 8, 6, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(b"".join(rows), 9)) + chunk(b"IEND", b""))


def _vsc_files() -> dict:
    """The extension's files, {path: text or bytes}: grammar, themes, language settings, package.json and the icon."""
    lang = {"comments": {"lineComment": "#"},
            "brackets": [["(", ")"], ["[", "]"], ["{", "}"]],
            "autoClosingPairs": [{"open": "(", "close": ")"}, {"open": "[", "close": "]"}, {"open": "{", "close": "}"},
                                 {"open": "'", "close": "'", "notIn": ["string", "comment"]},
                                 {"open": "\"", "close": "\"", "notIn": ["string", "comment"]}],
            "surroundingPairs": [["(", ")"], ["[", "]"], ["{", "}"], ["'", "'"], ["\"", "\""]],
            "indentationRules": {
                "increaseIndentPattern": r"(?i)^\s*(if\b.*|elseif\b.*|else\s*(#.*)?|when\b.*|for\b.*|function\b.*|subprocess\b.*|comment\s*)$",
                "decreaseIndentPattern": r"(?i)^\s*(end\b.*|elseif\b.*|else\b.*|next\b.*)$"},
            "folding": {"markers": {"start": r"(?i)^\s*(if|when|for|function|subprocess|comment)\b",
                                    "end": r"(?i)^\s*(end|next)\b"}},
            "wordPattern": r"[A-Za-z_$][\w]*"}
    pkg = {"name": "signet", "displayName": "Signet", "description": "Signet language support: highlighting, indenting and folding, "
           "and Starfire's Dark, Retro and NVIS themes", "version": _vsc_version(), "publisher": "signet-lang",
           "license": "MIT", "icon": "icon.png", "homepage": "https://signet-lang.org", "repository": {"type": "git", "url": "https://github.com/ddesai76/signet"},
           "engines": {"vscode": "^1.70.0"}, "categories": ["Programming Languages", "Themes"],
           "contributes": {
               "languages": [{"id": "signet", "aliases": ["Signet", "signet"], "extensions": [".sg", ".signet"],
                              "configuration": "./language-configuration.json",
                              "icon": {"light": "./icon.png", "dark": "./icon.png"}}],
               "grammars": [{"language": "signet", "scopeName": "source.signet", "path": "./syntaxes/signet.tmLanguage.json"}],
               "themes": [{"label": _VSC_THEMES[k][0], "uiTheme": "vs-dark", "path": f"./themes/starfire-{k}.json"} for k in _VSC_THEMES]}}
    readme = ("# Signet for VS Code\n\n"
              "Language support for [Signet](https://signet-lang.org), a coordination language for wiring programs "
              "written in any language into systems of Signals.\n\n"
              "- Highlighting for Signet files (`.sg`, `.signet`): commands, types, Signals (`name!`), numbers, text and comments\n"
              "- Indenting and folding for `if`, `when`, `for`, `function`, `subprocess` and `comment` blocks\n"
              "- Comments toggled with `#`\n\n"
              "Colors come from your theme. Three of Starfire's themes come with it: Starfire Dark, Starfire Retro and "
              "Starfire NVIS (Preferences: Color Theme).\n\n"
              f"Signet {signet.VERSION} · [Documentation](https://signet-lang.org/documentation) · "
              "[Source](https://github.com/ddesai76/signet)\n")
    j = lambda d: json.dumps(d, indent=2, ensure_ascii=False) + "\n"
    out = {"package.json": j(pkg), "language-configuration.json": j(lang), "syntaxes/signet.tmLanguage.json": j(_vsc_grammar()),
           "README.md": readme, "LICENSE.txt": "MIT License: see https://github.com/ddesai76/signet\n",
           "icon.png": _vsc_icon()}
    out.update({f"themes/starfire-{k}.json": j(_vsc_theme(k)) for k in _VSC_THEMES})
    return out


def build(dest: str) -> str:
    """dest a folder: the extension's files; dest a .vsix: the package. Returns what it wrote."""
    files = _vsc_files()
    if dest and not dest.lower().endswith(".vsix"):
        for rel, text in files.items():
            path = os.path.join(dest, *rel.split("/"))
            os.makedirs(os.path.dirname(path), exist_ok=True)
            if isinstance(text, bytes):
                with open(path, "wb") as f:
                    f.write(text)
            else:
                with open(path, "w", encoding="utf-8", newline="\n") as f:
                    f.write(text)
        return f"wrote the extension to {dest}"
    ver = _vsc_version()
    manifest = ('<?xml version="1.0" encoding="utf-8"?>\n<PackageManifest Version="2.0.0" '
                'xmlns="http://schemas.microsoft.com/developer/vsx-schema/2011" xmlns:d="http://schemas.microsoft.com/developer/vsx-schema-design/2011">\n'
                f'  <Metadata>\n    <Identity Language="en-US" Id="signet" Version="{ver}" Publisher="signet-lang"/>\n'
                "    <DisplayName>Signet</DisplayName>\n    <Description xml:space=\"preserve\">Signet language support: highlighting, indenting and folding, and Starfire's Dark, Retro and NVIS themes</Description>\n"
                '    <Categories>Programming Languages,Themes</Categories>\n    <GalleryFlags>Public</GalleryFlags>\n'
                '    <Properties>\n      <Property Id="Microsoft.VisualStudio.Code.Engine" Value="^1.70.0"/>\n'
                '      <Property Id="Microsoft.VisualStudio.Code.ExtensionKind" Value="ui,workspace,web"/>\n'
                '      <Property Id="Microsoft.VisualStudio.Services.Links.Learn" Value="https://signet-lang.org"/>\n'
                '      <Property Id="Microsoft.VisualStudio.Services.Links.Source" Value="https://github.com/ddesai76/signet"/>\n    </Properties>\n  </Metadata>\n'
                '  <Installation>\n    <InstallationTarget Id="Microsoft.VisualStudio.Code"/>\n  </Installation>\n  <Dependencies/>\n'
                '  <Assets>\n    <Asset Type="Microsoft.VisualStudio.Code.Manifest" Path="extension/package.json" Addressable="true"/>\n'
                '    <Asset Type="Microsoft.VisualStudio.Services.Content.Details" Path="extension/README.md" Addressable="true"/>\n'
                '    <Asset Type="Microsoft.VisualStudio.Services.Icons.Default" Path="extension/icon.png" Addressable="true"/>\n'
                '  </Assets>\n</PackageManifest>\n')
    types = ('<?xml version="1.0" encoding="utf-8"?>\n<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
             '<Default Extension=".json" ContentType="application/json"/><Default Extension=".md" ContentType="text/markdown"/>'
             '<Default Extension=".txt" ContentType="text/plain"/><Default Extension=".png" ContentType="image/png"/><Default Extension=".vsixmanifest" ContentType="text/xml"/></Types>\n')
    path = dest
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", types)
        z.writestr("extension.vsixmanifest", manifest)
        for rel, text in files.items():
            z.writestr("extension/" + rel, text)
    return f"wrote {path}"


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("usage: python3 tools/vscode.py DEST   (a folder, or a .vsix file)")
    print(build(sys.argv[1]))
