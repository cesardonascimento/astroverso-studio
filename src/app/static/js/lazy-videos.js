(() => {
  const reveal = new IntersectionObserver((entries) => {
    entries.filter((entry) => entry.isIntersecting).forEach((entry) => {
      const video = entry.target;
      reveal.unobserve(video);
      video.preload = "metadata";
      video.src = video.dataset.src;
    });
  }, { rootMargin: "200px" });

  const watch = (root) => {
    root.querySelectorAll("video[data-src]:not([src])").forEach((video) => reveal.observe(video));
  };

  document.addEventListener("DOMContentLoaded", () => watch(document));
  document.addEventListener("htmx:load", (event) => watch(event.target));
})();
