const API_BASE = "";

// ── F2 데이터 ──────────────────────────────────────────────────
const USERS = [
  { id: "user-A", label: "user-A", profile: "클래식 풍경 선호" },
  { id: "user-B", label: "user-B", profile: "현대적/역동적 선호" },
  { id: "user-C", label: "user-C", profile: "여행/사진 선호" },
  { id: "user-D", label: "user-D", profile: "가족/힐링 선호" },
  { id: "user-E", label: "user-E", profile: "신규 사용자 (cold start)" },
];
const PRESETS = [
  "추천해줘",
  "여름에 어울리는 작품 추천해줘",
  "차분하고 힐링되는 작품 보여줘",
  "현대적이고 역동적인 작품 추천해줘",
  "반 고흐 작품 추천해줘",
  "아이와 함께 보기 좋은 작품은?",
];
const ARTS = [
  { id:"art-001", title:"프로방스의 오후",   emoji:"🌾", cats:["풍경","유화","클래식한"] },
  { id:"art-002", title:"도시의 리듬",       emoji:"🏙️", cats:["추상적인","역동적인"] },
  { id:"art-003", title:"가을 호수",         emoji:"🍂", cats:["풍경","차분한"] },
  { id:"art-004", title:"네온 초상",         emoji:"💜", cats:["팝아트","역동적인"] },
  { id:"art-005", title:"겨울 숲",           emoji:"❄️", cats:["풍경","사진 예술"] },
  { id:"art-006", title:"봄의 정원",         emoji:"🌸", cats:["자연친화적인","봄"] },
  { id:"art-007", title:"해변의 일몰",       emoji:"🌅", cats:["풍경","여행"] },
  { id:"art-008", title:"추상 구성 No.7",    emoji:"🔷", cats:["추상적인","현대적인"] },
  { id:"art-009", title:"가족의 시간",       emoji:"👨‍👩‍👧", cats:["가족","차분한"] },
  { id:"art-010", title:"열대 우림",         emoji:"🌿", cats:["자연친화적인"] },
  { id:"art-011", title:"파리의 거리",       emoji:"🗼", cats:["여행","사진 예술"] },
  { id:"art-012", title:"아이의 꿈",         emoji:"🌈", cats:["아이들을 위한"] },
  { id:"art-013", title:"모네의 정원에서",   emoji:"🎨", cats:["유화","클래식한"] },
  { id:"art-014", title:"도쿄 야경",         emoji:"🌃", cats:["여행","현대적인"] },
  { id:"art-015", title:"고요한 아침",       emoji:"🌫️", cats:["차분한","풍경"] },
  { id:"vangogh-001", title:"별이 빛나는 밤",     emoji:"🌌", cats:["후기인상주의","반 고흐"] },
  { id:"vangogh-002", title:"해바라기",           emoji:"🌻", cats:["후기인상주의","반 고흐"] },
  { id:"vangogh-003", title:"아를의 침실",        emoji:"🛏️", cats:["후기인상주의","반 고흐"] },
  { id:"vangogh-004", title:"자화상",             emoji:"🎭", cats:["후기인상주의","반 고흐"] },
  { id:"vangogh-005", title:"까마귀가 있는 밀밭", emoji:"🌾", cats:["후기인상주의","풍경","반 고흐"] },
  { id:"vangogh-006", title:"꽃병의 장미들",     emoji:"🌹", cats:["후기인상주의","정물화","반 고흐"] },
];
const IMG_BASE = "/images";
const DUMMY_HISTORY = {
  "user-A": { liked:["art-001","art-003","art-005","art-013","art-015"], disliked:["art-002","art-004","art-008"], wallpaper:["art-001","art-013"] },
  "user-B": { liked:["art-002","art-004","art-008","art-014","art-010"], disliked:["art-003","art-005","art-006"], favorited:["art-004","art-014"] },
  "user-C": { liked:["art-007","art-011","art-014","art-010","art-005"], disliked:["art-008","art-009","art-012"], wallpaper:["art-007"] },
  "user-D": { liked:["art-006","art-009","art-012","art-015","art-003"], disliked:["art-002","art-004","art-014"], favorited:["art-009","art-012"] },
  "user-E": { liked:[], disliked:[] },
};

let currentUser = null;
let currentTab  = "f1";

// ── 탭 전환 ────────────────────────────────────────────────────
function switchTab(tab) {
  currentTab = tab;
  const tabs = ["f1", "search", "f2"];
  document.querySelectorAll(".tab-btn").forEach((b, i) => {
    b.classList.toggle("active", tabs[i] === tab);
  });
  document.querySelectorAll(".tab-panel").forEach(p => p.classList.remove("active"));
  document.getElementById(`panel-${tab}`).classList.add("active");
}

// ══════════════════════════════════════════════════════════════
// F1: 메타데이터 추출
// ══════════════════════════════════════════════════════════════
let f1Images = [];

