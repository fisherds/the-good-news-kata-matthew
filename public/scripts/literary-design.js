// Renders BibleProject literary-design units saved under /visuals/<id>.json
// (see tools/fetch_visuals.py) as plain HTML styled by styles/literary-design.css.
// Mirrors the bp-literary-design web component, so no external site is needed.
const LiteraryDesign = (() => {
  // Unit files live in ../visuals/ next to this script, wherever the site is served from.
  const VISUALS = new URL("../visuals/", document.currentScript.src);

  // "5:1" -> 5001; a bare "2" is resolved against the current chapter.
  function verseKey(chapter, verse) {
    return chapter * 1000 + verse;
  }

  function parseRef(ref, chapter) {
    const parts = ref.trim().split(":");
    return parts.length === 2
      ? verseKey(+parts[0], parseInt(parts[1]))
      : verseKey(chapter, parseInt(parts[0]));
  }

  // Leaf groups are the lines of the design.
  function leafGroups(doc) {
    return [...doc.getElementsByTagName("group")].filter(
      (g) => !g.getElementsByTagName("group").length
    );
  }

  // The genealogy (Matthew 1:1-17) also uses verse markers to count the 41
  // generations: most sit right against a name ("Abra’am¹") or end with a comma
  // ("41,"). Real verse markers start a line or follow a space.
  function isCounter(v) {
    const before = v.previousSibling;
    return v.getAttribute("number").endsWith(",") ||
      (before?.nodeType === Node.TEXT_NODE && /\S$/.test(before.textContent));
  }

  // Remove every line that holds no verse in [from, to]. Verse markers that go
  // backwards (e.g. the footnote-style 1..7 inside Matthew 4:23-24) are ignored.
  // firstLineOnly (a range ending "9a"): keep only the first line of the last verse.
  function sliceToRange(doc, startChapter, from, to, firstLineOnly) {
    let chapter = startChapter;
    let current = 0;
    let lastVerseLines = 0;
    for (const line of leafGroups(doc)) {
      const keys = [];
      if (current) keys.push(current);
      for (const v of line.getElementsByTagName("verse")) {
        if (isCounter(v)) continue;
        const n = v.getAttribute("number");
        if (n.includes(":")) chapter = +n.split(":")[0];
        const key = parseRef(n, chapter);
        // A few counters have a space before them ("Iekhonia ²⁸"); verses never jump ahead like that.
        if (current && !n.includes(":") && key > current + 3) continue;
        if (key > current) {
          current = key;
          keys.push(key);
        }
      }
      // A line that opens with a new verse does not belong to the previous one.
      const opensWithVerse = (() => {
        for (const child of line.childNodes) {
          if (child.nodeType === Node.ELEMENT_NODE) return child.tagName === "verse";
          if (child.textContent.trim()) return false;
        }
        return false;
      })();
      const lineKeys = opensWithVerse && keys.length > 1 ? keys.slice(1) : keys;
      if (!lineKeys.some((k) => k >= from && k <= to)) line.remove();
      else if (firstLineOnly && lineKeys.includes(to) && lastVerseLines++) line.remove();
    }
    // Drop containers that are now empty, then stray optbreaks.
    let removed = true;
    while (removed) {
      removed = false;
      for (const el of [...doc.querySelectorAll("group, para")]) {
        if (!el.getElementsByTagName("group").length && !el.textContent.trim()) {
          el.remove();
          removed = true;
        }
      }
    }
    for (const br of [...doc.getElementsByTagName("optbreak")]) {
      const prev = br.previousElementSibling;
      const next = br.nextElementSibling;
      if (!prev || !next || next.tagName === "optbreak") br.remove();
    }
  }

  function convert(node) {
    if (node.nodeType === Node.TEXT_NODE) {
      return document.createTextNode(node.textContent);
    }
    if (node.nodeType !== Node.ELEMENT_NODE) return null;
    const children = () => {
      const frag = document.createDocumentFragment();
      for (const child of node.childNodes) {
        const out = convert(child);
        if (out) frag.appendChild(out);
      }
      return frag;
    };
    const attr = (name) => node.getAttribute(name);
    let el;
    switch (node.tagName) {
      case "usx":
        el = document.createElement("div");
        el.className = "ld-body";
        el.appendChild(children());
        return el;
      case "para":
        el = document.createElement("div");
        el.className = "ld-para";
        el.appendChild(children());
        return el;
      case "group":
        el = document.createElement("div");
        el.className = "ld-group";
        for (const name of ["type", "indent"]) {
          if (attr(name)) el.dataset[name] = attr(name);
        }
        if (attr("title")) {
          const title = document.createElement("div");
          title.className = "ld-group-title";
          title.textContent = attr("title");
          el.appendChild(title);
        }
        if (attr("sidebar-value")) {
          const side = document.createElement("span");
          side.className = "ld-sidebar-value";
          side.textContent = attr("sidebar-value");
          el.appendChild(side);
        }
        el.appendChild(children());
        return el;
      case "verse":
        el = document.createElement("sup");
        el.className = "ld-verse";
        el.textContent = attr("number");
        return el;
      case "optbreak":
        el = document.createElement("div");
        el.className = "ld-optbreak";
        return el;
      case "char": {
        const variant = attr("mark-variant");
        const color = attr("mark-color");
        // <char style="bd"> (USX bold) with no highlight: bold text, for a word we want noticed.
        // <char style="add"> (USX translator's addition): a word English needs but the Greek
        // doesn't have, shown in light italics like the NASB.
        const plainTag = { bd: "strong", add: "em" }[attr("style")] || "span";
        el = document.createElement(variant || color ? "mark" : plainTag);
        if (!variant && !color && attr("style") === "add") el.className = "ld-add";
        if (variant || color) {
          // style="bd" on a highlight: heavier weight (highlights are already semi-bold),
          // for a highlighted word that carries a cross-reference.
          el.className = ["ld-mark", color, variant, attr("style") === "bd" && "bd"].filter(Boolean).join(" ");
        }
        el.appendChild(children());
        if (attr("word-original")) {
          const word = document.createElement("span");
          word.className = "ld-word-original";
          // word-gloss (ours): meanings shown after the Greek, e.g. "(καθαρίσθητι clean / pure)".
          const gloss = attr("word-gloss") ? " " + attr("word-gloss") : "";
          word.textContent = ` (${attr("word-original")}${gloss})`;
          el.appendChild(word);
        }
        return el;
      }
      case "note": {
        // Cross-reference (USX <note style="x" xref="ID">): a small ⓘ that opens a pop-up
        // with the evidence, from data/xrefs.json (tools/build_xrefs.py). Other notes stay hidden.
        if (attr("style") !== "x" || !attr("xref")) return null;
        el = document.createElement("button");
        el.type = "button";
        el.className = "ld-xref";
        el.dataset.xref = attr("xref");
        el.textContent = "i";
        const target = node.querySelector('char[style="xt"]');
        el.setAttribute("aria-label", `Cross-reference${target ? ": " + target.textContent : ""}`);
        return el;
      }
      default:
        return children();
    }
  }

  // "5:3–5:16" or "5:13" -> [from, to] verse keys. Ranges must give the chapter.
  function rangeKeys(range) {
    const [a, b] = range.split(/[–-]/);
    const from = parseRef(a, 0);
    const to = b ? parseRef(b, Math.floor(from / 1000)) : from;
    return [from, to];
  }

  // visuals: one { reference, title, caption, usx } or a list of consecutive units.
  // range: optional "5:1–5:2" or "5:13"; each unit is cut down to it.
  function render(visuals, range) {
    visuals = [].concat(visuals);
    const root = document.createElement("div");
    root.className = "ld";
    const ref = document.createElement("div");
    ref.className = "ld-reference";
    ref.textContent = range
      ? `${visuals[0].reference.replace(/\s[\d:–-]+$/, "")} ${range}`
      : visuals.map((v) => v.reference).join("; ");
    root.appendChild(ref);
    const credits = new Set();
    for (const visual of visuals) {
      const doc = new DOMParser().parseFromString(visual.usx, "text/xml");
      // Units without verse markers (e.g. Matthew 6:9-13) can't be sliced; show them whole.
      // So are units the range fully covers: the genealogy (1:1-17) also uses verse
      // markers to count generations (1-41), which slicing would mistake for verses.
      const [unitFrom, unitTo] = rangeKeys(visual.reference.match(/\d+:[\d:–-]+$/)[0]);
      // A unit loaded as "id@6:9a" brings its own range, which wins over the row's.
      const unitRange = visual.range || range;
      const [from, to] = unitRange ? rangeKeys(unitRange) : [0, 0];
      if (unitRange && doc.getElementsByTagName("verse").length && !(from <= unitFrom && unitTo <= to)) {
        const startChapter = +visual.reference.match(/(\d+):\d+/)[1];
        sliceToRange(doc, startChapter, from, to, /\da$/.test(unitRange));
        if (!doc.getElementsByTagName("group").length) continue;
      }
      root.appendChild(convert(doc.documentElement));
      // Captions read "<bp-cite>Matthew 5:3-12</bp-cite>. Translation and ..."; show each credit once.
      credits.add(
        visual.caption
          .replace(/^<bp-cite>.*?<\/bp-cite>\.?\s*/, "")
          .replace(/<[^>]+>/g, "")
          .replace(/[.\s]+$/, "")
      );
    }
    const caption = document.createElement("div");
    caption.className = "ld-caption";
    caption.textContent = [...credits].map((c) => c + ".").join(" ");
    root.appendChild(caption);
    return root;
  }

  // Loaded units by id, kept for the life of the page.
  const cache = new Map();
  let bundles = Promise.resolve();

  // Start fetching a book's bundle (e.g. "matthew") so later loads are instant.
  function preload(book) {
    bundles = bundles.then(async () => {
      try {
        const response = await fetch(new URL(`bundle-${book}.json`, VISUALS));
        if (!response.ok) return;
        for (const [id, visual] of Object.entries(await response.json())) {
          if (!cache.has(id)) cache.set(id, Promise.resolve(visual));
        }
      } catch (error) {
        // Fall back to fetching units one at a time.
      }
    });
    return bundles;
  }

  // "matthew-6-5-15@6:9a" loads the unit with its own range (here a lead-in line).
  async function load(unitId) {
    const [id, range] = unitId.split("@");
    if (range) return { ...(await load(id)), range };
    await bundles;
    if (!cache.has(unitId)) {
      cache.set(
        unitId,
        fetch(new URL(`${unitId}.json`, VISUALS)).then((response) => {
          if (!response.ok) throw new Error(`Could not load ${unitId}`);
          return response.json();
        })
      );
      cache.get(unitId).catch(() => cache.delete(unitId));
    }
    return cache.get(unitId);
  }

  // Cross-reference pop-up: one <dialog> for the page, filled from data/xrefs.json.
  const XREFS = new URL("../data/xrefs.json", VISUALS);
  let xrefs = null;
  let dialog = null;

  async function showXref(id) {
    xrefs = xrefs || fetch(XREFS, { cache: "no-cache" }).then((r) => r.json()).then((d) => new Map(d.xrefs.map((x) => [x.id, x])));
    let xref;
    try {
      xref = (await xrefs).get(id);
    } catch (error) {
      xrefs = null;
    }
    if (!xref) return;
    if (!dialog) {
      dialog = document.createElement("dialog");
      dialog.className = "ld-xref-modal";
      dialog.innerHTML =
        '<header><span class="ld-xref" aria-hidden="true">i</span><h2></h2>' +
        '<button class="close" type="button" aria-label="Close">×</button></header><div class="body"></div>';
      dialog.addEventListener("click", (e) => {
        if (e.target === dialog || e.target.closest(".close")) dialog.close();
      });
      document.body.appendChild(dialog);
    }
    dialog.querySelector("h2").textContent = xref.title;
    // The texts are our own generated HTML (escaped, with <strong>/<mark> only).
    // "intro" (optional) is commentary above the passages, "note" below them.
    dialog.querySelector(".body").innerHTML =
      (xref.intro ? `<div class="note intro">${xref.intro}</div>` : "") +
      xref.passages
        .map(
          (p) => p.note ? `<div class="note">${p.note}</div>` : // commentary between passages
            `<div class="passage"><div class="ref">${p.ref}</div>` +
            `<p class="en">${p.en}</p>` +
            `<div class="sources">${p.sources}</div></div>`
        )
        .join("") +
      (xref.note ? `<div class="note">${xref.note}</div>` : "");
    dialog.querySelector(".body").scrollTop = 0;
    if (!dialog.open) dialog.showModal();
  }

  document.addEventListener("click", (e) => {
    const button = e.target.closest?.("button.ld-xref[data-xref]");
    if (!button) return;
    e.stopPropagation();
    showXref(button.dataset.xref);
  }, true);

  return { render, load, preload, rangeKeys };
})();
