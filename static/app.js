/* ═══════════════════════════════════════════════════════════════════════════
   NutriGuide AI — Frontend Application Logic
   Chat, Dashboard, BMI, Meal Plan, Meal Analyser, Family Profiles
   ═══════════════════════════════════════════════════════════════════════════ */

"use strict";

// ─────────────────────────────────────────────────────────────────────────────
// State
// ─────────────────────────────────────────────────────────────────────────────
let familyMembers = [];
let isGenerating  = false;

// ─────────────────────────────────────────────────────────────────────────────
// Init
// ─────────────────────────────────────────────────────────────────────────────
document.addEventListener("DOMContentLoaded", () => {
  initTheme();
  checkHealth();
  autoResizeTextarea();
  loadFamilyFromStorage();
});

// ─────────────────────────────────────────────────────────────────────────────
// Theme
// ─────────────────────────────────────────────────────────────────────────────
function initTheme() {
  const saved = localStorage.getItem("nutriguide-theme") || "light";
  setTheme(saved);
}

function setTheme(theme) {
  document.documentElement.setAttribute("data-theme", theme);
  localStorage.setItem("nutriguide-theme", theme);
  const icon = document.getElementById("themeIcon");
  if (icon) icon.className = theme === "dark" ? "bi bi-sun-fill" : "bi bi-moon-fill";
}

document.getElementById("themeToggle")?.addEventListener("click", () => {
  const current = document.documentElement.getAttribute("data-theme");
  setTheme(current === "dark" ? "light" : "dark");
});

// ─────────────────────────────────────────────────────────────────────────────
// Health check
// ─────────────────────────────────────────────────────────────────────────────
async function checkHealth() {
  try {
    const res = await fetch("/api/health");
    const dot = document.getElementById("statusDot");
    if (res.ok) {
      dot?.classList.remove("offline");
      dot?.setAttribute("title", "AI online");
    } else {
      dot?.classList.add("offline");
    }
  } catch {
    document.getElementById("statusDot")?.classList.add("offline");
  }
}

// ─────────────────────────────────────────────────────────────────────────────
// Auto-resize textarea
// ─────────────────────────────────────────────────────────────────────────────
function autoResizeTextarea() {
  const ta = document.getElementById("chatInput");
  if (!ta) return;
  ta.addEventListener("input", () => {
    ta.style.height = "auto";
    ta.style.height = Math.min(ta.scrollHeight, 120) + "px";
  });
}

// ─────────────────────────────────────────────────────────────────────────────
// Chat
// ─────────────────────────────────────────────────────────────────────────────
function handleChatKey(e) {
  if (e.key === "Enter" && !e.shiftKey) {
    e.preventDefault();
    sendMessage();
  }
}

function sendSuggestion(btn) {
  const text = btn.textContent.replace(/^[\p{Emoji}\s]+/u, "").trim();
  document.getElementById("chatInput").value = text;
  // Hide suggestions after first use
  document.getElementById("chatSuggestions").style.display = "none";
  sendMessage();
}

async function sendMessage() {
  const input = document.getElementById("chatInput");
  const msg   = input.value.trim();
  if (!msg || isGenerating) return;

  isGenerating = true;
  appendMessage("user", msg);
  input.value = "";
  input.style.height = "auto";

  // Hide suggestions once chat starts
  document.getElementById("chatSuggestions").style.display = "none";

  // Show typing indicator
  const typing = document.getElementById("typingIndicator");
  typing.classList.remove("d-none");
  scrollChatBottom();

  const sendBtn = document.getElementById("sendBtn");
  sendBtn.disabled = true;

  try {
    const res  = await fetch("/api/chat", {
      method:  "POST",
      headers: { "Content-Type": "application/json" },
      body:    JSON.stringify({ message: msg }),
    });
    const data = await res.json();

    if (data.error) {
      appendMessage("assistant", "⚠️ " + data.error);
    } else {
      appendMessage("assistant", data.reply);
    }
  } catch (err) {
    appendMessage("assistant", "⚠️ Network error. Please check your connection and try again.");
  } finally {
    typing.classList.add("d-none");
    sendBtn.disabled = false;
    isGenerating     = false;
    scrollChatBottom();
  }
}