async function loadF1Gallery() {
  try {
    const res = await fetch(`${API_BASE}/images-list`);
    f1Images = await res.json();
  } catch {
    // fallback: ARTS 목록 사용
    f1Images = ARTS.map(a => ({ id: a.id, filename: `${a.id}.jpg`, url: `${IMG_BASE}/${a.id}.svg` }));
  }
  renderF1Grid();
}

async function handleUpload(event) {
  const file = event.target.files[0];
  if (!file) return;

  const status = document.getElementById("uploadStatus");
  status.className = "upload-status";
  status.textContent = `⏳ ${file.name} 업로드 중...`;

  const formData = new FormData();
  formData.append("file", file);

  try {
    const res = await fetch(`${API_BASE}/upload-image`, { method: "POST", body: formData });
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const data = await res.json();

    // 갤러리 맨 앞에 추가
    f1Images.unshift({ id: data.art_id, filename: data.filename, url: data.url });
    renderF1Grid();

    status.className = "upload-status ok";
    status.textContent = `✓ 업로드 완료 (${data.size_kb}KB) — 썸네일을 클릭해 분석하세요`;

    setTimeout(() => {
      document.getElementById(`f1card-${data.art_id}`)?.scrollIntoView({ behavior: "smooth", block: "nearest" });
    }, 100);
  } catch (err) {
    status.className = "upload-status err";
    status.textContent = `✗ 업로드 실패: ${err.message}`;
  }
  event.target.value = "";
}

function renderF1Grid() {
  const grid = document.getElementById("f1Grid");
  grid.innerHTML = f1Images.map(img => {
    const art = ARTS.find(a => a.id === img.id) || { title: img.id, emoji: "🖼️" };
    return `
      <div class="f1-card" id="f1card-${img.id}">
        <div class="f1-delete" onclick="event.stopPropagation();deleteImage('${img.id}')" title="삭제">✕</div>
        <div onclick="extractMetadata('${img.id}')" style="cursor:pointer">
          <img src="${img.url}" alt="${art.title}"
               onerror="this.style.display='none';this.nextElementSibling.style.display='block'"/>
          <div class="f1-emoji" style="display:none">${art.emoji}</div>
          <div class="f1-name">${art.title}</div>
        </div>
      </div>`;
  }).join("");
}

async function deleteImage(imageId) {
  if (!confirm(`"${imageId}" 이미지를 삭제하시겠습니까?\n(DynamoDB + OpenSearch에서도 제거됩니다)`)) return;

  try {
    const res = await fetch(`${API_BASE}/delete-image`, {
      method: "POST",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify({image_id: imageId}),
    });
    const data = await res.json();

    // 갤러리에서 제거
    f1Images = f1Images.filter(i => i.id !== imageId);
    renderF1Grid();

    addF1Message("system", `🗑️ <strong>${imageId}</strong> 삭제 완료 — ${data.message || ""}<br/>
      <span style="color:#888;font-size:.8rem">이미지를 다시 업로드하면 메타데이터가 새로 추출됩니다</span>`);
  } catch (err) {
    addF1Message("system", `<span style="color:#ef4444">삭제 실패: ${err.message}</span>`);
  }
}

async function extractMetadata(imageId) {
  // 카드 선택 표시
  document.querySelectorAll(".f1-card").forEach(c => c.classList.remove("selected"));
  document.getElementById(`f1card-${imageId}`)?.classList.add("selected");

  const art = ARTS.find(a => a.id === imageId) || { title: imageId };
  const img = f1Images.find(i => i.id === imageId);

  addF1Message("user", `🖼️ <strong>${art.title}</strong> 이미지 분석 요청`);
  addF1Message("system", `
    <strong>3개 모델 동시 분석 시작</strong><br/>
    <span style="color:#116D5B">● Claude Sonnet 4</span> &nbsp;
    <span style="color:#FF9900">● Amazon Nova Pro</span> &nbsp;
    <span style="color:#FF6B35">● Amazon Nova Lite</span>
  `);
  showF1Typing();

  try {
    const res = await fetch(`${API_BASE}/extract-metadata`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ image_id: imageId }),
    });
    removeF1Typing();

    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const data = await res.json();

    // 이미지 미리보기
    if (img) {
      addF1Message("ai", `
        <div style="margin-bottom:8px">
          <img src="${img.url}" style="width:100%;max-width:280px;border-radius:8px;border:1px solid #2a2a4a"/>
        </div>
        <strong>${art.title}</strong> 분석 완료 — 3개 모델 결과를 비교해보세요.
      `);
    }

    // 각 모델 결과 순서대로 표시
    for (const r of data.results) {
      if (r.status === "success") {
        addF1Message("ai", renderMetaCard(r));
      } else {
        addF1Message("ai", `<span style="color:#ef4444">⚠️ ${r.model_name}: ${r.error}</span>`);
      }
    }

    // 모델 비교 요약
    if (data.results.filter(r => r.status === "success").length > 1) {
      addF1Message("ai", renderComparison(data.results.filter(r => r.status === "success")));
    }

    // 첫 번째 성공 모델의 메타데이터로 아트 스토어 카테고리 매핑
    const firstSuccess = data.results.find(r => r.status === "success");
    if (firstSuccess) {
      const cats = await runCategoryMapping(firstSuccess.metadata);
      if (cats.length > 0) {
        addF1Message("ai", renderCategoryMapping(cats));
      }
    }

  } catch (err) {
    removeF1Typing();
    addF1Message("ai", `<span style="color:#ef4444">오류: ${err.message}</span><br/>서버가 실행 중인지 확인해주세요.`);
  }
}

