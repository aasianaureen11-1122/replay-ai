const skillsInput = document.getElementById("skills-input");
const replayBtn = document.getElementById("replay-btn");
const loadingState = document.getElementById("loading-state");
const loadingStep = document.getElementById("loading-step");
const loadingCounter = document.getElementById("loading-counter");
const progressFill = document.getElementById("progress-fill");
const retryStatus = document.getElementById("retry-status");
const errorBanner = document.getElementById("error-banner");
const resultsSection = document.getElementById("results");
const resultNotice = document.getElementById("result-notice");
const copyPitchBtn = document.getElementById("copy-pitch-btn");
const demoContainer = document.getElementById("demo-examples");

const DEMO_EXAMPLES = [
  {
    label: "Demo 1: Sewing & Tuition",
    text: "I used to sew custom clothes for neighbors for 6 years and taught evening school tuition to kids in my street."
  },
  {
    label: "Demo 2: Bank Clerk Returning",
    text: "I worked as a bank clerk for 10 years handling ledgers, Excel spreadsheets, and customer queries before taking a 4-year family break."
  },
  {
    label: "Demo 3: Retired Technician",
    text: "I retired after 15 years repairing home electronics, managing spare-parts inventory, and training junior apprentices in my workshop."
  }
];

function renderDemoButtons() {
  demoContainer.innerHTML = "";
  demoContainer.appendChild(createEl("span", "demo-label", "Try an example:"));

  DEMO_EXAMPLES.forEach((example) => {
    const btn = createEl("button", "demo-btn", example.label);
    btn.type = "button";
    btn.addEventListener("click", () => {
      clearError();
      skillsInput.value = example.text;
      skillsInput.focus();
    });
    demoContainer.appendChild(btn);
  });
}

function showError(message) {
  errorBanner.textContent = message;
  errorBanner.classList.remove("hidden");
}

function clearError() {
  errorBanner.textContent = "";
  errorBanner.classList.add("hidden");
}

function updateProgress(step, total, message) {
  const safeTotal = total || 5;
  const safeStep = Math.max(1, Math.min(step || 1, safeTotal));
  loadingCounter.textContent = `Step ${safeStep} of ${safeTotal}`;
  loadingStep.textContent = message || `Agent ${safeStep} of ${safeTotal} running...`;
  progressFill.style.width = `${Math.round((safeStep / safeTotal) * 100)}%`;
  retryStatus.classList.add("hidden");
  retryStatus.textContent = "";
}

function showRetryNotice(message) {
  retryStatus.textContent = message || "Model is busy — retrying shortly...";
  retryStatus.classList.remove("hidden");
}

function setLoading(isLoading) {
  replayBtn.disabled = isLoading;
  if (isLoading) {
    loadingState.classList.remove("hidden");
    updateProgress(1, 5, "Agent 1 of 5 running: Extracting your past skills...");
  } else {
    loadingState.classList.add("hidden");
    retryStatus.classList.add("hidden");
    retryStatus.textContent = "";
  }
}

function createEl(tag, className, text) {
  const el = document.createElement(tag);
  if (className) el.className = className;
  if (text !== undefined && text !== null) el.textContent = String(text);
  return el;
}

function renderSkills(skillsData) {
  document.getElementById("skills-summary").textContent = skillsData.summary || "";
  const grid = document.getElementById("skills-grid");
  grid.innerHTML = "";

  (skillsData.skills || []).forEach((skill) => {
    const card = createEl("div", "skill-chip");
    card.appendChild(createEl("div", "skill-chip-name", skill.name));
    const years = skill.years ? `${skill.years} yr${skill.years === 1 ? "" : "s"}` : "Experience";
    card.appendChild(
      createEl("div", "skill-chip-meta", `${skill.level || "Intermediate"} · ${years} · ${skill.category || "General"}`)
    );
    grid.appendChild(card);
  });
}