function appendMessage(role, text) {
  const container = document.getElementById("chatMessages");
  const div       = document.createElement("div");
  div.className   = `message ${role === "user" ? "user-msg" : "assistant-msg"}`;

  const avatar = document.createElement("div");
  avatar.className = "msg-avatar";
  avatar.textContent = role === "user" ? "👤" : "🥗";

  const bubble = document.createElement("div");
  bubble.className = "msg-bubble";
  bubble.innerHTML = formatAIText(text);

  div.appendChild(avatar);
  div.appendChild(bubble);
  container.appendChild(div);
  scrollChatBottom();
}

function scrollChatBottom() {
  const el = document.getElementById("chatMessages");
  if (el) el.scrollTop = el.scrollHeight;
}

async function clearChat() {
  try {
    await fetch("/api/clear_chat", { method: "POST" });
  } catch {}
  const container = document.getElementById("chatMessages");
  container.innerHTML = `
    <div class="message assistant-msg">
      <div class="msg-avatar">🥗</div>
      <div class="msg-bubble">
        <p>Chat cleared! 🌿 How can I help you with your nutrition today?</p>
      </div>
    </div>`;
  document.getElementById("chatSuggestions").style.display = "";
}

// ─────────────────────────────────────────────────────────────────────────────
// Dashboard
// ─────────────────────────────────────────────────────────────────────────────
async function computeDashboard() {
  const weight   = parseFloat(document.getElementById("dashWeight").value);
  const height   = parseFloat(document.getElementById("dashHeight").value);
  const age      = parseInt(document.getElementById("dashAge").value);
  const gender   = document.getElementById("dashGender").value;
  const activity = document.getElementById("dashActivity").value;

  if (!weight || !height || !age) {
    showToast("Please fill in all fields.", "warning");
    return;
  }

  try {
    const res  = await fetch("/api/tdee", {
      method:  "POST",
      headers: { "Content-Type": "application/json" },
      body:    JSON.stringify({ weight, height, age, gender, activity }),
    });
    const data = await res.json();
    if (data.error) { showToast(data.error, "danger"); return; }

    document.getElementById("statBMR").textContent  = data.bmr.toLocaleString();
    document.getElementById("statTDEE").textContent = data.tdee.toLocaleString();
    document.getElementById("statLose").textContent = data.weight_loss.toLocaleString();
    document.getElementById("statGain").textContent = data.weight_gain.toLocaleString();

    // Macro bars (animate)
    const total = data.protein_g + data.carbs_g + data.fat_g;
    animateMacroBar("barProtein", "valProtein", data.protein_g, total, "g protein");
    animateMacroBar("barCarbs",   "valCarbs",   data.carbs_g,   total, "g carbs");
    animateMacroBar("barFat",     "valFat",     data.fat_g,     total, "g fat");

    document.getElementById("dashResults").classList.remove("d-none");
    document.getElementById("dashPlaceholder").classList.add("d-none");
  } catch (err) {
    showToast("Failed to calculate. Check connection.", "danger");
  }
}

function animateMacroBar(barId, valId, grams, total, label) {
  const pct = Math.min((grams / total) * 100, 100);
  const bar = document.getElementById(barId);
  const val = document.getElementById(valId);
  if (bar) { bar.style.width = "0"; setTimeout(() => (bar.style.width = pct + "%"), 50); }
  if (val) val.textContent = grams + "g";
}

