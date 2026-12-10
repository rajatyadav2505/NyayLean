(() => {
  const first = document.getElementById("pair-left");
  const second = document.getElementById("pair-right");
  const result = document.getElementById("pair-result");
  const node = (tag, text) => {
    const element = document.createElement(tag);
    element.textContent = text;
    return element;
  };

  function render(pair, a, b) {
    const heading = node("h4", pair.classification);
    const sources = document.createElement("details");
    sources.append(node("summary", "Propositions and sources"));
    for (const norm of [a, b]) {
      sources.append(node("strong", norm.title), node("p", norm.description));
      const reference = node("a", norm.authority.title + " ↗");
      reference.href = norm.authority.url;
      sources.append(reference);
    }
    result.replaceChildren(heading, node("p", pair.witness), node("p", pair.explanation), sources);
  }

  async function loadPairs() {
    const response = await fetch("./conflict-pairs.json");
    if (!response.ok) throw Error("The pair comparison data could not be loaded.");
    const data = await response.json();
    const register = new Map(data.norms.map(norm => [norm.id, norm]));
    const lookup = new Map(data.pairs.map(pair => [pair.left + "/" + pair.right, pair]));
    for (const norm of register.values()) {
      first.add(new Option(norm.title, norm.id));
      second.add(new Option(norm.title, norm.id));
    }
    first.value = "puttaswamy-privacy";
    second.value = "kharak-singh-privacy";
    const update = () => {
      const pair = lookup.get(first.value + "/" + second.value);
      if (!pair) {
        result.textContent = "No checked result exists for this pair.";
        return;
      }
      render(pair, register.get(first.value), register.get(second.value));
    };
    first.disabled = second.disabled = false;
    first.addEventListener("change", update);
    second.addEventListener("change", update);
    update();
  }
  loadPairs().catch(() => { result.textContent = "The pair comparison data could not be loaded."; });
})();