function renderMetaCard(r) {
  const m = r.metadata;
  const badgeClass = r.model_id.includes("claude") ? "badge-claude"
                   : r.model_id.includes("nova-pro") ? "badge-nova-pro" : "badge-nova-lite";
  const colors = (m.visual?.dominant_colors || []).map(c =>
    `<div class="color-dot" style="background:${c}" title="${c}"></div>`).join("");
  const tags = (m.description?.tags || []).map(t =>
    `<span class="meta-tag">${t}</span>`).join("");

  return `
    <div class="meta-result">
      <div class="model-header">
        <span class="model-badge ${badgeClass}">${r.provider}</span>
        <strong style="font-size:.9rem">${r.model_name}</strong>
      </div>
      <div class="meta-grid">
        <div class="meta-item"><label>제목 추정</label><value>${m.title_guess || "-"}</value></div>
        <div class="meta-item"><label>작가 추정</label><value>${m.artist_guess || "-"}</value></div>
        <div class="meta-item"><label>스타일</label><value>${m.classification?.style || "-"}</value></div>
        <div class="meta-item"><label>기법</label><value>${m.classification?.technique || "-"}</value></div>
        <div class="meta-item"><label>분위기</label><value>${m.mood?.primary || "-"}</value></div>
        <div class="meta-item"><label>에너지</label><value>${m.mood?.energy || "-"}</value></div>
        <div class="meta-item"><label>색감</label><value>${m.visual?.color_tone || "-"}</value></div>
        <div class="meta-item"><label>시대</label><value>${m.classification?.era || "-"}</value></div>
      </div>
      <div class="meta-colors">${colors}</div>
      <div class="meta-tags">${tags}</div>
      <div class="meta-desc">${m.description?.detailed || m.description?.short || ""}</div>
      <div class="category-mapping-slot" id="cat-${r.model_id.replace(/[^a-zA-Z0-9]/g,'-')}"></div>
    </div>`;
}

function renderComparison(results) {
  const styles = results.map(r => r.metadata?.classification?.style || "?");
  const moods  = results.map(r => r.metadata?.mood?.primary || "?");
  const names  = results.map(r => r.model_name);
  const agree  = styles.every(s => s === styles[0]) ? "✅ 스타일 일치" : "⚠️ 스타일 해석 차이";

  return `
    <div style="background:#1a1a2e;border:1px solid #a78bfa;border-radius:10px;padding:12px;margin-top:4px">
      <strong style="color:#a78bfa">📊 모델 비교 요약</strong>
      <table style="width:100%;margin-top:8px;font-size:.8rem;border-collapse:collapse">
        <tr style="color:#888"><th style="text-align:left;padding:3px 6px">모델</th><th style="padding:3px 6px">스타일</th><th style="padding:3px 6px">분위기</th></tr>
        ${results.map((r,i) => `
          <tr style="border-top:1px solid #2a2a4a">
            <td style="padding:4px 6px;color:#ccc">${names[i]}</td>
            <td style="padding:4px 6px;text-align:center;color:#a78bfa">${styles[i]}</td>
            <td style="padding:4px 6px;text-align:center;color:#4AB29A">${moods[i]}</td>
          </tr>`).join("")}
      </table>
      <div style="margin-top:8px;font-size:.78rem;color:#888">${agree}</div>
    </div>`;
}

function addF1Message(role, html) {
  const c = document.getElementById("f1Messages");
  const d = document.createElement("div");
  d.className = `msg ${role === "user" ? "user" : ""}`;
  const avatar = role === "user" ? "👤" : role === "system" ? "ℹ️" : "🤖";
  d.innerHTML = `<div class="msg-avatar">${avatar}</div><div class="msg-bubble">${html}</div>`;
  c.appendChild(d);
  c.scrollTop = c.scrollHeight;
}

