// 주간 기사 목록을 불러오고 기간과 주제로 걸러 보여 줍니다.
const topicLabels = {
  grid: "전력망·설비",
  renewable: "재생에너지",
  battery: "배터리·충전",
  career: "진로·안전",
};
const period = document.querySelector("#period");
const articles = document.querySelector("#articles");
const updated = document.querySelector("#updated");
const status = document.querySelector("#status");
const more = document.querySelector("#more");
const filters = document.querySelector(".filters");
const displayDate = new Intl.DateTimeFormat("ko-KR", {
  timeZone: "Asia/Seoul", year: "numeric", month: "numeric", day: "numeric",
});
const pageSize = 12;
let data;
let activeTopic = "all";
let visibleCount = pageSize;

function articleCard(article) {
  const item = document.createElement("li");
  const link = document.createElement("a");
  link.href = article.url;
  link.target = "_blank";
  link.rel = "noopener noreferrer";
  const label = document.createElement("span");
  label.className = "category";
  label.textContent = topicLabels[article.topic];
  const title = document.createElement("h3");
  title.textContent = article.title;
  const meta = document.createElement("span");
  meta.className = "meta";
  meta.textContent = article.source + " · " + displayDate.format(new Date(article.published));
  link.append(label, title, meta);
  item.append(link);
  return item;
}

function render() {
  if (!data) return;
  const cutoff = Date.parse(data.updated) - 7 * 24 * 60 * 60 * 1000;
  const selected = data.articles.filter((article) =>
    (activeTopic === "all" || article.topic === activeTopic) &&
    (period.value === "all" || Date.parse(article.published) >= cutoff)
  );
  articles.replaceChildren(...selected.slice(0, visibleCount).map(articleCard));
  status.textContent = selected.length
    ? selected.length + "개 기사"
    : "선택한 기간과 주제에 기사가 없습니다.";
  more.hidden = selected.length <= visibleCount;
}

filters.addEventListener("click", (event) => {
  const button = event.target.closest("button[data-topic]");
  if (!button) return;
  filters.querySelector('[aria-pressed="true"]').setAttribute("aria-pressed", "false");
  button.setAttribute("aria-pressed", "true");
  activeTopic = button.dataset.topic;
  visibleCount = pageSize;
  render();
});
period.addEventListener("change", () => {
  visibleCount = pageSize;
  render();
});
more.addEventListener("click", () => {
  const nextIndex = visibleCount;
  visibleCount += pageSize;
  render();
  articles.children[nextIndex]?.querySelector("a").focus();
});

fetch("./articles.json")
  .then((response) => {
    if (!response.ok) throw new Error("HTTP " + response.status);
    return response.json();
  })
  .then((result) => {
    data = result;
    const stamp = displayDate.format(new Date(data.updated));
    updated.textContent = "마지막 수집 " + stamp + " · 매주 월요일 갱신";
    if (data.feeds < data.totalFeeds) updated.textContent += " · 일부 피드 수집 지연";
    render();
  })
  .catch(() => {
    status.textContent = "기사를 불러오지 못했습니다. 페이지를 새로고침해 주세요.";
  });
