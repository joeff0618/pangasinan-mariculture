const tabGlossary = document.getElementById("tab-glossary");
const tabTranslator = document.getElementById("tab-translator");
const panelGlossary = document.getElementById("panel-glossary");
const panelTranslator = document.getElementById("panel-translator");

const glossarySearch = document.getElementById("glossary-search");
const btnResetFilters = document.getElementById("btn-reset-filters");
const categoryFiltersEl = document.getElementById("category-filters");
const glossaryCountEl = document.getElementById("glossary-count");
const enSamplesEl = document.getElementById("en-samples");
const pagSamplesEl = document.getElementById("pag-samples");

const enTextarea = document.getElementById("en-text");
const pagTextarea = document.getElementById("pag-text");
const btnClear = document.getElementById("btn-clear");
const statusText = document.getElementById("status-text");
const analysisOutput = document.getElementById("analysis-output");

let debounceTimer = null;
let glossaryData = { categories: [], english: [], pangasinense: [] };
let activeCategory = "all";
let searchQuery = "";

// -------------------------
// Tab Navigation
// -------------------------
function switchTab(tabName) {
  const isGlossary = tabName !== "translator";

  tabGlossary.classList.toggle("active", isGlossary);
  tabGlossary.setAttribute("aria-selected", String(isGlossary));
  panelGlossary.hidden = !isGlossary;

  tabTranslator.classList.toggle("active", !isGlossary);
  tabTranslator.setAttribute("aria-selected", String(!isGlossary));
  panelTranslator.hidden = isGlossary;

  const hash = isGlossary ? "#glossary" : "#translator";
  if (window.location.hash !== hash) {
    history.replaceState(null, "", hash);
  }
}

tabGlossary.addEventListener("click", () => switchTab("glossary"));
tabTranslator.addEventListener("click", () => switchTab("translator"));

window.addEventListener("hashchange", () => {
  switchTab(window.location.hash === "#translator" ? "translator" : "glossary");
});

// -------------------------
// Translator Logic
// -------------------------
async function runTranslation(source, target) {
  const inputEl = source === "en" ? enTextarea : pagTextarea;
  const outputEl = source === "en" ? pagTextarea : enTextarea;
  const text = inputEl.value.trim();

  if (!text) {
    outputEl.value = "";
    statusText.textContent = "Type in either box or select a term from the Glossary tab.";
    analysisOutput.textContent = "No translation run yet.";
    return;
  }

  statusText.textContent = "Translating...";
  try {
    const response = await fetch("/api/translate", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text, source, target }),
    });
    const data = await response.json();

    if (!response.ok) {
      statusText.textContent = `Error: ${data.error || response.statusText}`;
      return;
    }

    outputEl.value = data.translation || "";
    statusText.textContent = `Translated (${data.direction}, method: ${data.method}).`;
    analysisOutput.textContent = formatAnalysis(data);
  } catch (err) {
    statusText.textContent = `Request failed: ${err.message}`;
  }
}

function formatAnalysis(data) {
  if (!data.tokens || data.tokens.length === 0) {
    return "No tokens analyzed.";
  }

  return data.tokens
    .map((t) => {
      let line = `[${t.token}] (${t.status} | POS: ${t.pos}) -> ${t.primary_translation || "NOT FOUND"}`;
      if (t.meanings && t.meanings.length > 1) {
        line += `\n    All matches: ${t.meanings.join("; ")}`;
      }
      if (t.morphology && t.morphology.length > 0) {
        const morphLines = t.morphology.map(
          (m) => `root="${m.root}", affix="${m.affix}", pos="${m.pos}", meaning="${m.root_meaning}"`
        );
        line += `\n    Morphology: ${morphLines.join(" | ")}`;
      }
      return line;
    })
    .join("\n");
}

function scheduleTranslate(source, target) {
  clearTimeout(debounceTimer);
  debounceTimer = setTimeout(() => runTranslation(source, target), 250);
}

enTextarea.addEventListener("input", () => scheduleTranslate("en", "pag"));
pagTextarea.addEventListener("input", () => scheduleTranslate("pag", "en"));

