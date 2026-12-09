"use strict";
const el = (id) => document.getElementById(id);
const fields = [
  "title",
  "script",
  "voice",
  "speed",
  "quality",
  "style",
  "prompt",
  "illustrator_model",
  "photo_motion",
];
const store = {
  get(key) {
    try {
      return JSON.parse(localStorage.getItem(key));
    } catch {
      return null;
    }
  },
  set(key, value) {
    try {
      localStorage.setItem(key, JSON.stringify(value));
    } catch {}
  },
};
let example,
  files = [],
  objectURLs = [],
  activeId = null;
function count() {
  const words = el("script").value.trim().split(/\s+/).filter(Boolean).length;
  el("words").textContent = words.toLocaleString() + " words";
  const seconds = Math.round((words / (175 * Number(el("speed").value))) * 60);
  el("estimate").textContent = words
    ? "Estimated " + Math.floor(seconds / 60) + "m " + (seconds % 60) + "s"
    : "";
  el("direction-row").hidden = el("style").value !== "illustrated";
  const photos = files.some(
    (f) =>
      !f.type.startsWith("video/") && !/\.(mp4|mov|m4v|webm)$/i.test(f.name),
  );
  el("photo-motion-row").hidden = !photos;
  el("film-motion-note").textContent =
    {
      camera: "",
      portrait:
        "Each photo needs a clear face. The first portrait render downloads 538 MB of open models.",
      water:
        "Water moves below 55% of each photo. Use Animate a photo to set an individual waterline.",
      brush:
        "The centre of each photo gently sways. Use Animate a photo to draw your own motion arrow.",
    }[el("photo_motion").value] || "";
}
function save() {
  store.set(
    "hermetica-draft",
    Object.fromEntries([
      ...fields.map((k) => [k, el(k).value]),
      ...["music", "captions"].map((k) => [k, el(k).checked]),
    ]),
  );
  count();
}
function feedback(msg, error = false) {
  el("feedback").textContent = msg;
  el("feedback").className = error ? "error" : "";
}
function busy(on) {
  el("submit").disabled = on;
  el("render-label").textContent = on ? "Rendering…" : "Render film";
  el("progress").hidden = !on;
}
function redrawFiles() {
  objectURLs.forEach((u) => URL.revokeObjectURL(u));
  objectURLs = [];
  const list = el("media-list");
  list.replaceChildren();
  files.forEach((f, i) => {
    const li = document.createElement("li"),
      preview = document.createElement(
        f.type.startsWith("video") ? "video" : "img",
      );
    if (preview.tagName === "VIDEO") {
      preview.muted = true;
      preview.preload = "metadata";
    } else preview.alt = "";
    const blob = URL.createObjectURL(f);
    objectURLs.push(blob);
    if (preview.tagName === "IMG")
      preview.onerror = async () => {
        preview.onerror = null;
        try {
          const data = new FormData();
          data.set("photo", f, f.name);
          const result = await fetch("/api/thumbnail", {
            method: "POST",
            body: data,
          });
          if (result.ok && preview.isConnected) {
            const replacement = URL.createObjectURL(await result.blob());
            objectURLs.push(replacement);
            preview.src = replacement;
          }
        } catch {
          preview.alt = "Photo";
        }
      };
    preview.src = blob;
    const text = document.createElement("span");
    text.className = "filename";
    text.textContent = f.name;
    li.append(preview, text);
    function control(icon, label, fn, disabled = false) {
      const b = document.createElement("button");
      b.type = "button";
      b.textContent = icon;
      b.setAttribute("aria-label", label + " " + f.name);
      b.disabled = disabled;
      b.onclick = fn;
      li.append(b);
    }
    control(
      "↑",
      "Move up",
      () => {
        [files[i - 1], files[i]] = [files[i], files[i - 1]];
        redrawFiles();
      },
      i === 0,
    );
    control(
      "↓",
      "Move down",
      () => {
        [files[i + 1], files[i]] = [files[i], files[i + 1]];
        redrawFiles();
      },
      i === files.length - 1,
    );
    control("×", "Remove", () => {
      files.splice(i, 1);
      redrawFiles();
    });
    list.append(li);
  });
  count();
}
function add(items) {
  const incoming = Array.from(items);
  if (!incoming.length) return;
  files.push(...incoming);
  el("style").value = "photos";
  redrawFiles();
  save();
}
el("drop").onclick = () => el("picker").click();
el("picker").onchange = (e) => {
  add(e.target.files);
  e.target.value = "";
};
["dragover", "dragenter"].forEach((e) =>
  el("drop").addEventListener(e, (ev) => {
    ev.preventDefault();
    el("drop").classList.add("over");
  }),
);
["dragleave", "drop"].forEach((e) =>
  el("drop").addEventListener(e, (ev) => {
    ev.preventDefault();
    el("drop").classList.remove("over");
    if (e === "drop") add(ev.dataTransfer.files);
  }),
);
function setExample() {
  if (!example) return;
  el("title").value = example.title;
  el("script").value = example.script;
  save();
}
el("example").onclick = () => {
  if (
    !el("script").value.trim() ||
    el("script").value === example?.script ||
    window.confirm("Replace the current script with the sample story?")
  )
    setExample();
};
el("editor").addEventListener("input", save);
el("editor").addEventListener("change", save);
async function poll(id) {
  if (activeId !== id) return;
  try {
    const res = await fetch("/api/jobs/" + id, { cache: "no-store" });
    if (!res.ok) {
      if (res.status === 404) {
        activeId = null;
        store.set("hermetica-job", null);
        busy(false);
        feedback("This saved film is unavailable.", true);
        return;
      }
      throw Error();
    }
    const state = await res.json();
    if (activeId !== id) return;
    feedback(state.message, state.state === "error");
    el("progress").value = state.progress;
    if (state.state === "done") {
      const base = "/api/jobs/" + id + "/files/";
      busy(false);
      el("downloads").hidden = false;
      for (const kind of ["film", "captions", "description", "receipt"])
        el("download-" + kind).href = base + kind;
      const player = el("player");
      player.poster = base + "poster?download=false";
      player.src = base + "film?download=false";
      player.load();
      el("preview-label").textContent = "Your rendered film";
      const info = await fetch(base + "receipt?download=false");
      if (info.ok) {
        const meta = await info.json();
        el("monitor-title").textContent = meta.title;
      }
      return;
    }
    if (state.state === "error") {
      busy(false);
      return;
    }
  } catch {
    feedback("Reconnecting to the local renderer…");
  }
  if (activeId === id) setTimeout(() => poll(id), 1100);
}
el("editor").onsubmit = async (e) => {
  e.preventDefault();
  if (el("submit").disabled) return;
  if (files.length && el("style").value === "illustrated") {
    feedback(
      "Choose Photo essay or Archive cinema to include your uploads.",
      true,
    );
    return;
  }
  busy(true);
  el("downloads").hidden = true;
  el("progress").value = 0;
  feedback("Saving the local project…");
  try {
    const form = new FormData();
    fields.forEach((k) => form.set(k, el(k).value));
    if (el("style").value !== "illustrated") form.set("illustrator_model", "");
    ["music", "captions"].forEach((k) => form.set(k, String(el(k).checked)));
    files.forEach((f) => form.append("media", f, f.name));
    const res = await fetch("/api/jobs", { method: "POST", body: form });
    const data = await res.json();
    if (!res.ok) throw Error(data.detail || "The film could not be submitted.");
    activeId = data.id;
    store.set("hermetica-job", activeId);
    poll(activeId);
  } catch (err) {
    busy(false);
    feedback(err.message, true);
  }
};
(async () => {
  const config = await fetch("/api/studio");
  if (!config.ok) throw Error("The local studio could not load.");
  example = (await config.json()).demo;
  const prior = store.get("hermetica-draft");
  if (prior) {
    for (const k of fields)
      if (typeof prior[k] === "string") el(k).value = prior[k];
    for (const k of ["music", "captions"])
      if (typeof prior[k] === "boolean") el(k).checked = prior[k];
  } else setExample();
  count();
  const id = store.get("hermetica-job");
  if (id) {
    activeId = id;
    busy(true);
    poll(id);
  }
})().catch((err) => feedback(err.message, true));
