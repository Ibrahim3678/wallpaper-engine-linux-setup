#!/usr/bin/env python3
"""Adapt the pinned WE Manager renderer to expose native wallpaper properties."""
import hashlib
import json
from pathlib import Path
import struct
import sys

ORIGINAL_JS_SHA256 = "a322297960d3cd7ebf29ac0eea4b681a5da47bbf0e674b63f33ee6c4c49c38a5"
MARKER = "/* Native wallpaper controls */"

EXTRA = r"""
/* Native wallpaper controls */
function NativePropertyControl({ property, value, onCommit }) {
    const [draft, setDraft] = (0, import_react.useState)(value);
    (0, import_react.useEffect)(() => { setDraft(value); }, [value]);
    const label = property.text || property.name;
    if (property.type === "text") return (0, import_jsx_runtime.jsx)("p", {
        className: "px-1.5 py-1 text-xs text-gray-400", children: label
    });
    if (property.type === "color") {
        const parts = String(value).trim().split(/[ ,]+/).map(Number);
        const rgb = /^#[0-9a-f]{6}/i.test(value) ? value.slice(0, 7) :
            "#" + [0,1,2].map(i => Math.round(Math.max(0, Math.min(1, parts[i] || 0)) * 255).toString(16).padStart(2, "0")).join("");
        return (0, import_jsx_runtime.jsxs)("label", {
            className: "flex items-center gap-2 px-1.5 py-1 text-xs text-gray-300",
            children: [(0, import_jsx_runtime.jsx)("span", {className: "flex-1", children: label}),
                (0, import_jsx_runtime.jsx)("input", {type: "color", value: rgb, "aria-label": label,
                    onChange: e => {
                        const hex = e.target.value.slice(1);
                        const channels = [0,2,4].map(i => (parseInt(hex.slice(i,i+2),16) / 255).toFixed(6));
                        if (parts.length === 4 && Number.isFinite(parts[3])) channels.push(String(parts[3]));
                        onCommit(channels.join(" "));
                    }})]
        });
    }
    const save = () => { if (draft !== value) onCommit(draft); };
    const browse = async kind => {
        const path = await window.electronAPI.lwe.pickShortcutPath(kind);
        if (path) { setDraft(path); onCommit(path); }
    };
    return (0, import_jsx_runtime.jsxs)("div", {
        className: "px-1.5 py-1 text-xs text-gray-300",
        children: [(0, import_jsx_runtime.jsx)("label", {children: label}),
            (0, import_jsx_runtime.jsx)("input", {type: "text", value: draft ?? "", "aria-label": label,
                className: "mt-1 w-full rounded bg-fg/5 px-2 py-1",
                onChange: e => setDraft(e.target.value), onBlur: save,
                onKeyDown: e => { if (e.key === "Enter") e.currentTarget.blur(); }}),
            property.type === "file" && (0, import_jsx_runtime.jsxs)("div", {className: "mt-1 flex gap-2",
                children: [(0, import_jsx_runtime.jsx)("button", {onClick: () => void browse("file"), children: "Browse file"}),
                    (0, import_jsx_runtime.jsx)("button", {onClick: () => void browse("directory"), children: "Browse folder"})]})]
    });
}
"""


