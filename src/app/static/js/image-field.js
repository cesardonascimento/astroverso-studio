document.addEventListener("alpine:init", () => {
  Alpine.data("imageField", (current) => ({
    preview: current,
    removed: false,
    accept(file) {
      if (!file || !file.type.startsWith("image/")) return;
      const files = new DataTransfer();
      files.items.add(file);
      this.$refs.input.files = files.files;
      this.preview = URL.createObjectURL(file);
      this.removed = false;
    },
    paste(event) {
      const item = [...event.clipboardData.items].find((entry) => entry.type.startsWith("image/"));
      if (!item) return;
      event.preventDefault();
      this.accept(item.getAsFile());
    },
    drop(event) {
      this.accept(event.dataTransfer.files[0]);
    },
    chosen() {
      this.accept(this.$refs.input.files[0]);
    },
    clear() {
      this.$refs.input.value = "";
      this.preview = "";
      this.removed = Boolean(current);
    },
  }));
});