// ─────────────────────────────────────────────────────────────────────────────
// BMI Calculator
// ─────────────────────────────────────────────────────────────────────────────
async function computeBMI() {
  const weight = parseFloat(document.getElementById("bmiWeight").value);
  const height = parseFloat(document.getElementById("bmiHeight").value);

  if (!weight || !height) { showToast("Enter weight and height.", "warning"); return; }

  try {
    const res  = await fetch("/api/bmi", {
      method:  "POST",
      headers: { "Content-Type": "application/json" },
      body:    JSON.stringify({ weight, height }),
    });
    const data = await res.json();
    if (data.error) { showToast(data.error, "danger"); return; }

    // Update gauge needle: BMI 10–40 mapped to -90°..+90°
    const angle   = Math.min(Math.max((data.bmi - 10) / 30 * 180 - 90, -90), 90);
    const needle  = document.getElementById("bmiNeedle");
    if (needle) needle.setAttribute("transform", `rotate(${angle},100,100)`);

    const valText = document.getElementById("bmiValueText");
    if (valText) valText.textContent = data.bmi;

    const catEl = document.getElementById("bmiCategory");
    if (catEl) { catEl.textContent = data.category; catEl.style.color = data.color; }

    const ideaEl = document.getElementById("bmiIdealRange");
    if (ideaEl) ideaEl.textContent = `Ideal weight: ${data.ideal_weight_range}`;

  } catch {
    showToast("Failed to calculate BMI.", "danger");
  }
}

// ─────────────────────────────────────────────────────────────────────────────
// Meal Plan Generator
// ─────────────────────────────────────────────────────────────────────────────
async function generateMealPlan() {
  const name     = document.getElementById("mealName").value.trim() || "You";
  const age      = parseInt(document.getElementById("mealAge").value)    || 30;
  const calories = parseInt(document.getElementById("mealCal").value)    || 2000;
  const goal     = document.getElementById("mealGoal").value;
  const diet     = document.getElementById("mealDiet").value;
  const medical  = document.getElementById("mealMedical").value.trim() || "none";

  const btn = document.getElementById("generatePlanBtn");
  btn.disabled = true;
  btn.innerHTML = '<span class="spinner-border spinner-border-sm me-2"></span>Generating…';

  document.getElementById("mealPlanPlaceholder").classList.add("d-none");
  document.getElementById("mealPlanContent").classList.add("d-none");
  document.getElementById("mealLoader").classList.remove("d-none");

  try {
    const res  = await fetch("/api/generate_meal_plan", {
      method:  "POST",
      headers: { "Content-Type": "application/json" },
      body:    JSON.stringify({ name, age, goal, diet_type: diet, target_calories: calories, medical_conditions: medical }),
    });
    const data = await res.json();

    document.getElementById("mealLoader").classList.add("d-none");

    if (data.error) {
      showToast(data.error, "danger");
      document.getElementById("mealPlanPlaceholder").classList.remove("d-none");
    } else {
      const content = document.getElementById("mealPlanContent");
      content.innerHTML = `<div class="ai-output">${formatAIText(data.meal_plan)}</div>`;
      content.classList.remove("d-none");
    }
  } catch {
    document.getElementById("mealLoader").classList.add("d-none");
    document.getElementById("mealPlanPlaceholder").classList.remove("d-none");
    showToast("Failed to generate meal plan.", "danger");
  } finally {
    btn.disabled = false;
    btn.innerHTML = '<i class="bi bi-magic me-2"></i>Generate Plan';
  }
}

// ─────────────────────────────────────────────────────────────────────────────
// Meal Analyser
// ─────────────────────────────────────────────────────────────────────────────
function pickMeal(text) {
  document.getElementById("analyzeInput").value = text;
}