def patch_js(data):
    if hashlib.sha256(data).hexdigest() != ORIGINAL_JS_SHA256:
        raise ValueError("Unrecognized WE Manager renderer. The original app was left untouched.")
    s = data.decode("utf-8")
    def replace(old, new):
        nonlocal s
        if s.count(old) != 1:
            raise ValueError("Unexpected renderer structure near " + old[:70])
        s = s.replace(old, new, 1)
    replace("function PropertyRow({ property, value, onCommit }) {",
            EXTRA + "\nfunction PropertyRow({ property, value, onCommit }) {")
    replace('const label = property.text || property.name;\n\tif (property.type === "usershortcut")',
            '''const label = property.text || property.name;
    if (["color", "textinput", "file", "text"].includes(property.type))
        return (0, import_jsx_runtime.jsx)(NativePropertyControl, {property, value, onCommit});
    if (property.type === "usershortcut")''')
    replace('p.type === "boolean" || p.type === "slider" || p.type === "combo" || p.type === "usershortcut"',
            '["boolean", "slider", "combo", "usershortcut", "color", "textinput", "file", "text"].includes(p.type)')
    replace('const [propertiesOpen, setPropertiesOpen] = (0, import_react.useState)(false);',
            'const [propertiesOpen, setPropertiesOpen] = (0, import_react.useState)(true);')
    line = '/* @__PURE__ */ (0, import_jsx_runtime.jsx)(PropertiesSection, { ...scene }),'
    replace(line, '')
    replace('/* @__PURE__ */ (0, import_jsx_runtime.jsx)(LayersSection, { ...scene }),',
            line + '\n\t\t\t\t\t\t/* @__PURE__ */ (0, import_jsx_runtime.jsx)(LayersSection, { ...scene }),')
    replace('if (state.genres.length > 0 && !state.genres.some((g) => w.tags.includes(g))) return false;',
            'if (state.genres.length > 0 && !state.genres.some((g) => hasTag(w.tags, g))) return false;')
    replace('function hasTag(tags, tag) {\n\tconst lower = tag.toLowerCase();\n\treturn tags.some((candidate) => candidate.toLowerCase() === lower);\n}',
            '''function hasTag(tags, tag) {
    const normalize = value => value.toLowerCase() === "unspecified" ? "unspecified genre" : value.toLowerCase();
    return tags.some(candidate => normalize(candidate) === normalize(tag));
}''')
    replace('const genreTags = tags.filter((tag) => tag !== typeTag && tag !== ageTag && !canonicalResolutionTag(tag));',
            'const genreTags = WE_GENRES.filter(({tag}) => hasTag(tags, tag)).map(({tag}) => tag);')
    replace('''{
				id: "tags",
				node: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(TagsFilterSection, {
					available: availableTags,''',
            '''{
                id: "genre",
                node: (0, import_jsx_runtime.jsx)(TagFilterSection, {
                    title: t("filters.genre"), options: WE_GENRES, selected: filterState.genres,
                    onChange: tags => setFilter("genres", tags)
                })
            },
            {
				id: "tags",
				node: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(TagsFilterSection, {
					available: availableTags.filter(tag => !WE_GENRES.some(g => g.tag.toLowerCase() === tag.toLowerCase())),''')
    return s.encode("utf-8")


def patch_asar(path):
    raw = path.read_bytes()
    header_size = struct.unpack_from("<I", raw, 4)[0]
    json_size = struct.unpack_from("<I", raw, 12)[0]
    header = json.loads(raw[16:16+json_size])
    assets = header["files"]["out"]["files"]["renderer"]["files"]["assets"]["files"]
    names = [n for n in assets if n.endswith(".js") and n.startswith("index-")]
    if len(names) != 1:
        raise ValueError("Unexpected renderer bundle layout")
    entry = assets[names[0]]
    start = 8 + header_size
    offset, size = int(entry["offset"]), entry["size"]
    original = raw[start+offset:start+offset+size]
    patched = patch_js(original)
    delta = len(patched) - size
    def shift(node):
        for item in node.get("files", {}).values():
            if "files" in item:
                shift(item)
            elif "offset" in item and int(item["offset"]) > offset:
                item["offset"] = str(int(item["offset"]) + delta)
    shift(header)
    entry["size"] = len(patched)
    if "integrity" in entry:
        integrity = entry["integrity"]
        block = integrity["blockSize"]
        integrity["hash"] = hashlib.sha256(patched).hexdigest()
        integrity["blocks"] = [hashlib.sha256(patched[i:i+block]).hexdigest()
                               for i in range(0, len(patched), block)]
    encoded = json.dumps(header, separators=(",", ":"), ensure_ascii=False).encode()
    pad = (-len(encoded)) % 4
    prefix = struct.pack("<4I", 4, 8+len(encoded)+pad, 4+len(encoded)+pad, len(encoded))
    result = (prefix + encoded + b"\0"*pad + raw[start:start+offset] + patched
              + raw[start+offset+size:])
    temporary = path.with_suffix(".asar.tmp")
    temporary.write_bytes(result)
    temporary.replace(path)


if __name__ == "__main__":
    patch_asar(Path(sys.argv[1]))