function showF1Typing() {
  const c = document.getElementById("f1Messages");
  const d = document.createElement("div");
  d.className = "msg"; d.id = "f1-typing";
  d.innerHTML = `<div class="msg-avatar">🤖</div><div class="msg-bubble"><div class="typing"><span></span><span></span><span></span></div></div>`;
  c.appendChild(d); c.scrollTop = c.scrollHeight;
}
function removeF1Typing() { document.getElementById("f1-typing")?.remove(); }

// ══════════════════════════════════════════════════════════════
// F2: 개인화 큐레이션 (기존 로직 그대로)
// ══════════════════════════════════════════════════════════════
// 사용자별 상세 감상 이력 (팝업용)
const USER_HISTORY_DETAIL = {
  "user-A": {
    summary: "클래식한 풍경화, 자연친화적 작품 선호. 추상/팝아트 비선호",
    logs: [
      {art:"프로방스의 오후", dur:245, wall:true, fav:false, pref:"⭐강한선호"},
      {art:"모네의 정원에서", dur:290, wall:true, fav:false, pref:"⭐강한선호"},
      {art:"가을 호수",      dur:180, wall:false,fav:false, pref:"👍선호"},
      {art:"겨울 숲",        dur:210, wall:false,fav:false, pref:"👍선호"},
      {art:"고요한 아침",    dur:155, wall:false,fav:false, pref:"👍선호"},
      {art:"도시의 리듬",    dur:8,   wall:false,fav:false, pref:"👎비선호"},
      {art:"네온 초상",      dur:6,   wall:false,fav:false, pref:"👎비선호"},
      {art:"추상 구성 No.7", dur:10,  wall:false,fav:false, pref:"👎비선호"},
    ]
  },
  "user-B": {
    summary: "현대적이고 역동적인 작품 선호. 차분한 풍경 비선호",
    logs: [
      {art:"네온 초상",      dur:300, wall:false,fav:true,  pref:"⭐강한선호"},
      {art:"도쿄 야경",      dur:280, wall:false,fav:true,  pref:"⭐강한선호"},
      {art:"도시의 리듬",    dur:260, wall:false,fav:false, pref:"👍선호"},
      {art:"추상 구성 No.7", dur:220, wall:false,fav:false, pref:"👍선호"},
      {art:"열대 우림",      dur:150, wall:false,fav:false, pref:"👍선호"},
      {art:"가을 호수",      dur:7,   wall:false,fav:false, pref:"👎비선호"},
      {art:"겨울 숲",        dur:9,   wall:false,fav:false, pref:"👎비선호"},
      {art:"봄의 정원",      dur:5,   wall:false,fav:false, pref:"👎비선호"},
    ]
  },
  "user-C": {
    summary: "여행, 사진 예술, 자연 다큐 선호",
    logs: [
      {art:"해변의 일몰",    dur:270, wall:true, fav:false, pref:"⭐강한선호"},
      {art:"파리의 거리",    dur:230, wall:false,fav:false, pref:"👍선호"},
      {art:"도쿄 야경",      dur:195, wall:false,fav:false, pref:"👍선호"},
      {art:"열대 우림",      dur:250, wall:false,fav:false, pref:"👍선호"},
      {art:"겨울 숲",        dur:140, wall:false,fav:false, pref:"👍선호"},
      {art:"추상 구성 No.7", dur:12,  wall:false,fav:false, pref:"👎비선호"},
      {art:"가족의 시간",    dur:8,   wall:false,fav:false, pref:"👎비선호"},
      {art:"아이의 꿈",      dur:6,   wall:false,fav:false, pref:"👎비선호"},
    ]
  },
  "user-D": {
    summary: "가족, 아이들을 위한, 차분한 작품 선호",
    logs: [
      {art:"가족의 시간",    dur:285, wall:false,fav:true,  pref:"⭐강한선호"},
      {art:"아이의 꿈",      dur:240, wall:false,fav:true,  pref:"⭐강한선호"},
      {art:"봄의 정원",      dur:200, wall:false,fav:false, pref:"👍선호"},
      {art:"고요한 아침",    dur:175, wall:false,fav:false, pref:"👍선호"},
      {art:"가을 호수",      dur:130, wall:false,fav:false, pref:"👍선호"},
      {art:"도시의 리듬",    dur:7,   wall:false,fav:false, pref:"👎비선호"},
      {art:"네온 초상",      dur:5,   wall:false,fav:false, pref:"👎비선호"},
      {art:"도쿄 야경",      dur:9,   wall:false,fav:false, pref:"👎비선호"},
    ]
  },
  "user-E": {
    summary: "신규 사용자 — 감상 이력 없음 (Cold Start)",
    logs: []
  },
};

function renderUsers() {
  document.getElementById("userList").innerHTML = USERS.map(u => `
    <div class="user-btn-wrap" style="position:relative">
      <button class="user-btn" onclick="selectUser('${u.id}')" id="btn-${u.id}"
              onmouseenter="showUserPopup('${u.id}',event)" onmouseleave="hideUserPopup()">
        <div class="uid">${u.label} <span style="font-size:.65rem;color:#888">ⓘ</span></div>
        <div class="profile">${u.profile}</div>
      </button>
    </div>`).join("");
}

