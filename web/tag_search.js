import { t } from "./i18n.js";

const scopedTags = [
    ["whisper", "ささやき声で話す"],
    ["emphasis", "語や短いフレーズを強調する"],
    ["soft", "柔らかく静かな声で話す"],
    ["fast", "速く話す"],
    ["slow", "ゆっくり、引き伸ばして話す"],
    ["stress", "単語に強いアクセントを置く"],
    ["forceful", "力強く、声を張って話す"],
].map(([tag, japanese]) => ({ tag, japanese, key: tag }));

function tagToken(kind, tag) {
    if (kind === "open") return "<" + tag + ">";
    if (kind === "close") return "</" + tag + ">";
    return "[" + tag + "]";
}

let catalog;
function loadTags() {
    async function resource(name) {
        const response = await fetch(new URL(name, import.meta.url));
        if (!response.ok) throw new Error(`${name}: HTTP ${response.status}`);
        return response;
    }
    catalog ??= Promise.all([
        resource("tags.csv").then(response => response.text()),
        resource("tag_translations_ja.json").then(response => response.json()),
    ]).then(([csv, japanese]) => {
        const [header, ...lines] = csv.trim().split(/\r?\n/);
        if (header.trim() !== "tag,tier") throw new Error("Invalid tags.csv header");
        return lines.map(line => {
            const split = line.lastIndexOf(",");
            const tag = line.slice(0, split).replace(/^"(.*)"$/, "$1").replaceAll('""', '"');
            return { tag, japanese: japanese[tag], key: tag.toLowerCase(), tier: Number(line.slice(split + 1)) };
        }).sort((a, b) => a.tier - b.tier);
    }).catch(error => {
        catalog = undefined;
        throw error;
    });
    return catalog;
}

function context(area) {
    const caret = area.selectionStart;
    if (caret !== area.selectionEnd) return;
    const before = area.value.slice(0, caret);
    const after = area.value.slice(caret);
    const scope = /<(\/?)([a-z]*)$/i.exec(before);
    if (scope) {
        const suffix = /^[a-z]*>/i.exec(after);
        return {
            kind: scope[1] ? "close" : "open",
            start: scope.index, end: caret + (suffix?.[0].length ?? 0),
            query: scope[2].toLowerCase(), hasDelimiter: Boolean(suffix),
        };
    }
    const match = /\[([^\[\]\n\r]*)$/u.exec(before);
    if (!match) return;
    // Replace the full tag if editing inside an existing pair of brackets.
    const tail = /^[^\[\]\r\n]*\]/u.exec(after);
    return { kind: "inline", start: match.index, end: caret + (tail?.[0].length ?? 0), query: match[1].trim().toLowerCase() };
}

function search(tags, query) {
    const prefix = [], other = [];
    for (const entry of tags) {
        const { key } = entry;
        if (key === query) prefix.unshift(entry);
        else if (key.startsWith(query)) prefix.push(entry);
        else if (other.length < 16 && key.includes(query)) other.push(entry);
    }
    return prefix.concat(other).slice(0, 16);
}

