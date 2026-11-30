document.addEventListener("alpine:init", () => {
  const plain = (text) => text.normalize("NFD").replace(/\p{Diacritic}/gu, "").toLowerCase();

  Alpine.data("combobox", (items, selected, single) => ({
    items: items.map((item) => ({ ...item, search: plain(`${item.label} ${item.key}`) })),
    chosen: selected,
    query: "",
    open: false,
    active: 0,
    get matches() {
      const words = plain(this.query).split(/\s+/).filter(Boolean);
      return this.items.filter((item) => !this.chosen.includes(item.key) && words.every((word) => item.search.includes(word)));
    },
    find(key) {
      return this.items.find((item) => item.key === key) || { key, label: key, flag: "" };
    },
    move(step) {
      this.open = true;
      this.active = Math.min(Math.max(this.active + step, 0), this.matches.length - 1);
    },
    pick(item) {
      if (!item) return;
      this.chosen = single ? [item.key] : [...this.chosen, item.key];
      this.query = "";
      this.active = 0;
      if (single) {
        this.open = false;
        return;
      }
      this.$nextTick(() => this.$root.querySelector("input[type=search]").focus());
    },
    remove(key) {
      this.chosen = this.chosen.filter((value) => value !== key);
    },
  }));
});
