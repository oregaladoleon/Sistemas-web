// Se carga en <head> para evitar el parpadeo al cambiar de tema.
(function () {
  const guardado = localStorage.getItem("tema");
  if (guardado) document.documentElement.dataset.tema = guardado;
  document.addEventListener("DOMContentLoaded", () => {
    const boton = document.getElementById("boton-tema");
    if (!boton) return;
    boton.addEventListener("click", () => {
      const html = document.documentElement;
      const oscuroAhora = html.dataset.tema === "oscuro" ||
        (html.dataset.tema === "auto" && matchMedia("(prefers-color-scheme: dark)").matches);
      html.dataset.tema = oscuroAhora ? "claro" : "oscuro";
      localStorage.setItem("tema", html.dataset.tema);
    });
  });
})();