function renderOpportunities(opportunities, toolCalls) {
  const note = document.getElementById("tool-note");
  if (Array.isArray(toolCalls) && toolCalls.length > 0) {
    note.textContent = `Market demand checked via tool for: ${toolCalls.join(", ")}`;
  } else {
    note.textContent = "Ranked by skill fit, remote potential, and local relevance.";
  }

  const list = document.getElementById("opportunities-list");
  list.innerHTML = "";

  (opportunities || []).forEach((opp, index) => {
    const card = createEl("div", index === 0 ? "opp-card opp-top" : "opp-card");
    const topRow = createEl("div", "opp-top-row");
    const titlePrefix = index === 0 ? "Top Match · " : `#${index + 1} · `;
    topRow.appendChild(createEl("h3", "opp-title", `${titlePrefix}${opp.title}`));
    topRow.appendChild(createEl("span", "score-badge", `${opp.match_score || 0}% Match`));
    card.appendChild(topRow);

    const meta = createEl("div", "opp-meta");
    if (opp.type) meta.appendChild(createEl("span", "meta-pill", opp.type));
    if (opp.remote_or_local) meta.appendChild(createEl("span", "meta-pill", opp.remote_or_local));
    if (opp.demand_level) meta.appendChild(createEl("span", "meta-pill", `Demand: ${opp.demand_level}`));
    if (opp.estimated_income) meta.appendChild(createEl("span", "meta-pill", opp.estimated_income));
    card.appendChild(meta);

    card.appendChild(createEl("p", "opp-why", opp.why));
    list.appendChild(card);
  });
}

function renderGaps(gapAnalysis) {
  document.getElementById("gap-target-label").textContent =
    `Target Path: ${gapAnalysis.opportunity_title || "Top Match"}`;
  document.getElementById("readiness-summary").textContent =
    gapAnalysis.readiness_summary || "";

  const transferableList = document.getElementById("transferable-list");
  transferableList.innerHTML = "";
  (gapAnalysis.transferable_skills || []).forEach((item) => {
    const li = document.createElement("li");
    const strong = createEl("strong", "", `${item.old_skill}: `);
    li.appendChild(strong);
    li.appendChild(document.createTextNode(item.how_it_applies || ""));
    transferableList.appendChild(li);
  });

  const missingList = document.getElementById("missing-list");
  missingList.innerHTML = "";
  (gapAnalysis.missing_skills || []).forEach((item) => {
    const li = document.createElement("li");
    const strong = createEl("strong", "", `${item.skill} [${item.priority || "Medium"}]: `);
    li.appendChild(strong);
    li.appendChild(document.createTextNode(item.why_needed || ""));
    missingList.appendChild(li);
  });
}

function renderRoadmap(roadmap) {
  const milestoneBox = document.getElementById("day-30-milestone");
  milestoneBox.innerHTML = "";
  milestoneBox.appendChild(createEl("strong", "", "Day 30 Milestone: "));
  milestoneBox.appendChild(document.createTextNode(roadmap.day_30_milestone || ""));

  const grid = document.getElementById("roadmap-grid");
  grid.innerHTML = "";

  (roadmap.weeks || []).forEach((wk) => {
    const card = createEl("div", "week-card");
    card.appendChild(createEl("div", "week-label", `Week ${wk.week || ""}`));
    card.appendChild(createEl("h3", "", wk.title || ""));
    card.appendChild(createEl("p", "week-goal", wk.goal || ""));

    card.appendChild(createEl("div", "week-subhead", "Action Steps"));
    const actionsUl = document.createElement("ul");
    (wk.actions || []).forEach((act) => {
      actionsUl.appendChild(createEl("li", "", act));
    });
    card.appendChild(actionsUl);

    card.appendChild(createEl("div", "week-subhead", "Free Resource Types"));
    const resUl = document.createElement("ul");
    (wk.free_resources || []).forEach((res) => {
      resUl.appendChild(createEl("li", "", res));
    });
    card.appendChild(resUl);

    grid.appendChild(card);
  });
}

