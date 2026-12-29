(() => {
  const cfg = window.FASTROLLER_COMMUNITY_CONFIG || {};
  const SUPABASE_URL = (cfg.SUPABASE_URL || "").trim();
  const SUPABASE_ANON_KEY = (cfg.SUPABASE_ANON_KEY || "").trim();
  const MAX_BYTES = 32768;
  const ALLOWED_TYPES = new Set([
    "button", "toggle", "slider", "panel", "touchpanel",
    "hud_rpm", "hud_gear", "hud_speed", "hud_drs", "hud_ers", "hud_pit"
  ]);

  const $ = (id) => document.getElementById(id);
  const setupBanner = $("setupBanner");
  const statusLine = $("statusLine");
  const grid = $("grid");
  const btnAuth = $("btnAuth");
  const btnUploadOpen = $("btnUploadOpen");
  const userChip = $("userChip");
  const userAvatar = $("userAvatar");
  const userName = $("userName");

  if (cfg.GITHUB_URL) $("githubLink").href = cfg.GITHUB_URL;

  let sb = null;
  let session = null;
  let myLikes = new Set();
  let parsedUpload = null;

  function validatePayload(raw) {
    if (!raw || typeof raw !== "object" || Array.isArray(raw)) {
      throw new Error("Invalid JSON layout root object.");
    }
    const items = raw.items;
    if (!Array.isArray(items) || items.length < 1 || items.length > 80) {
      throw new Error("Layout must contain between 1 and 80 items.");
    }
    const cleanItems = items.map((it) => {
      if (!it || typeof it !== "object") throw new Error("Invalid item entry.");
      const t = String(it.type || "button").toLowerCase();
      if (!ALLOWED_TYPES.has(t)) throw new Error("Unsupported control type: " + t);
      return {
        ...it,
        type: t,
        x: Math.max(-0.5, Math.min(1.5, Number(it.x) || 0)),
        y: Math.max(-0.5, Math.min(1.5, Number(it.y) || 0)),
        width: Math.max(0.03, Math.min(1.5, Number(it.width) || 0.12)),
        height: Math.max(0.03, Math.min(1.5, Number(it.height) || 0.16)),
        text: String(it.text || "").slice(0, 32),
      };
    });
    const out = {
      name: String(raw.name || "Custom Layout").trim().slice(0, 60),
      mode: ["joystick", "mouse", "absmouse", "slide"].includes(raw.mode) ? raw.mode : "joystick",
      steering: raw.steering === "gyro" ? "gyro" : "accel",
      horizontal: raw.horizontal !== false,
      gridX: 1,
      gridY: 1,
      width: 1280,
      height: 720,
      items: cleanItems,
    };
    const encoded = new TextEncoder().encode(JSON.stringify(out));
    if (encoded.length > MAX_BYTES) {
      throw new Error(`Layout exceeds 32 KB limit (${encoded.length} bytes).`);
    }
    return out;
  }

  function renderPreviewSvg(payload) {
    const horiz = payload?.horizontal !== false;
    const vw = horiz ? 480 : 270;
    const vh = horiz ? 270 : 480;
    const ns = "http://www.w3.org/2000/svg";
    const mk = (tag, attrs) => {
      const el = document.createElementNS(ns, tag);
      for (const [k, v] of Object.entries(attrs)) el.setAttribute(k, String(v));
      return el;
    };
    const svg = mk("svg", { viewBox: `0 0 ${vw} ${vh}`, preserveAspectRatio: "xMidYMid meet" });
    svg.appendChild(mk("rect", {
      x: 1, y: 1, width: vw - 2, height: vh - 2, rx: 12,
      fill: "#0d0d0f", stroke: "#43434e", "stroke-width": 2,
    }));

    const addLabel = (txt, cx, cy, mw, mh, color) => {
      const s = String(txt || "").trim();
      if (!s) return;
      let fs = Math.max(10, Math.min(24, mh * 0.42));
      const est = s.length * fs * 0.62;
      if (est > mw - 6 && est > 0) fs = Math.max(8, fs * ((mw - 6) / est));
      const tEl = mk("text", {
        x: cx, y: cy, fill: color,
        "font-size": fs.toFixed(1), "font-weight": "700",
        "font-family": "Segoe UI, system-ui, sans-serif",
        "text-anchor": "middle", "dominant-baseline": "central",
      });
      tEl.textContent = s.length > 10 ? s.slice(0, 10) : s;
      svg.appendChild(tEl);
    };

    for (const it of (payload?.items || [])) {
      const x = (Number(it.x) || 0) * vw;
      const y = (Number(it.y) || 0) * vh;
      const w = Math.max(10, (Number(it.width) || 0.1) * vw);
      const h = Math.max(10, (Number(it.height) || 0.12) * vh);
      const cx = x + w / 2;
      const cy = y + h / 2;
      const t = String(it.type || "");
      const pedal = Boolean(it.pedal);
      const ori = String(it.orientation || "both");
      const label = String(it.text || "").trim() || String(it.xbox || "").trim();

      if (t === "slider" && !pedal && ori === "both") {
        const r = Math.min(w, h) * 0.45;
        svg.appendChild(mk("circle", { cx, cy, r, fill: "#17171a", stroke: "#e4e4e7", "stroke-width": 2.2 }));
        svg.appendChild(mk("line", { x1: cx - r * 0.72, y1: cy, x2: cx + r * 0.72, y2: cy, stroke: "#2a2a30", "stroke-width": 1.6 }));
        svg.appendChild(mk("line", { x1: cx, y1: cy - r * 0.72, x2: cx, y2: cy + r * 0.72, stroke: "#2a2a30", "stroke-width": 1.6 }));
        const kr = Math.max(6, r * 0.30);
        svg.appendChild(mk("circle", { cx, cy, r: kr, fill: "#91919c" }));
        const ax = String(it.axisX || "").toUpperCase();
        if (ax === "LX" || ax === "RX") addLabel(ax === "LX" ? "LS" : "RS", cx, cy, kr * 2.2, kr * 1.8, "#0d0d0f");
      } else if (t === "panel") {
        svg.appendChild(mk("rect", { x, y, width: w, height: h, rx: 8, fill: "#17171a", stroke: "#e4e4e7", "stroke-width": 2 }));
        addLabel(label || "TOUCHPAD", cx, cy, w, h, "#91919c");
      } else if (t === "hud_rpm") {
        svg.appendChild(mk("rect", { x, y, width: w, height: h, rx: 4, fill: "#17171a", stroke: "#2a2a30" }));
        const dots = 10;
        const step = w / dots;
        const dr = Math.max(2.5, Math.min(h * 0.36, step * 0.30));
        for (let k = 0; k < dots; k++) {
          svg.appendChild(mk("circle", {
            cx: x + step * (k + 0.5), cy, r: dr,
            fill: k < 4 ? "#2ea86f" : (k < 8 ? "#c94a4a" : "#e4e4e7"),
          }));
        }
      } else if (t.startsWith("hud_")) {
        svg.appendChild(mk("rect", { x, y, width: w, height: h, rx: 5, fill: "#17171a", stroke: "#91919c", "stroke-width": 1.5 }));
        addLabel(label || "HUD", cx, cy, w, h, "#91919c");
      } else if (pedal) {
        svg.appendChild(mk("rect", { x, y, width: w, height: h, rx: 8, fill: "#17171a", stroke: "#e4e4e7", "stroke-width": 2.2 }));
        svg.appendChild(mk("rect", { x: cx - 4, y: y + h * 0.16, width: 8, height: h * 0.70, rx: 4, fill: "#43434e" }));
        addLabel(label || "PEDAL", cx, cy, w, h * 0.34, "#e4e4e7");
      } else {
        svg.appendChild(mk("rect", {
          x, y, width: w, height: h, rx: 8,
          fill: "#17171a",
          stroke: t === "toggle" ? "#e4e4e7" : "#91919c",
          "stroke-width": t === "toggle" ? 2.2 : 1.6,
        }));
        addLabel(label, cx, cy, w, h, "#e4e4e7");
      }
    }
    return svg;
  }

  function updateAuthUI() {
    if (session && session.user) {
      btnAuth.classList.add("hidden");
      userChip.classList.remove("hidden");
      btnUploadOpen.disabled = false;
      const meta = session.user.user_metadata || {};
      userName.textContent = meta.full_name || meta.name || "Player";
      if (meta.avatar_url) {
        userAvatar.src = meta.avatar_url;
        userAvatar.classList.remove("hidden");
      } else {
        userAvatar.classList.add("hidden");
      }
    } else {
      btnAuth.classList.remove("hidden");
      userChip.classList.add("hidden");
      btnUploadOpen.disabled = true;
      myLikes.clear();
    }
  }

  async function loadFeed() {
    if (!sb) return;
    statusLine.textContent = "Loading layouts...";
    const game = $("gameFilter").value;
    const sort = $("sortSelect").value;
    const q = $("searchInput").value.trim().toLowerCase();

    let query = sb.from("layouts_feed").select("*").limit(80);
    if (game !== "All") query = query.eq("game_tag", game);
    if (sort === "likes") query = query.order("likes_count", { ascending: false });
    else if (sort === "downloads") query = query.order("downloads", { ascending: false });
    else query = query.order("created_at", { ascending: false });

    const { data, error } = await query;
    if (error) {
      statusLine.textContent = "Failed to load layouts: " + error.message;
      return;
    }

    if (session?.user) {
      const { data: lk } = await sb.from("layout_likes").select("layout_id").eq("user_id", session.user.id);
      myLikes = new Set((lk || []).map((r) => r.layout_id));
    }

    const rows = (data || []).filter((r) => {
      if (!q) return true;
      return (
        String(r.name || "").toLowerCase().includes(q) ||
        String(r.description || "").toLowerCase().includes(q) ||
        String(r.author_name || "").toLowerCase().includes(q) ||
        String(r.game_tag || "").toLowerCase().includes(q)
      );
    });

    grid.innerHTML = "";
    statusLine.textContent = `${rows.length} layout${rows.length === 1 ? "" : "s"} found`;
    if (!rows.length) {
      const empty = document.createElement("p");
      empty.style.color = "var(--muted)";
      empty.textContent = "No matching layouts yet. Be the first to share one!";
      grid.appendChild(empty);
      return;
    }

    for (const row of rows) {
      const card = document.createElement("article");
      card.className = "card";

      const pbox = document.createElement("div");
      pbox.className = "preview-box";
      pbox.appendChild(renderPreviewSvg(row.payload));
      card.appendChild(pbox);

      const body = document.createElement("div");
      body.className = "card-body";

      const h3 = document.createElement("h3");
      h3.className = "card-title";
      h3.textContent = row.name;
      body.appendChild(h3);

      const meta = document.createElement("div");
      meta.className = "meta";
      for (const lbl of [row.game_tag, row.horizontal ? "Landscape" : "Portrait", row.steering === "gyro" ? "Gyro" : "Tilt", `by ${row.author_name}`]) {
        const span = document.createElement("span");
        span.className = "pill";
        span.textContent = lbl;
        meta.appendChild(span);
      }
      body.appendChild(meta);

      const desc = document.createElement("p");
      desc.className = "desc";
      desc.textContent = row.description || "No description provided.";
      body.appendChild(desc);

      const stats = document.createElement("div");
      stats.className = "stats";
      stats.textContent = `♥ ${row.likes_count || 0}   ↓ ${row.downloads || 0}`;
      body.appendChild(stats);

      const acts = document.createElement("div");
      acts.className = "card-actions";

      const btnDl = document.createElement("button");
      btnDl.className = "btn primary small";
      btnDl.textContent = "Download JSON";
      btnDl.onclick = async () => {
        const blob = new Blob([JSON.stringify(row.payload, null, 2)], { type: "application/json" });
        const url = URL.createObjectURL(blob);
        const a = document.createElement("a");
        a.href = url;
        a.download = `${String(row.name || "layout").replace(/[^a-zA-Z0-9_-]+/g, "_")}.json`;
        a.click();
        URL.revokeObjectURL(url);
        try { await sb.rpc("increment_downloads", { target_layout_id: row.id }); } catch {}
        loadFeed();
      };
      acts.appendChild(btnDl);

      const isLiked = myLikes.has(row.id);
      const btnLike = document.createElement("button");
      btnLike.className = "btn small" + (isLiked ? " liked" : "");
      btnLike.textContent = isLiked ? "♥ Liked" : "♡ Like";
      btnLike.onclick = async () => {
        if (!session?.user) {
          alert("Sign in with Google to like layouts.");
          return;
        }
        if (myLikes.has(row.id)) {
          await sb.from("layout_likes").delete().eq("layout_id", row.id).eq("user_id", session.user.id);
        } else {
          await sb.from("layout_likes").insert({ layout_id: row.id, user_id: session.user.id });
        }
        loadFeed();
      };
      acts.appendChild(btnLike);

      if (session?.user && session.user.id === row.author_id) {
        const btnDel = document.createElement("button");
        btnDel.className = "btn small danger";
        btnDel.textContent = "Delete";
        btnDel.onclick = async () => {
          if (!confirm(`Delete "${row.name}"?`)) return;
          const { error: delErr } = await sb.from("layouts").delete().eq("id", row.id);
          if (delErr) alert("Delete failed: " + delErr.message);
          else loadFeed();
        };
        acts.appendChild(btnDel);
      } else if (session?.user) {
        const btnRep = document.createElement("button");
        btnRep.className = "btn small ghost";
        btnRep.textContent = "Report";
        btnRep.onclick = async () => {
          const reason = prompt("Why are you reporting this layout?");
          if (!reason || reason.trim().length < 3) return;
          const { error: rErr } = await sb.from("layout_reports").insert({ layout_id: row.id, reason: reason.trim().slice(0, 300) });
          alert(rErr ? ("Report failed: " + rErr.message) : "Reported. Thank you!");
        };
        acts.appendChild(btnRep);
      }

      body.appendChild(acts);
      card.appendChild(body);
      grid.appendChild(card);
    }
  }

  function closeModal() {
    $("uploadModal").classList.add("hidden");
    $("uploadError").textContent = "";
    $("uploadForm").reset();
    $("uploadPreviewWrap").classList.add("hidden");
    $("uploadPreviewWrap").innerHTML = "";
    parsedUpload = null;
  }

  btnAuth.onclick = async () => {
    if (!sb) return;
    const { error } = await sb.auth.signInWithOAuth({
      provider: "google",
      options: { redirectTo: window.location.origin + window.location.pathname }
    });
    if (error) alert("Sign-in failed: " + error.message);
  };

  $("btnSignOut").onclick = async () => {
    if (!sb) return;
    await sb.auth.signOut();
  };

  $("btnRefresh").onclick = loadFeed;
  $("gameFilter").onchange = loadFeed;
  $("sortSelect").onchange = loadFeed;
  let searchTimer = null;
  $("searchInput").oninput = () => {
    clearTimeout(searchTimer);
    searchTimer = setTimeout(loadFeed, 200);
  };

  btnUploadOpen.onclick = () => $("uploadModal").classList.remove("hidden");
  $("btnUploadClose").onclick = closeModal;
  $("btnUploadCancel").onclick = closeModal;

  $("fileInput").onchange = async (ev) => {
    $("uploadError").textContent = "";
    parsedUpload = null;
    const file = ev.target.files?.[0];
    if (!file) return;
    try {
      if (file.size > MAX_BYTES) throw new Error("File is larger than 32 KB.");
      const raw = JSON.parse(await file.text());
      parsedUpload = validatePayload(raw);
      if (!$("inName").value) $("inName").value = parsedUpload.name;
      $("inOrient").value = String(parsedUpload.horizontal);
      const pw = $("uploadPreviewWrap");
      pw.innerHTML = "";
      pw.appendChild(renderPreviewSvg(parsedUpload));
      pw.classList.remove("hidden");
    } catch (e) {
      $("uploadError").textContent = e.message;
    }
  };

  $("uploadForm").onsubmit = async (ev) => {
    ev.preventDefault();
    if (!sb || !session?.user) return;
    if (!parsedUpload) {
      $("uploadError").textContent = "Please choose a valid Fastroller JSON layout file.";
      return;
    }
    const name = $("inName").value.trim();
    const payload = { ...parsedUpload, name, horizontal: $("inOrient").value === "true" };
    $("btnUploadSubmit").disabled = true;
    const { error } = await sb.from("layouts").insert({
      author_id: session.user.id,
      name,
      game_tag: $("inGame").value,
      mode: payload.mode,
      steering: payload.steering,
      horizontal: payload.horizontal,
      description: $("inDesc").value.trim(),
      payload,
    });
    $("btnUploadSubmit").disabled = false;
    if (error) {
      $("uploadError").textContent = error.message;
      return;
    }
    closeModal();
    loadFeed();
  };

  async function init() {
    if (!SUPABASE_URL || !SUPABASE_ANON_KEY) {
      setupBanner.classList.remove("hidden");
      statusLine.textContent = "Waiting for Supabase configuration.";
      btnAuth.disabled = true;
      return;
    }
    sb = window.supabase.createClient(SUPABASE_URL, SUPABASE_ANON_KEY, {
      auth: { flowType: "pkce", persistSession: true, autoRefreshToken: true }
    });
    const { data } = await sb.auth.getSession();
    session = data.session;
    updateAuthUI();
    sb.auth.onAuthStateChange((_event, nextSession) => {
      session = nextSession;
      updateAuthUI();
      loadFeed();
    });
    loadFeed();
  }

  init();
})();
