(() => {
  const byId = id => document.getElementById(id);
  const dialog = byId("photoSearch");
  const status = byId("photoStatus");
  const results = byId("photoResults");
  const buttons = [byId("takePhoto"), byId("pickPhoto")];
  let revision = 0;
  let library;
  function loadReader() {
    if (!library) {
      library = new Promise((resolve, reject) => {
        const script = document.createElement("script");
        script.src = "https://cdn.jsdelivr.net/npm/tesseract.js@5.1.1/dist/tesseract.min.js";
        script.onload = resolve;
        script.onerror = () => { script.remove(); library = null; reject(new Error("OCR download failed")); };
        document.head.append(script);
      });
    }
    return library;
  }

  function words(text) {
    return text.toLowerCase().replace(/face\s*(?:wash|cleanser)|facial cleanser/g, "facewash")
      .replace(/hair[ -]*fall/g, "hairfall").replace(/sun[ -]*(?:screen|block)/g, "sunscreen")
      .replace(/moisturi[sz](?:ing|er)/g, "moisturizer").match(/[a-z]{3,}/g) || [];
  }
  function matches(label) {
    const ignored = new Set(words("altos zordan herbals with and the for plus care herbal natural advanced daily skin hair anti new pack white beauty product"));
    const seen = new Set(words(label).filter(w => !ignored.has(w)));
    const types = ["shampoo","conditioner","cream","facewash","serum","sunscreen","toner","toothpaste","soap","oil","lotion","gel","powder","cleaner","moisturizer"];
    // Ingredient lines such as "tea tree oil" can appear on a shampoo bottle.
    const typeWords = new Set(words(label.replace(/(?:tea\s+tree|coconut|jojoba|almond|argan)\s+oil/gi, "")));
    const detected = types.filter(w => typeWords.has(w));
    const concerns = ["dandruff", "hairfall", "acne", "blemish", "wrinkle"];
    const ranked = catalogProducts.map(p => {
      const name = new Set(words(p.name).filter(w => !ignored.has(w)));
      const common = [...name].filter(w => seen.has(w));
      const sameType = detected.some(w => name.has(w));
      const concern = concerns.some(w => seen.has(w) && name.has(w));
      const score = common.length && (!detected.length || sameType || concern) ?
        common.length * 3 + common.length / name.size + Number(sameType) + (concern ? 6 : 0) : 0;
      return {p, score};
    }).filter(row => row.score > 0).sort((a,b) => b.score - a.score).slice(0,8);
    return ranked.filter(row => row.score >= ranked[0].score * 0.6);
  }

  async function scan(file) {
    const current = ++revision;
    const active = () => current === revision && dialog.open;
    results.replaceChildren();
    buttons.forEach(button => button.disabled = true);
    status.textContent = "Photo padh rahe hain… Pehli baar reader download hone mein thoda waqt lag sakta hai.";
    let worker;
    let bitmap;
    let timer;
    let reportWorkerError;
    const failure = new Promise((_, reject) => { reportWorkerError = reject; });
    const timeout = new Promise((_, reject) => {
      timer = setTimeout(() => reject(new Error("Timed out")), 90000);
    });
    async function read() {
      bitmap = await createImageBitmap(file);
      if (!active()) { bitmap.close(); return; }
      const scale = Math.min(1, 1800 / Math.max(bitmap.width, bitmap.height));
      const canvas = document.createElement("canvas");
      canvas.width = Math.max(1, Math.round(bitmap.width * scale));
      canvas.height = Math.max(1, Math.round(bitmap.height * scale));
      canvas.getContext("2d").drawImage(bitmap, 0, 0, canvas.width, canvas.height);
      bitmap.close();
      await loadReader();
      if (!active()) return;
      worker = await Tesseract.createWorker("eng", 1, {errorHandler: reportWorkerError, langPath:"https://cdn.jsdelivr.net/npm/@tesseract.js-data/eng@1.0.0/4.0.0_best_int"});
      if (!active()) { await worker.terminate(); worker = null; return; }
      await worker.setParameters({tessedit_pageseg_mode:"11"});
      const {data} = await worker.recognize(canvas);
      if (!active()) return;
      const rows = matches(data.text);
      status.textContent = rows.length ? "Label ke hisaab se milte-julte products" : "Match nahi mila. Front label ki kareeb se photo lein ya naam type karke khojein.";
      for (const {p} of rows) {
        const item = document.createElement("li");
        const link = document.createElement("a");
        link.href = "/products/" + p.slug;
        link.className = "flex items-center gap-2 py-2 border-b text-purple-700";
        const thumb = document.createElement("img");
        thumb.src = productThumbnail(p);
        thumb.alt = "";
        thumb.width = thumb.height = 44;
        thumb.style.objectFit = "contain";
        link.textContent = p.name + " · " + p.pack + " · ₹" + p.price;
        link.prepend(thumb);
        item.append(link);
        results.append(item);
      }
    }
    try { await Promise.race([read(), timeout, failure]); }
    catch {
      if (active()) status.textContent = "Photo padh nahi paaye. Internet check karein, JPG/PNG photo chunein ya product ka naam type karein.";
    } finally {
      clearTimeout(timer);
      if (active()) { revision++; buttons.forEach(button => button.disabled = false); }
      if (worker) await worker.terminate();
    }
  }
  byId("photoOpen").onclick = () => dialog.showModal();
  byId("photoClose").onclick = () => dialog.close();
  dialog.addEventListener("close", () => {
    revision++;
    results.replaceChildren();
    status.textContent = "";
    buttons.forEach(button => button.disabled = false);
  });
  ["cameraFile","galleryFile"].forEach((id, i) => {
    const input = byId(id);
    buttons[i].onclick = () => input.click();
    input.onchange = () => {
      const file = input.files[0];
      input.value = "";
      if (file) scan(file);
    };
  });
})();