btnClear.addEventListener("click", () => {
  enTextarea.value = "";
  pagTextarea.value = "";
  statusText.textContent = "Cleared.";
  analysisOutput.textContent = "No translation run yet.";
});

// -------------------------
// Glossary Filtering & Search
// -------------------------
function normalizeText(value) {
  return String(value || "")
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .toLowerCase();
}

function filterItems(items) {
  const normQuery = normalizeText(searchQuery.trim());
  return items.filter((item) => {
    if (activeCategory !== "all" && item.category_id !== activeCategory) {
      return false;
    }
    if (!normQuery) {
      return true;
    }
    const haystack = normalizeText(
      `${item.word} ${item.description} ${item.category}`
    );
    return haystack.includes(normQuery);
  });
}

function renderCategoryPills() {
  categoryFiltersEl.innerHTML = "";

  const allCategories = [
    { id: "all", label: "All" },
    ...(glossaryData.categories || []),
  ];

  allCategories.forEach((cat) => {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = `pill-btn${activeCategory === cat.id ? " active" : ""}`;
    btn.textContent = cat.label;
    btn.setAttribute("aria-pressed", String(activeCategory === cat.id));
    btn.addEventListener("click", () => {
      activeCategory = cat.id;
      renderCategoryPills();
      renderGlossary();
    });
    categoryFiltersEl.appendChild(btn);
  });
}

function renderColumn(container, items, sourceLang, targetLang) {
  container.innerHTML = "";

  if (items.length === 0) {
    const empty = document.createElement("div");
    empty.className = "empty-state";
    empty.textContent = "No matching terms.";
    container.appendChild(empty);
    return;
  }

  items.forEach((item) => {
    const card = document.createElement("div");
    card.className = "sample-item";

    const row = document.createElement("div");
    row.className = "sample-word-row";

    const wordBtn = document.createElement("button");
    wordBtn.type = "button";
    wordBtn.className = "sample-word-btn";
    wordBtn.textContent = item.word;
    wordBtn.title = "Open in Translator";
    wordBtn.addEventListener("click", () => {
      switchTab("translator");
      if (sourceLang === "en") {
        enTextarea.value = item.word;
      } else {
        pagTextarea.value = item.word;
      }
      runTranslation(sourceLang, targetLang);
      window.scrollTo({ top: 0, behavior: "smooth" });
    });

    const cat = document.createElement("span");
    cat.className = "sample-category";
    cat.textContent = item.category || "";

    row.appendChild(wordBtn);
    row.appendChild(cat);

    const desc = document.createElement("p");
    desc.className = "sample-desc";
    desc.textContent = item.description;

    card.appendChild(row);
    card.appendChild(desc);
    container.appendChild(card);
  });
}

function renderGlossary() {
  const filteredEn = filterItems(glossaryData.english || []);
  const filteredPag = filterItems(glossaryData.pangasinense || []);

  renderColumn(enSamplesEl, filteredEn, "en", "pag");
  renderColumn(pagSamplesEl, filteredPag, "pag", "en");

  const isFiltered = activeCategory !== "all" || searchQuery.trim() !== "";
  btnResetFilters.hidden = !isFiltered;

  glossaryCountEl.textContent = `Showing ${filteredEn.length} English · ${filteredPag.length} Pangasinense terms`;
}

glossarySearch.addEventListener("input", () => {
  searchQuery = glossarySearch.value;
  renderGlossary();
});

btnResetFilters.addEventListener("click", () => {
  activeCategory = "all";
  searchQuery = "";
  glossarySearch.value = "";
  renderCategoryPills();
  renderGlossary();
});

async function loadGlossary() {
  try {
    const response = await fetch("/api/samples");
    glossaryData = await response.json();
    renderCategoryPills();
    renderGlossary();
  } catch (err) {
    enSamplesEl.textContent = `Failed to load glossary: ${err.message}`;
    pagSamplesEl.textContent = `Failed to load glossary: ${err.message}`;
  }
}

// Initial state: Glossary is the main page unless URL hash specifies #translator
switchTab(window.location.hash === "#translator" ? "translator" : "glossary");
loadGlossary();