function showUserPopup(userId, event) {
  hideUserPopup();
  const data = USER_HISTORY_DETAIL[userId];
  if (!data) return;

  const rows = data.logs.length > 0
    ? data.logs.map(l =>
        `<tr>
          <td style="padding:3px 6px;font-size:.72rem;color:#e0e0e0">${l.art}</td>
          <td style="padding:3px 6px;text-align:center;font-size:.72rem;color:${l.dur>=120?'#4AB29A':'#ef4444'}">${l.dur}초</td>
          <td style="padding:3px 4px;text-align:center;font-size:.72rem">${l.wall?'🖼️':''}</td>
          <td style="padding:3px 4px;text-align:center;font-size:.72rem">${l.fav?'⭐':''}</td>
          <td style="padding:3px 6px;font-size:.72rem">${l.pref}</td>
        </tr>`).join("")
    : `<tr><td colspan="5" style="padding:8px;text-align:center;color:#888;font-size:.8rem">감상 이력 없음 (Cold Start → 인기 작품 추천)</td></tr>`;

  const popup = document.createElement("div");
  popup.id = "user-popup";
  popup.style.cssText = "position:fixed;z-index:999;background:#1a1a2e;border:1px solid #a78bfa;border-radius:12px;padding:14px;box-shadow:0 8px 32px rgba(0,0,0,0.6);max-width:480px;min-width:360px;";

  const rect = event.currentTarget.getBoundingClientRect();
  popup.style.left = (rect.right + 10) + "px";
  popup.style.top = Math.max(10, rect.top - 40) + "px";

  popup.innerHTML = `
    <div style="font-size:.85rem;font-weight:700;color:#a78bfa;margin-bottom:4px">${userId} 감상 이력</div>
    <div style="font-size:.75rem;color:#888;margin-bottom:10px;border-bottom:1px solid #2a2a4a;padding-bottom:6px">${data.summary}</div>
    <table style="width:100%;border-collapse:collapse">
      <tr style="border-bottom:1px solid #2a2a4a">
        <th style="padding:3px 6px;text-align:left;font-size:.68rem;color:#666">작품</th>
        <th style="padding:3px 6px;text-align:center;font-size:.68rem;color:#666">체류</th>
        <th style="padding:3px 4px;text-align:center;font-size:.68rem;color:#666">배경</th>
        <th style="padding:3px 4px;text-align:center;font-size:.68rem;color:#666">즐찾</th>
        <th style="padding:3px 6px;font-size:.68rem;color:#666">선호도</th>
      </tr>
      ${rows}
    </table>`;

  document.body.appendChild(popup);

  // 화면 밖으로 나가면 위치 조정
  const popRect = popup.getBoundingClientRect();
  if (popRect.right > window.innerWidth - 10) {
    popup.style.left = (rect.left - popRect.width - 10) + "px";
  }
  if (popRect.bottom > window.innerHeight - 10) {
    popup.style.top = (window.innerHeight - popRect.height - 10) + "px";
  }
}

function hideUserPopup() {
  document.getElementById("user-popup")?.remove();
}

function renderPresets() {
  document.getElementById("presetList").innerHTML = PRESETS.map(p => `
    <button class="preset-btn" onclick="setQuery('${p}')">${p}</button>`).join("");
}

function renderArtGrid() {
  document.getElementById("artGrid").innerHTML = ARTS.map(art => {
    // F1 이미지 목록에서 실제 파일 URL 찾기 (jpg/svg 등)
    const f1img = f1Images.find(i => i.id === art.id);
    const imgUrl = f1img ? f1img.url : `${IMG_BASE}/${art.id}.svg`;
    return `
    <div class="art-card" id="card-${art.id}" onclick="toggleArtSelection('${art.id}')">
      <div class="art-img-wrap">
        <img src="${imgUrl}" alt="${art.title}"
             onerror="this.style.display='none';this.nextElementSibling.style.display='flex'"/>
        <div class="art-emoji-fallback" style="display:none">${art.emoji}</div>
      </div>
      <div class="art-title">${art.title}</div>
      <div class="art-cats">${art.cats.slice(0,2).join(", ")}</div>
    </div>`;
  }).join("");
}

function selectUser(userId) {
  currentUser = userId;
  document.querySelectorAll(".user-btn").forEach(b => b.classList.remove("active"));
  document.getElementById(`btn-${userId}`).classList.add("active");
  // 이전 추천 하이라이트 제거
  document.querySelectorAll(".art-card.recommended").forEach(c => c.classList.remove("recommended"));
  updateHistoryPanel(userId);
  updateArtCards(userId);
  const user = USERS.find(u => u.id === userId);
  addF2Message("system", `👤 <strong>${userId}</strong> (${user.profile})로 전환되었습니다.`);
}