export function attachTagSearch(textarea, enabled, commit, signal) {
    const box = document.createElement("div");
    box.style.cssText = "position:fixed;z-index:10010;overflow:auto;padding:4px;border:1px solid #777;border-radius:5px;background:var(--comfy-menu-bg,#222);color:var(--input-text,#eee);font:13px sans-serif;";
    let version = 0, active = 0, composing = false, choices = [];
    const close = () => {
        version++;
        box.remove();
        choices = [];
    };
    function place(area) {
        const rect = area.getBoundingClientRect();
        const below = window.innerHeight - rect.bottom - 6;
        const above = rect.top - 6;
        const down = below >= 170 || below >= above;
        const width = Math.min(530, window.innerWidth - 8);
        Object.assign(box.style, {
            width: width + "px", boxSizing: "border-box",
            left: Math.max(4, Math.min(rect.left, window.innerWidth - width - 4)) + "px",
            maxHeight: Math.max(40, Math.min(260, down ? below : above)) + "px",
            top: down ? rect.bottom + 2 + "px" : "auto",
            bottom: down ? "auto" : window.innerHeight - rect.top + 2 + "px",
        });
    }
    function highlight() {
        Array.from(box.children).forEach((entry, i) => {
            entry.style.background = i === active ? "var(--comfy-input-bg,#555)" : "transparent";
        });
        box.children[active]?.scrollIntoView({ block: "nearest" });
    }
    function choose(area, tag) {
        const part = context(area);
        close();
        if (!enabled() || !part || area !== document.activeElement || area.readOnly || area.disabled) return;
        const opening = tagToken(part.kind, tag);
        const closing = tagToken("close", tag);
        const addClosing = part.kind === "open" && !part.hasDelimiter && !area.value.startsWith(closing, part.end);
        const token = addClosing ? opening + closing : opening;
        area.setSelectionRange(part.start, part.end);
        if (!document.execCommand("insertText", false, token)) {
            area.setRangeText(token, part.start, part.end, "end");
            area.dispatchEvent(new Event("input", { bubbles: true }));
        }
        const cursor = part.start + opening.length;
        area.setSelectionRange(cursor, cursor);
        commit(area.value);
        close();
    }
    async function update(area) {
        const request = ++version;
        const part = context(area);
        if (!enabled() || !part || composing || area.readOnly || area.disabled) return close();
        try {
            const tags = part.kind === "inline" ? await loadTags() : scopedTags;
            if (version !== request || document.activeElement !== area || !enabled()) return;
            choices = search(tags, part.query);
            active = 0;
            box.replaceChildren();
            for (const { tag, japanese } of choices) {
                const entry = document.createElement("button");
                entry.type = "button";
                entry.tabIndex = -1;
                entry.style.cssText = "display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:0.75em;align-items:baseline;overflow-wrap:anywhere;width:100%;padding:5px;text-align:left;color:inherit;border:0;cursor:pointer;";
                const english = document.createElement("span");
                english.lang = "en";
                english.textContent = tagToken(part.kind, tag);
                const translation = document.createElement("span");
                translation.lang = "ja";
                translation.textContent = japanese;
                entry.append(english, translation);
                entry.onpointerdown = event => event.preventDefault();
                entry.onclick = () => choose(area, tag);
                box.append(entry);
            }
            if (!choices.length) box.textContent = t("No matching tags", "一致するタグがありません");
        } catch (error) {
            if (version !== request || document.activeElement !== area) return;
            choices = [];
            box.textContent = t("Could not load tag suggestions", "タグ候補を読み込めませんでした");
            console.warn("[Irodori TTS]", error);
        }
        const dialog = area.closest('dialog, [role="dialog"]');
        (dialog ?? document.body).append(box);
        if (dialog) {
            // Anchor inside the editor even when the maximized textarea fills the viewport.
            const rect = area.getBoundingClientRect();
            const width = Math.min(530, rect.width, window.innerWidth - 8);
            Object.assign(box.style, {
                width: width + "px", boxSizing: "border-box",
                left: Math.max(4, Math.min(rect.left, window.innerWidth - width - 4)) + "px",
                top: "auto", bottom: Math.max(4, window.innerHeight - rect.bottom + 4) + "px",
                maxHeight: Math.min(260, rect.height / 2) + "px",
            });
        } else place(area);
        highlight();
    }
    function listen(type, fn) {
        document.addEventListener(type, event => {
            if (event.target instanceof HTMLTextAreaElement && event.target === textarea(event.target)) fn(event);
        }, { capture: true, signal });
    }
    listen("input", e => { if (!e.isComposing) update(e.target); });
    listen("compositionstart", () => { composing = true; close(); });
    listen("compositionend", e => { composing = false; update(e.target); });
    listen("focusout", () => { composing = false; close(); });
    listen("click", e => update(e.target));
    listen("keyup", e => {
        if (["ArrowLeft", "ArrowRight", "Home", "End"].includes(e.key)) update(e.target);
    });
    listen("keydown", e => {
        if (!box.isConnected || composing || e.isComposing) return;
        if (!enabled()) return close();
        if (e.key === "Escape") close();
        else if (choices.length && ["ArrowDown", "ArrowUp"].includes(e.key)) {
            active = (active + (e.key === "ArrowDown" ? 1 : -1) + choices.length) % choices.length;
            highlight();
        } else if (choices.length && ["Enter", "Tab"].includes(e.key)) choose(e.target, choices[active].tag);
        else return;
        e.preventDefault();
        e.stopPropagation();
    });
    signal.addEventListener("abort", close, { once: true });
    return close;
}
