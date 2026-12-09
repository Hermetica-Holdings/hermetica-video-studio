"use strict";

(() => {
  const form = el("motion-form");
  const player = el("motion-player");
  const canvas = el("motion-canvas");
  const feedback = el("motion-feedback");
  let photo = null;
  let image = null;
  let selection = 0;
  let job = null;
  let busy = false;
  let area = null;
  let brush = [0.5, 0.5, 0.56, 0.47];
  let dragging = false;

  function selectTab() {
    const animate = location.hash === "#animate";
    form.hidden = !animate;
    el("editor").hidden = animate;
    el("studio-title").textContent = animate
      ? "Animate a photo"
      : "Film editor";
    el("studio-intro").textContent = animate
      ? "Turn a single still into a moving clip."
      : "Turn your photographs and script into a narrated film.";
    (animate ? el("animate-tab") : el("film-tab")).setAttribute(
      "aria-current",
      "page",
    );
    (animate ? el("film-tab") : el("animate-tab")).removeAttribute(
      "aria-current",
    );
    (animate ? el("player") : player).pause();
  }
  window.addEventListener("hashchange", selectTab);
  selectTab();

  function message(value, error = false) {
    feedback.textContent = value;
    feedback.className = error ? "error" : "";
  }
  function working(value) {
    busy = value;
    for (const node of form.querySelectorAll(
      "input, select, #make-animation, #motion-drop, #motion-example",
    ))
      node.disabled = value;
    el("motion-progress").hidden = !value;
  }
  function sourcePreview() {
    if (!image) return;
    canvas.hidden = false;
    player.pause();
    player.hidden = true;
    const context = canvas.getContext("2d");
    const scale = Math.min(
      canvas.width / image.naturalWidth,
      canvas.height / image.naturalHeight,
    );
    const w = image.naturalWidth * scale,
      h = image.naturalHeight * scale;
    const x = (canvas.width - w) / 2,
      y = (canvas.height - h) / 2;
    area = { x, y, w, h };
    context.fillStyle = "#191d19";
    context.fillRect(0, 0, canvas.width, canvas.height);
    context.drawImage(image, x, y, w, h);
    if (el("motion-mode").value === "water") {
      const boundary = y + (h * Number(el("waterline").value)) / 100;
      context.fillStyle = "rgba(53,177,180,0.16)";
      context.fillRect(x, boundary, w, y + h - boundary);
      context.strokeStyle = "white";
      context.lineWidth = 3;
      context.setLineDash([12, 7]);
      context.beginPath();
      context.moveTo(x, boundary);
      context.lineTo(x + w, boundary);
      context.stroke();
      context.setLineDash([]);
    }
    if (el("motion-mode").value === "brush") {
      const [sx, sy, ex, ey] = brush;
      const ax = x + sx * w,
        ay = y + sy * h,
        bx = x + ex * w,
        by = y + ey * h;
      const radius = (Number(el("brush-radius").value) * Math.min(w, h)) / 100;
      context.fillStyle = "rgba(200,111,67,0.22)";
      context.strokeStyle = "#fff6df";
      context.lineWidth = 2;
      context.beginPath();
      context.arc(ax, ay, radius, 0, Math.PI * 2);
      context.fill();
      context.stroke();
      const angle = Math.atan2(by - ay, bx - ax);
      context.lineWidth = 4;
      context.beginPath();
      context.moveTo(ax, ay);
      context.lineTo(bx, by);
      context.lineTo(
        bx - 12 * Math.cos(angle - 0.52),
        by - 12 * Math.sin(angle - 0.52),
      );
      context.moveTo(bx, by);
      context.lineTo(
        bx - 12 * Math.cos(angle + 0.52),
        by - 12 * Math.sin(angle + 0.52),
      );
      context.stroke();
    }
    el("motion-label").textContent = "Source photo";
    el("motion-caption").textContent = photo.name;
  }
  function controls() {
    const water = el("motion-mode").value === "water";
    const brushing = el("motion-mode").value === "brush";
    el("water-controls").hidden = !water;
    el("portrait-controls").hidden = water || brushing;
    el("brush-controls").hidden = !brushing;
    canvas.classList.toggle("brushing", brushing);
    el("brush-size").value = el("brush-radius").value + "%";
    el("waterline-value").value = el("waterline").value + "%";
  }
  async function decode(blob) {
    const url = URL.createObjectURL(blob);
    try {
      const img = new Image();
      img.src = url;
      await img.decode();
      return img;
    } finally {
      URL.revokeObjectURL(url);
    }
  }
  async function choose(file) {
    if (!file || busy) return;
    const current = ++selection;
    photo = file;
    image = null;
    area = null;
    job = null;
    brush = [0.5, 0.5, 0.56, 0.47];
    store.set("hermetica-animation", null);
    el("motion-result").hidden = true;
    el("motion-filename").textContent = file.name;
    player.pause();
    player.hidden = true;
    canvas.hidden = false;
    canvas.getContext("2d").clearRect(0, 0, canvas.width, canvas.height);
    el("motion-label").textContent = "Source photo";
    el("motion-caption").textContent = file.name;
    message("");
    try {
      let decoded;
      try {
        decoded = await decode(file);
      } catch {
        const data = new FormData();
        data.set("photo", file);
        const res = await fetch("/api/thumbnail", {
          method: "POST",
          body: data,
        });
        if (!res.ok)
          throw Error(
            "The source preview could not be read. Choose a supported photo.",
          );
        decoded = await decode(await res.blob());
      }
      if (current === selection) {
        image = decoded;
        sourcePreview();
      }
    } catch (err) {
      if (current === selection) message(err.message, true);
    }
  }
  el("motion-drop").onclick = () => el("motion-picker").click();
  el("motion-picker").onchange = (e) => {
    choose(e.target.files[0]);
    e.target.value = "";
  };
  const drop = el("motion-drop");
  for (const event of ["dragenter", "dragover", "dragleave", "drop"])
    drop.addEventListener(event, (e) => {
      e.preventDefault();
      drop.classList.toggle(
        "over",
        !busy && (event === "dragenter" || event === "dragover"),
      );
      if (event === "drop") choose(e.dataTransfer.files[0]);
    });
  el("motion-example").onclick = async () => {
    try {
      const res = await fetch("/assets/motion-source.jpg");
      if (!res.ok) throw Error("The sample photo could not be opened.");
      await choose(
        new File([await res.blob()], "Head of a God.jpg", {
          type: "image/jpeg",
        }),
      );
    } catch (err) {
      message(err.message, true);
    }
  };
  form.addEventListener("input", () => {
    controls();
    if (image && !busy) {
      el("motion-result").hidden = true;
      job = null;
      store.set("hermetica-animation", null);
      sourcePreview();
    }
  });
  const clamp = (value) => Math.min(1, Math.max(0, value));
  function point(e) {
    const rect = canvas.getBoundingClientRect();
    return [
      (((e.clientX - rect.left) * canvas.width) / rect.width - area.x) / area.w,
      (((e.clientY - rect.top) * canvas.height) / rect.height - area.y) /
        area.h,
    ];
  }
  canvas.onpointerdown = (e) => {
    if (busy || !area || el("motion-mode").value !== "brush") return;
    const start = point(e);
    if (start.some((v) => v < 0 || v > 1)) return;
    brush = [...start, ...start];
    dragging = true;
    canvas.setPointerCapture(e.pointerId);
    sourcePreview();
  };
  canvas.onpointermove = (e) => {
    if (!dragging) return;
    brush.splice(2, 2, ...point(e).map(clamp));
    sourcePreview();
  };
  canvas.onpointerup = canvas.onpointercancel = () => {
    dragging = false;
  };
  canvas.onkeydown = (e) => {
    if (busy || !image || el("motion-mode").value !== "brush") return;
    const steps = {
      ArrowLeft: [-0.025, 0],
      ArrowRight: [0.025, 0],
      ArrowUp: [0, -0.025],
      ArrowDown: [0, 0.025],
    };
    if (!steps[e.key]) return;
    e.preventDefault();
    const idx = e.shiftKey ? 0 : 2;
    brush[idx] = clamp(brush[idx] + steps[e.key][0]);
    brush[idx + 1] = clamp(brush[idx + 1] + steps[e.key][1]);
    sourcePreview();
  };

  async function poll(current) {
    if (job?.id !== current.id) return;
    const base = "/api/jobs/" + current.id;
    try {
      const res = await fetch(base, { cache: "no-store" });
      if (res.status === 404) {
        working(false);
        store.set("hermetica-animation", null);
        job = null;
        message("This saved animation is unavailable.", true);
        return;
      }
      if (!res.ok) throw Error();
      const state = await res.json();
      if (job?.id !== current.id) return;
      message(state.message, state.state === "error");
      el("motion-progress").value = state.progress;
      if (state.state === "error") {
        working(false);
        return;
      }
      if (state.state === "done") {
        working(false);
        canvas.hidden = true;
        player.hidden = false;
        player.removeAttribute("poster");
        player.src = base + "/files/animation?download=false";
        player.load();
        el("motion-caption").textContent = current.name;
        el("motion-label").textContent = "Your animation";
        el("motion-download").href = base + "/files/animation";
        el("motion-result").hidden = false;
        return;
      }
    } catch {
      message("Reconnecting to the local studio…");
    }
    setTimeout(() => poll(current), 1200);
  }
  form.onsubmit = async (e) => {
    e.preventDefault();
    if (busy) return;
    if (!photo) {
      message("Choose a photo or use the sample first.", true);
      return;
    }
    working(true);
    el("motion-result").hidden = true;
    el("motion-progress").value = 0;
    message("Saving the photo on your computer…");
    const body = new FormData();
    body.set("photo", photo, photo.name);
    body.set("motion", el("motion-mode").value);
    body.set("seconds", el("motion-length").value);
    body.set("quality", el("motion-quality").value);
    body.set("crop", el("motion-crop").value);
    body.set("waterline", String(Number(el("waterline").value) / 100));
    body.set(
      "brush",
      JSON.stringify([...brush, Number(el("brush-radius").value) / 100]),
    );
    try {
      const res = await fetch("/api/animations", { method: "POST", body });
      const data = await res.json();
      if (!res.ok)
        throw Error(data.detail || "The animation could not be submitted.");
      job = {
        id: data.id,
        name: photo.name.replace(/\.[^.]+$/, "") + " motion.mp4",
      };
      store.set("hermetica-animation", job);
      poll(job);
    } catch (err) {
      working(false);
      message(err.message, true);
    }
  };
  el("motion-to-film").onclick = async (e) => {
    const button = e.currentTarget;
    button.disabled = true;
    try {
      const res = await fetch(el("motion-download").href);
      if (!res.ok) throw Error("The animation could not be added.");
      add([new File([await res.blob()], job.name, { type: "video/mp4" })]);
      location.hash = "film";
      el("drop").focus();
    } catch (err) {
      message(err.message, true);
    } finally {
      button.disabled = false;
    }
  };
  controls();
  const prior = store.get("hermetica-animation");
  if (prior?.id && prior.name) {
    job = prior;
    working(true);
    poll(job);
  }
})();