function updateHistoryPanel(userId) {
  const h = DUMMY_HISTORY[userId] || {};
  const user = USERS.find(u => u.id === userId);
  document.getElementById("currentUserLabel").textContent = `${userId} — ${user.profile}`;
  const tags = document.getElementById("historyTags");
  if (!h.liked?.length) { tags.innerHTML = '<span class="history-tag">시청 기록 없음 (cold start)</span>'; return; }
  tags.innerHTML =
    (h.liked||[]).map(id => {
      const art = ARTS.find(a => a.id === id);
      const badge = (h.wallpaper||[]).includes(id) ? "🖼️" : (h.favorited||[]).includes(id) ? "⭐" : "";
      return `<span class="history-tag liked">${badge}${art?.title||id}</span>`;
    }).join("") +
    (h.disliked||[]).map(id => {
      const art = ARTS.find(a => a.id === id);
      return `<span class="history-tag disliked">✗ ${art?.title||id}</span>`;
    }).join("");
}

function updateArtCards(userId) {
  const h = DUMMY_HISTORY[userId] || {};
  ARTS.forEach(art => {
    const card = document.getElementById(`card-${art.id}`);
    if (!card) return;
    card.classList.remove("selected");
    card.querySelectorAll(".art-badge").forEach(b => b.remove());
    if ((h.wallpaper||[]).includes(art.id))      card.insertAdjacentHTML("beforeend",'<div class="art-badge">🖼️</div>');
    else if ((h.favorited||[]).includes(art.id)) card.insertAdjacentHTML("beforeend",'<div class="art-badge">⭐</div>');
    else if ((h.liked||[]).includes(art.id))     card.insertAdjacentHTML("beforeend",'<div class="art-badge">👍</div>');
    else if ((h.disliked||[]).includes(art.id))  card.insertAdjacentHTML("beforeend",'<div class="art-badge">👎</div>');
  });
}

function toggleArtSelection(artId) {
  if (!currentUser) { addF2Message("system","⚠️ 먼저 사용자를 선택해주세요."); return; }
  document.getElementById(`card-${artId}`)?.classList.toggle("selected");
}

function setQuery(text) { document.getElementById("queryInput").value = text; }

function addF2Message(role, html) {
  const c = document.getElementById("f2Messages");
  const d = document.createElement("div");
  d.className = `msg ${role === "user" ? "user" : ""}`;
  const avatar = role === "user" ? "👤" : role === "system" ? "ℹ️" : "🤖";
  d.innerHTML = `<div class="msg-avatar">${avatar}</div><div class="msg-bubble">${html}</div>`;
  c.appendChild(d); c.scrollTop = c.scrollHeight;
}

function showF2Typing() {
  const c = document.getElementById("f2Messages");
  const d = document.createElement("div");
  d.className = "msg"; d.id = "f2-typing";
  d.innerHTML = `<div class="msg-avatar">🤖</div><div class="msg-bubble"><div class="typing"><span></span><span></span><span></span></div></div>`;
  c.appendChild(d); c.scrollTop = c.scrollHeight;
}
function removeF2Typing() { document.getElementById("f2-typing")?.remove(); }

async function sendQuery() {
  if (!currentUser) { addF2Message("system","⚠️ 먼저 사용자를 선택해주세요."); return; }
  const input = document.getElementById("queryInput");
  const query = input.value.trim();
  if (!query) return;
  const sendBtn = document.getElementById("sendBtn");
  sendBtn.disabled = true; input.value = "";
  addF2Message("user", query);
  showF2Typing();

  try {
    const res = await fetch(`${API_BASE}/curate`, {
      method:"POST", headers:{"Content-Type":"application/json"},
      body: JSON.stringify({ user_id: currentUser, query }),
    });
    removeF2Typing();
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const data = await res.json();
    if (data.error) throw new Error(data.error);
    const raw = data.recommendation || "";
    const formatted = raw
      .replace(/\*\*(.*?)\*\*/g,"<strong>$1</strong>")
      .replace(/\n\n/g,"<br/><br/>").replace(/\n/g,"<br/>");
    addF2Message("ai", formatted);
    highlightRecommended(raw);
  } catch (err) {
    removeF2Typing();
    const fallback = getFallbackResponse(currentUser, query);
    addF2Message("ai", fallback);
    highlightRecommended(fallback);
  } finally { sendBtn.disabled = false; }
}

function highlightRecommended(text) {
  // 기존 하이라이트 제거
  document.querySelectorAll(".art-card.recommended").forEach(c => c.classList.remove("recommended"));

  // 텍스트에서 art-id / vangogh-id 패턴 추출
  const allIds = ARTS.map(a => a.id);
  const matched = allIds.filter(id => text.includes(id));

  matched.forEach(id => {
    const card = document.getElementById(`card-${id}`);
    if (card) {
      card.classList.add("recommended");
      card.scrollIntoView({ behavior: "smooth", block: "nearest" });
    }
  });
}

