const pair = document.getElementById("pair");
if (pair) {
  // The halves arrive apart and meet once. After that they move only when asked.
  const button = document.getElementById("split");
  const set = (apart) => {
    pair.classList.toggle("apart", apart);
    button.textContent = apart ? "Bring the answer back" : "See it without the answer";
  };
  if (!matchMedia("(prefers-reduced-motion: reduce)").matches) {
    set(true);
    setTimeout(() => set(false), 1100);
  }
  button.addEventListener("click", () => set(!pair.classList.contains("apart")));
}

const wall = document.getElementById("wall");
if (wall) {
  const said = wall.querySelectorAll("[data-alone]"); // the headings that change with the switch
  const buttons = document.querySelectorAll(".switch button");
  const set = (state) => {
    wall.classList.toggle("alone", state === "alone");
    said.forEach((h) => { h.textContent = state === "alone" ? h.dataset.alone : h.dataset.shared; });
    buttons.forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.set === state)));
  };
  document.getElementById("tell").setAttribute("aria-live", "polite");
  buttons.forEach((b) => b.addEventListener("click", () => set(b.dataset.set)));
}

const find = document.getElementById("find");
if (find) {
  const rows = [...document.querySelectorAll(".list tbody tr")];
  const words = rows.map((r) => r.cells[1].textContent.toLowerCase());
  const more = document.getElementById("more");
  let limit = 25;
  const show = () => {
    const { q, check, state } = Object.fromEntries(new FormData(find));
    let found = 0;
    rows.forEach((r, i) => {
      const hit = words[i].includes(q.trim().toLowerCase()) && (!check || r.dataset.check === check) && (!state || r.dataset.state === state);
      r.hidden = !hit || ++found > limit;
    });
    more.hidden = found <= limit;
    more.textContent = found ? `Show more of the ${found.toLocaleString("en")} leads` : "";
  };
  find.addEventListener("submit", (e) => e.preventDefault());
  find.addEventListener("input", () => { limit = 25; show(); });
  more.addEventListener("click", () => { limit += 100; show(); });
  show();
}
