// Convierte los bloques ```mermaid del Markdown en diagramas.
// Mermaid solo se descarga si la página tiene algún diagrama.
const bloques = document.querySelectorAll("pre > code.language-mermaid");
if (bloques.length) {
  const { default: mermaid } = await import(
    "https://cdn.jsdelivr.net/npm/mermaid@11/dist/mermaid.esm.min.mjs"
  );
  bloques.forEach((code) => {
    const div = document.createElement("div");
    div.className = "mermaid";
    div.textContent = code.textContent;
    code.parentElement.replaceWith(div);
  });
  const oscuro = document.documentElement.dataset.tema === "oscuro" ||
    (document.documentElement.dataset.tema === "auto" &&
      matchMedia("(prefers-color-scheme: dark)").matches);
  mermaid.initialize({ startOnLoad: false, theme: oscuro ? "dark" : "default" });
  await mermaid.run();
}
