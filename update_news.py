<!-- ===== [시작] 실시간 뉴스 리스크 레이더 섹션 ===== -->
<style>
  .risk-radar-box {
    background: #111827;
    border: 1px solid #1f2937;
    border-radius: 14px;
    padding: 20px;
    margin: 20px auto;
    max-width: 1200px;
    color: #f3f4f6;
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
  }
  .risk-header {
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    align-items: center;
    gap: 12px;
    border-bottom: 1px solid #1f2937;
    padding-bottom: 14px;
  }
  .risk-badge {
    display: inline-flex;
    align-items: center;
    gap: 8px;
    padding: 6px 14px;
    border-radius: 999px;
    font-weight: 700;
    font-size: 0.95rem;
    color: #fff;
  }
  .risk-summary {
    margin: 14px 0;
    padding: 12px 14px;
    background: #1f2937;
    border-radius: 10px;
    font-size: 0.92rem;
    line-height: 1.5;
    color: #e5e7eb;
  }
  .risk-cats {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
    gap: 10px;
    margin-bottom: 16px;
  }
  .risk-cat-card {
    background: #0f172a;
    border: 1px solid #1e293b;
    border-radius: 10px;
    padding: 10px 12px;
  }
  .risk-bar-bg {
    height: 6px;
    background: #334155;
    border-radius: 4px;
    overflow: hidden;
    margin-top: 6px;
  }
  .risk-bar-fill { height: 100%; border-radius: 4px; transition: width 0.4s ease; }
  .risk-news-list {
    display: grid;
    gap: 8px;
    max-height: 360px;
    overflow-y: auto;
  }
  .risk-news-item {
    display: block;
    text-decoration: none;
    background: #1e293b;
    border-left: 4px solid #ef4444;
    padding: 10px 12px;
    border-radius: 8px;
    color: #f8fafc;
    transition: background 0.15s;
  }
  .risk-news-item:hover { background: #334155; }
  .risk-news-meta {
    display: flex;
    flex-wrap: wrap;
    gap: 6px;
    font-size: 0.78rem;
    color: #94a3b8;
    margin-top: 5px;
  }
  .risk-tag {
    background: #0f172a;
    color: #38bdf8;
    padding: 2px 7px;
    border-radius: 4px;
    font-size: 0.75rem;
  }
  .risk-orig {
    font-size: 0.76rem;
    color: #94a3b8;
    margin-top: 3px;
  }
</style>

<section class="risk-radar-box" id="news-risk-radar">
  <div class="risk-header">
    <div>
      <h2 style="margin:0; font-size:1.2rem;">시장·반도체 뉴스 리스크 레이더</h2>
      <div id="risk-updated" style="font-size:0.8rem; color:#94a3b8; margin-top:4px;">데이터 불러오는 중...</div>
    </div>
    <div id="risk-overall-badge" class="risk-badge" style="background:#475569;">분석 중</div>
  </div>

  <div id="risk-summary" class="risk-summary">최신 뉴스를 집계하고 있습니다.</div>
  <div id="risk-categories" class="risk-cats"></div>

  <h3 style="margin:12px 0 8px; font-size:0.95rem; color:#fca5a5;">주요 경계·악재 뉴스 (자동 번역 포함)</h3>
  <div id="risk-news-list" class="risk-news-list"></div>
</section>

<script>
(async function loadNewsRiskRadar() {
  const esc = (s) => String(s || "").replace(/[&<>"']/g, (m) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"
  }[m]));

  try {
    const res = await fetch(`./news_risk.json?t=${Date.now()}`);
    if (!res.ok) throw new Error("news_risk.json 아직 미생성");
    const data = await res.json();

    document.getElementById("risk-updated").textContent =
      `업데이트: ${data.updated_at_kst} · 최근 48시간 기사 ${data.analyzed_count}건 분석`;

    const badge = document.getElementById("risk-overall-badge");
    badge.style.background = data.overall.color;
    badge.textContent = `${data.overall.level} (${data.overall.score} / 100)`;

    document.getElementById("risk-summary").textContent = data.overall.summary;

    // 카테고리 게이지 렌더링
    const catWrap = document.getElementById("risk-categories");
    catWrap.innerHTML = Object.values(data.categories).map((cat) => {
      const color = cat.score >= 60 ? "#ef4444" : cat.score >= 35 ? "#eab308" : "#22c55e";
      return `
        <div class="risk-cat-card">
          <div style="display:flex; justify-content:space-between; font-size:0.85rem;">
            <span>${esc(cat.name)}</span>
            <strong style="color:${color};">${cat.score}점</strong>
          </div>
          <div class="risk-bar-bg">
            <div class="risk-bar-fill" style="width:${cat.score}%; background:${color};"></div>
          </div>
        </div>`;
    }).join("");

    // 위험 뉴스 리스트 렌더링
    const listWrap = document.getElementById("risk-news-list");
    if (!data.top_risks || data.top_risks.length === 0) {
      listWrap.innerHTML = `<div style="color:#94a3b8; font-size:0.88rem;">감지된 주요 악재 뉴스가 없습니다.</div>`;
      return;
    }

    listWrap.innerHTML = data.top_risks.map((item) => `
      <a class="risk-news-item" href="${esc(item.link)}" target="_blank" rel="noopener noreferrer">
        <div style="font-weight:600; font-size:0.93rem;">${esc(item.title_ko)}</div>
        ${item.title_orig ? `<div class="risk-orig">${esc(item.title_orig)}</div>` : ""}
        <div class="risk-news-meta">
          <span>${esc(item.category)}</span>
          <span>·</span>
          <span>${esc(item.source)}</span>
          <span>·</span>
          <span>${esc(item.published_kst)}</span>
          ${(item.tickers || []).map((t) => `<span class="risk-tag">${esc(t)}</span>`).join("")}
        </div>
      </a>
    `).join("");

    // 필요 시 기존 종목 카드 스크립트에서 window.__NEWS_TICKER_ALERTS__ 로 바로 접근 가능
    window.__NEWS_TICKER_ALERTS__ = data.ticker_alerts || {};
  } catch (err) {
    document.getElementById("risk-summary").textContent =
      "뉴스 데이터를 불러올 수 없습니다. GitHub Actions에서 Update Market News 워크플로우를 한 번 실행해 주세요.";
  }
})();
</script>
<!-- ===== [끝] 실시간 뉴스 리스크 레이더 섹션 ===== -->