function toggleArtGallery() {
  const grid = document.getElementById("artGrid");
  const toggle = document.getElementById("galleryToggle");
  if (grid.style.display === "none") {
    grid.style.display = "";
    toggle.textContent = "▼";
  } else {
    grid.style.display = "none";
    toggle.textContent = "▶";
  }
}

function getFallbackResponse(userId, query) {
  if (query.includes("여름")) return `${userId}님 취향의 여름 작품 추천 ☀️<br/><div class="art-rec"><div class="rec-title">🌅 해변의 일몰 (art-007)</div><div class="rec-reason">황금빛 여름 해변의 일몰 사진입니다.</div></div>`;
  if (query.includes("반 고흐")) return `반 고흐 작품 추천 🎨<br/><div class="art-rec"><div class="rec-title">🌌 별이 빛나는 밤 (vangogh-001)</div><div class="rec-reason">소용돌이치는 밤하늘의 신비로운 후기인상주의 걸작입니다.</div></div><div class="art-rec"><div class="rec-title">🌻 해바라기 (vangogh-002)</div><div class="rec-reason">생동감 넘치는 노란 해바라기 정물화입니다.</div></div>`;
  const demos = {
    "user-A":`클래식 풍경화 선호 분석 완료 🎨<br/><div class="art-rec"><div class="rec-title">🌾 프로방스의 오후 (art-001)</div><div class="rec-reason">배경화면 설정 이력 — 가장 선호하는 스타일입니다.</div></div><div class="art-rec"><div class="rec-title">🎨 모네의 정원에서 (art-013)</div><div class="rec-reason">배경화면 설정 이력 — 인상주의 클래식 유화입니다.</div></div>`,
    "user-B":`현대/역동적 선호 분석 완료 ⚡<br/><div class="art-rec"><div class="rec-title">💜 네온 초상 (art-004)</div><div class="rec-reason">즐겨찾기 등록 — 강렬한 네온 팝아트입니다.</div></div><div class="art-rec"><div class="rec-title">🌃 도쿄 야경 (art-014)</div><div class="rec-reason">즐겨찾기 등록 — 역동적인 도시 야경 사진입니다.</div></div>`,
    "user-C":`여행/사진 선호 분석 완료 📸<br/><div class="art-rec"><div class="rec-title">🌅 해변의 일몰 (art-007)</div><div class="rec-reason">배경화면 설정 이력 — 황금빛 여행 사진입니다.</div></div>`,
    "user-D":`가족/힐링 선호 분석 완료 💛<br/><div class="art-rec"><div class="rec-title">👨‍👩‍👧 가족의 시간 (art-009)</div><div class="rec-reason">즐겨찾기 등록 — 따뜻한 가족 힐링 작품입니다.</div></div>`,
    "user-E":`신규 사용자 — 인기 작품 추천 ✨<br/><div class="art-rec"><div class="rec-title">🌅 해변의 일몰 (art-007)</div><div class="rec-reason">가장 많은 사용자가 배경화면으로 설정한 인기 작품입니다.</div></div>`,
  };
  return demos[userId] || `${userId}님을 위한 추천을 준비 중입니다.`;
}

// ── 초기화 ─────────────────────────────────────────────────────
document.addEventListener("DOMContentLoaded", async () => {
  await loadF1Gallery();   // F1 이미지 목록 먼저 로드
  renderUsers();
  renderPresets();
  renderArtGrid();         // f1Images 로드 후 F2 그리드 렌더링 (이미지 URL 공유)
  document.getElementById("queryInput").addEventListener("keydown", e => {
    if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); sendQuery(); }
  });
});


