// Terminal simulada de los retos: envía cada comando al servidor (fetch + JSON)
// y pinta la respuesta. Los patrones de validación nunca llegan al navegador.
(function () {
  const reto = document.getElementById("reto");
  if (!reto) return;

  const terminal = document.getElementById("terminal");
  const form = document.getElementById("terminal-form");
  const input = document.getElementById("terminal-input");
  const cierre = document.getElementById("cierre");
  const actual = document.getElementById("reto-actual");
  const prompt = form.querySelector(".prompt").textContent;
  const csrf = form.querySelector("[name=csrfmiddlewaretoken]").value;
  const historial = [];
  let posHistorial = 0;
  let orden = Number(reto.dataset.orden);

  function linea(clase, texto, esHtml = false) {
    const el = document.createElement(clase === "linea-salida" ? "pre" : "div");
    el.className = clase;
    if (esHtml) el.innerHTML = texto; // HTML generado por el servidor desde Markdown de confianza
    else el.textContent = texto;
    terminal.appendChild(el);
    terminal.scrollTop = terminal.scrollHeight;
    return el;
  }

  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    const entrada = input.value;
    if (!entrada.trim()) return;
    historial.push(entrada);
    posHistorial = historial.length;
    input.value = "";
    linea("linea-entrada", `${prompt} ${entrada}`);

    if (entrada.trim() === "clear" || entrada.trim().toLowerCase() === "cls") {
      terminal.querySelectorAll(".linea-entrada, .linea-salida, .linea-error, .linea-pista")
        .forEach((n) => n.remove());
      return;
    }

    const url = reto.dataset.url.replace(/\/0\/$/, `/${orden}/`);
    try {
      const resp = await fetch(url, {
        method: "POST",
        headers: { "Content-Type": "application/json", "X-CSRFToken": csrf },
        body: JSON.stringify({ entrada }),
      });
      const datos = await resp.json();
      if (datos.error) return linea("linea-error", datos.error);

      if (datos.ok) {
        if (datos.salida) linea("linea-salida", datos.salida);
        if (datos.siguiente) {
          orden = datos.siguiente.orden;
          actual.textContent = orden;
          linea("linea-enunciado", datos.siguiente.enunciado, true);
        } else {
          form.hidden = true;
          cierre.hidden = false;
          cierre.scrollIntoView({ behavior: "smooth" });
        }
      } else {
        linea("linea-error", "✗ Eso no resuelve este paso. Prueba otra vez.");
        if (datos.pista && datos.fallos >= 2) linea("linea-pista", `💡 Pista: ${datos.pista}`);
        if (datos.solucion) linea("linea-pista", `🔑 Solución: ${datos.solucion}`);
      }
    } catch (err) {
      linea("linea-error", "Error de conexión con el servidor.");
    }
  });

  // Flechas arriba/abajo para recorrer el historial, como en una terminal real
  input.addEventListener("keydown", (e) => {
    if (e.key === "ArrowUp" && posHistorial > 0) {
      input.value = historial[--posHistorial];
      e.preventDefault();
    } else if (e.key === "ArrowDown") {
      posHistorial = Math.min(posHistorial + 1, historial.length);
      input.value = historial[posHistorial] || "";
      e.preventDefault();
    }
  });

  terminal.addEventListener("click", () => input.focus());
})();