async function analyzeMeal() {
  const desc = document.getElementById("analyzeInput").value.trim();
  if (!desc) { showToast("Please describe your meal first.", "warning"); return; }

  const btn = document.getElementById("analyzeBtn");
  btn.disabled = true;
  btn.innerHTML = '<span class="spinner-border spinner-border-sm me-2"></span>Analysing…';

  document.getElementById("analyzeResult").classList.add("d-none");
  document.getElementById("analyzeLoader").classList.remove("d-none");

  try {
    const res  = await fetch("/api/analyze_meal", {
      method:  "POST",
      headers: { "Content-Type": "application/json" },
      body:    JSON.stringify({ meal_description: desc }),
    });
    const data = await res.json();
    document.getElementById("analyzeLoader").classList.add("d-none");

    if (data.error) {
      showToast(data.error, "danger");
    } else {
      const el = document.getElementById("analyzeContent");
      el.innerHTML = `<div class="ai-output">${formatAIText(data.analysis)}</div>`;
      document.getElementById("analyzeResult").classList.remove("d-none");
    }
  } catch {
    document.getElementById("analyzeLoader").classList.add("d-none");
    showToast("Failed to analyse meal.", "danger");
  } finally {
    btn.disabled = false;
    btn.innerHTML = '<i class="bi bi-search me-2"></i>Analyse Meal';
  }
}

// ─────────────────────────────────────────────────────────────────────────────
// Family Profile
// ─────────────────────────────────────────────────────────────────────────────
const AVATARS = ["👨","👩","👦","👧","👴","👵","🧑","👶"];

function addFamilyMember() {
  const name         = document.getElementById("fName").value.trim();
  const age          = parseInt(document.getElementById("fAge").value);
  const gender       = document.getElementById("fGender").value;
  const goal         = document.getElementById("fGoal").value;
  const restrictions = document.getElementById("fRestrictions").value.trim();

  if (!name || !age) { showToast("Name and age are required.", "warning"); return; }
  if (familyMembers.length >= 8) { showToast("Maximum 8 family members.", "warning"); return; }

  const member = { id: Date.now(), name, age, gender, goal, restrictions };
  familyMembers.push(member);
  saveFamilyToStorage();
  renderFamilyMembers();
  clearFamilyForm();
  showToast(`${name} added to family profile! 🎉`);
}

function removeFamilyMember(id) {
  familyMembers = familyMembers.filter(m => m.id !== id);
  saveFamilyToStorage();
  renderFamilyMembers();
}

function renderFamilyMembers() {
  const list = document.getElementById("familyMembersList");
  const btn  = document.getElementById("familyPlanBtn");
  const noMsg = document.getElementById("noMembersMsg");

  if (familyMembers.length === 0) {
    list.innerHTML = "";
    list.appendChild(noMsg || createNoMembersEl());
    btn.disabled = true;
    return;
  }

  list.innerHTML = familyMembers.map((m, i) => `
    <div class="col-sm-6">
      <div class="member-card">
        <div class="member-avatar">${AVATARS[i % AVATARS.length]}</div>
        <div class="member-info">
          <div class="member-name">${escHtml(m.name)}</div>
          <div class="member-details">
            Age ${m.age} · ${capitalize(m.gender)} · ${escHtml(m.goal)}
            ${m.restrictions ? `<br/>⚠️ ${escHtml(m.restrictions)}` : ""}
          </div>
        </div>
        <button class="remove-member" onclick="removeFamilyMember(${m.id})" title="Remove">
          <i class="bi bi-x-circle"></i>
        </button>
      </div>
    </div>
  `).join("");
  btn.disabled = false;
}

function createNoMembersEl() {
  const d = document.createElement("div");
  d.id = "noMembersMsg";
  d.className = "col-12 text-center muted-placeholder p-4";
  d.innerHTML = '<i class="bi bi-people fs-1 d-block mb-2"></i>No family members added yet.';
  return d;
}

function clearFamilyForm() {
  ["fName","fAge","fRestrictions"].forEach(id => { const el = document.getElementById(id); if (el) el.value = ""; });
}