// ══════════════════════════════════════════════════════════════
// 검색 Before/After 비교
// ══════════════════════════════════════════════════════════════
async function runSearchCompare() {
  const query = document.getElementById("searchInput").value.trim();
  if (!query) return;

  const container = document.getElementById("searchResults");
  container.innerHTML = `
    <div style="background:#1e1e30;border:1px solid #ef4444;border-radius:12px;padding:16px">
      <h3 style="color:#ef4444;font-size:.9rem;margin-bottom:10px">❌ Before — 제목만 검색</h3>
      <div class="typing"><span></span><span></span><span></span></div>
    </div>
    <div style="background:#1e1e30;border:1px solid #4AB29A;border-radius:12px;padding:16px">
      <h3 style="color:#4AB29A;font-size:.9rem;margin-bottom:10px">✅ After — 메타데이터 전체 검색</h3>
      <div class="typing"><span></span><span></span><span></span></div>
    </div>`;

  try {
    const res = await fetch(`${API_BASE}/search-compare`, {
      method: "POST",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify({query}),
    });
    const data = await res.json();

    const renderResults = (results, color) => {
      if (!results.length) return `<p style="color:#666;font-size:.82rem;padding:8px 0">검색 결과 없음</p>`;
      return results.map((r, i) => {
        const fields = r.matched_fields
          ? `<div style="margin-top:4px">${r.matched_fields.mood ? `<span class="meta-tag">${r.matched_fields.mood}</span>` : ""}${r.matched_fields.style ? `<span class="meta-tag">${r.matched_fields.style}</span>` : ""}${(r.matched_fields.tags||[]).map(t=>`<span class="meta-tag">${t}</span>`).join("")}</div>`
          : "";
        return `<div style="padding:8px 0;border-bottom:1px solid #2a2a4a;${i===results.length-1?'border:none':''}">
          <div style="display:flex;justify-content:space-between;align-items:center">
            <span style="color:#e0e0e0;font-size:.85rem;font-weight:600">${r.title || r.art_id}</span>
            <span style="color:${color};font-size:.75rem;font-weight:700">score: ${r.score}</span>
          </div>
          <span style="color:#888;font-size:.72rem">${r.art_id}</span>
          ${fields}
        </div>`;
      }).join("");
    };

    const beforeCount = data.before.results.length;
    const afterCount = data.after.results.length;

    container.innerHTML = `
      <div style="background:#1e1e30;border:1px solid #ef4444;border-radius:12px;padding:16px">
        <h3 style="color:#ef4444;font-size:.9rem;margin-bottom:10px">
          ❌ Before — 제목만 검색
          <span style="background:#ef4444;color:#fff;font-size:.7rem;padding:2px 8px;border-radius:8px;margin-left:8px">${beforeCount}건</span>
        </h3>
        ${renderResults(data.before.results, "#ef4444")}
        ${beforeCount === 0 ? `<p style="color:#ef4444;font-size:.8rem;margin-top:8px">⚠️ "${query}"가 제목에 없어서 검색 불가</p>` : ""}
      </div>
      <div style="background:#1e1e30;border:1px solid #4AB29A;border-radius:12px;padding:16px">
        <h3 style="color:#4AB29A;font-size:.9rem;margin-bottom:10px">
          ✅ After — 메타데이터 전체 검색
          <span style="background:#4AB29A;color:#fff;font-size:.7rem;padding:2px 8px;border-radius:8px;margin-left:8px">${afterCount}건</span>
        </h3>
        ${renderResults(data.after.results, "#4AB29A")}
        ${afterCount > beforeCount ? `<p style="color:#4AB29A;font-size:.8rem;margin-top:8px">✅ AI 메타데이터 덕분에 ${afterCount - beforeCount}건 더 검색됨!</p>` : ""}
      </div>`;
  } catch (err) {
    container.innerHTML = `<p style="color:#ef4444;grid-column:span 2;text-align:center">검색 실패: ${err.message}</p>`;
  }
}

// Enter 키로 검색
document.addEventListener("DOMContentLoaded", () => {
  const si = document.getElementById("searchInput");
  if (si) si.addEventListener("keydown", e => { if (e.key === "Enter") runSearchCompare(); });
});


// ══════════════════════════════════════════════════════════════
// 아트 스토어 카테고리 매핑
// ══════════════════════════════════════════════════════════════
async function runCategoryMapping(metadata) {
  try {
    const res = await fetch(`${API_BASE}/category-mapping`, {
      method: "POST",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify({metadata}),
    });
    const data = await res.json();
    return data.categories || [];
  } catch (err) {
    console.error("카테고리 매핑 실패:", err);
    return [];
  }
}

function renderCategoryMapping(categories, allCategories) {
  if (!allCategories) allCategories = [
    "풍경","추상적인","역동적인","현대적인","팝아트","인물화",
    "차분한","자연친화적인","클래식한","봄에 어울리는","여름을 담은",
    "겨울 분위기의","사진 예술","디지털 아트","유화","여행",
    "가족","사랑을 다룬","아이들을 위한","내셔널 지오그래픽",
  ];
  return `<div style="margin-top:10px;padding-top:8px;border-top:1px solid #2a2a4a">
    <div style="font-size:.75rem;color:#888;margin-bottom:6px">📂 아트 스토어 카테고리 자동 매핑:</div>
    <div style="display:flex;flex-wrap:wrap;gap:4px">
      ${allCategories.map(c => {
        const matched = categories.includes(c);
        return `<span style="padding:2px 8px;border-radius:4px;font-size:.7rem;border:1px solid ${matched ? '#a78bfa' : '#2a2a4a'};color:${matched ? '#a78bfa' : '#555'};background:${matched ? '#2d1f5e' : 'transparent'};font-weight:${matched ? '700' : '400'}">${matched ? '✓ ' : ''}${c}</span>`;
      }).join("")}
    </div>
  </div>`;
}