function renderPitch(pitch) {
  document.getElementById("pitch-headline").textContent = pitch.headline || "";
  document.getElementById("resume-summary").textContent = pitch.resume_summary || "";

  const ol = document.getElementById("elevator-pitch");
  ol.innerHTML = "";
  (pitch.elevator_pitch || []).forEach((line) => {
    ol.appendChild(createEl("li", "", line));
  });
}

function renderAll(data) {
  if (data.demo_fallback) {
    resultNotice.textContent =
      "Loaded pre-saved demo results because the AI service is currently busy.";
    resultNotice.classList.remove("hidden");
  } else if (data.cached) {
    resultNotice.textContent = "Instant result loaded from in-memory cache.";
    resultNotice.classList.remove("hidden");
  } else {
    resultNotice.classList.add("hidden");
    resultNotice.textContent = "";
  }

  renderSkills(data.skills_data || {});
  renderOpportunities(data.opportunities || [], data.tool_calls_used || []);
  renderGaps(data.gap_analysis || {});
  renderRoadmap(data.roadmap || {});
  renderPitch(data.pitch || {});
  resultsSection.classList.remove("hidden");
  resultsSection.scrollIntoView({ behavior: "smooth", block: "start" });
}

async function handleReplay() {
  clearError();
  const text = skillsInput.value.trim();
  if (!text) {
    showError("Please describe your past skills or experience before clicking Replay.");
    skillsInput.focus();
    return;
  }

  setLoading(true);
  resultsSection.classList.add("hidden");

  try {
    const response = await fetch("/run-stream", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text })
    });

    if (!response.ok || !response.body) {
      const errData = await response.json().catch(() => ({}));
      throw new Error(errData.error || `Request failed (${response.status}). Please try again.`);
    }

    const reader = response.body.getReader();
    const decoder = new TextDecoder();
    let buffer = "";
    let finalResult = null;

    while (true) {
      const { value, done } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });

      const lines = buffer.split("\n");
      buffer = lines.pop() || "";

      for (const line of lines) {
        if (!line.trim()) continue;
        const evt = JSON.parse(line);
        if (evt.type === "progress") {
          updateProgress(evt.step, evt.total, evt.message);
        } else if (evt.type === "retry") {
          showRetryNotice(evt.message);
        } else if (evt.type === "error") {
          throw new Error(evt.error || "Something went wrong. Please try again.");
        } else if (evt.type === "result") {
          finalResult = evt.data;
        }
      }
    }

    if (buffer.trim()) {
      const evt = JSON.parse(buffer);
      if (evt.type === "error") {
        throw new Error(evt.error || "Something went wrong. Please try again.");
      }
      if (evt.type === "result") {
        finalResult = evt.data;
      }
    }

    if (!finalResult) {
      throw new Error("Did not receive a complete result. Please try again.");
    }
    renderAll(finalResult);
  } catch (err) {
    if (err instanceof TypeError) {
      showError("Could not connect to the RePlay AI server. Please check that it is running and try again.");
    } else {
      showError(err.message || "Something went wrong. Please try again.");
    }
  } finally {
    setLoading(false);
  }
}

copyPitchBtn.addEventListener("click", async () => {
  const headline = document.getElementById("pitch-headline").textContent;
  const summary = document.getElementById("resume-summary").textContent;
  const lines = Array.from(document.querySelectorAll("#elevator-pitch li"))
    .map((li) => li.textContent)
    .join("\n");
  const fullText = `${headline}\n\n${summary}\n\n${lines}`.trim();
  try {
    await navigator.clipboard.writeText(fullText);
    copyPitchBtn.textContent = "Copied!";
    setTimeout(() => {
      copyPitchBtn.textContent = "Copy pitch";
    }, 1800);
  } catch {
    copyPitchBtn.textContent = "Copy failed";
  }
});

renderDemoButtons();
replayBtn.addEventListener("click", handleReplay);