async function generateFamilyPlan() {
  if (!familyMembers.length) { showToast("Add family members first.", "warning"); return; }

  const btn = document.getElementById("familyPlanBtn");
  btn.disabled = true;
  btn.innerHTML = '<span class="spinner-border spinner-border-sm me-2"></span>Generating…';

  document.getElementById("familyPlanResult").classList.add("d-none");
  document.getElementById("familyLoader").classList.remove("d-none");

  try {
    const res  = await fetch("/api/family_nutrition", {
      method:  "POST",
      headers: { "Content-Type": "application/json" },
      body:    JSON.stringify({ members: familyMembers }),
    });
    const data = await res.json();
    document.getElementById("familyLoader").classList.add("d-none");

    if (data.error) {
      showToast(data.error, "danger");
    } else {
      const el = document.getElementById("familyPlanContent");
      el.innerHTML = `<div class="ai-output">${formatAIText(data.family_plan)}</div>`;
      document.getElementById("familyPlanResult").classList.remove("d-none");
    }
  } catch {
    document.getElementById("familyLoader").classList.add("d-none");
    showToast("Failed to generate family plan.", "danger");
  } finally {
    btn.disabled = false;
    btn.innerHTML = '<i class="bi bi-magic me-2"></i>Generate Family Plan';
  }
}

// ─────────────────────────────────────────────────────────────────────────────
// Local storage — Family
// ─────────────────────────────────────────────────────────────────────────────
function saveFamilyToStorage() {
  try { localStorage.setItem("nutriguide-family", JSON.stringify(familyMembers)); } catch {}
}

function loadFamilyFromStorage() {
  try {
    const saved = localStorage.getItem("nutriguide-family");
    if (saved) { familyMembers = JSON.parse(saved); renderFamilyMembers(); }
  } catch {}
}

// ─────────────────────────────────────────────────────────────────────────────
// AI text formatter — converts markdown-style text to HTML
// ─────────────────────────────────────────────────────────────────────────────
function formatAIText(text) {
  if (!text) return "";
  return text
    .replace(/&/g,  "&amp;")
    .replace(/</g,  "&lt;")
    .replace(/>/g,  "&gt;")
    // headings
    .replace(/^### (.+)$/gm, "<h3>$1</h3>")
    .replace(/^## (.+)$/gm,  "<h2>$1</h2>")
    .replace(/^# (.+)$/gm,   "<h1>$1</h1>")
    // bold + italic
    .replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>")
    .replace(/\*(.+?)\*/g,     "<em>$1</em>")
    // horizontal rule
    .replace(/^---+$/gm, "<hr/>")
    // unordered lists
    .replace(/^[•\-\*] (.+)$/gm, "<li>$1</li>")
    .replace(/(<li>.*<\/li>)/s,  "<ul>$1</ul>")
    // numbered lists
    .replace(/^\d+\. (.+)$/gm, "<li>$1</li>")
    // paragraphs from double newlines
    .replace(/\n{2,}/g, "</p><p>")
    .replace(/\n/g, "<br/>")
    .replace(/^/, "<p>")
    .replace(/$/, "</p>")
    // clean up empty paragraphs
    .replace(/<p>\s*<\/p>/g, "")
    // warning/note blocks
    .replace(/(⚠️[^<\n]+)/g, '<span style="color:var(--warning)">$1</span>');
}

// ─────────────────────────────────────────────────────────────────────────────
// Utilities
// ─────────────────────────────────────────────────────────────────────────────
function showToast(msg, type = "success") {
  const toast  = document.getElementById("appToast");
  const toastMsg = document.getElementById("toastMsg");
  if (!toast || !toastMsg) return;

  const colorMap = { success: "#22c55e", danger: "#ef4444", warning: "#f59e0b" };
  toast.style.borderLeft = `4px solid ${colorMap[type] || colorMap.success}`;
  toastMsg.textContent   = msg;

  const bsToast = bootstrap.Toast.getOrCreateInstance(toast, { delay: 3000 });
  bsToast.show();
}

function escHtml(str) {
  return String(str)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function capitalize(str) {
  return str.charAt(0).toUpperCase() + str.slice(1);
}
