// Terminal del modo libre: cada línea se ejecuta en el servidor sobre un
// sistema de ficheros virtual y se devuelven la salida y el estado de los objetivos.
(function () {
  const raiz = document.getElementById("reto-libre");
  if (!raiz) return;

  const terminal = document.getElementById("terminal");
  const form = document.getElementById("terminal-form");
  const input = document.getElementById("terminal-input");
  const promptEl = document.getElementById("terminal-prompt");
  const listaObjetivos = document.getElementById("lista-objetivos");
  const cierre = document.getElementById("cierre");
  const csrf = raiz.querySelector("[name=csrfmiddlewaretoken]").value;
  const historial = [];
  let pos = 0;

  async function post(url, datos) {
    const resp = await fetch(url, {
      method: "POST",
      headers: { "Content-Type": "application/json", "X-CSRFToken": csrf },
      body: JSON.stringify(datos || {}),
    });
    return resp.json();
  }

  function linea(clase, texto) {
    const el = document.createElement(clase === "linea-salida" ? "pre" : "div");
    el.className = clase;
    el.textContent = texto;
    terminal.appendChild(el);
    terminal.scrollTop = terminal.scrollHeight;
  }

  function pintarObjetivos(objetivos) {
    listaObjetivos.innerHTML = "";
    for (const o of objetivos) {
      const li = document.createElement("li");
      li.textContent = o.descripcion;
      if (o.ok) li.className = "ok";
      listaObjetivos.appendChild(li);
    }
  }

  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    const entrada = input.value;
    input.value = "";
    if (entrada.trim()) { historial.push(entrada); }
    pos = historial.length;
    linea("linea-entrada", `${promptEl.textContent} ${entrada}`);
    if (["clear", "cls"].includes(entrada.trim())) {
      terminal.innerHTML = "";
    }
    if (!entrada.trim()) return;
    try {
      const datos = await post(raiz.dataset.urlTerminal, { entrada });
      if (datos.error) return linea("linea-error", datos.error);
      if (datos.salida) linea("linea-salida", datos.salida);
      promptEl.textContent = datos.prompt;
      pintarObjetivos(datos.objetivos);
      if (datos.completado && cierre.hidden) {
        document.getElementById("cierre-texto").innerHTML = datos.cierre; // HTML del servidor (Markdown de confianza)
        cierre.hidden = false;
        cierre.scrollIntoView({ behavior: "smooth" });
      }
    } catch {
      linea("linea-error", "Error de conexión con el servidor.");
    }
  });

  input.addEventListener("keydown", async (e) => {
    if (e.key === "ArrowUp" && pos > 0) {
      input.value = historial[--pos];
      e.preventDefault();
    } else if (e.key === "ArrowDown") {
      pos = Math.min(pos + 1, historial.length);
      input.value = historial[pos] || "";
      e.preventDefault();
    } else if (e.key === "Tab") {
      e.preventDefault();
      const partes = input.value.split(" ");
      const palabra = partes.pop();
      const { opciones } = await post(raiz.dataset.urlCompletar, { palabra });
      if (!opciones || !opciones.length) return;
      if (opciones.length === 1) {
        partes.push(opciones[0].replace(/ /g, "\\ "));
        input.value = partes.join(" ");
      } else {
        // Completa el prefijo común y muestra las opciones, como bash
        let comun = opciones[0];
        for (const o of opciones) while (!o.startsWith(comun)) comun = comun.slice(0, -1);
        partes.push(comun);
        input.value = partes.join(" ");
        linea("linea-salida", opciones.join("  "));
      }
    } else if (e.key === "l" && e.ctrlKey) {
      e.preventDefault();
      terminal.innerHTML = "";
    }
  });

  const botonPista = document.getElementById("boton-pista");
  if (botonPista) {
    botonPista.addEventListener("click", async () => {
      const datos = await post(raiz.dataset.urlPista);
      const ul = document.getElementById("pistas");
      ul.innerHTML = "";
      for (const p of datos.pistas) {
        const li = document.createElement("li");
        li.textContent = p;
        ul.appendChild(li);
      }
      if (datos.solucion) {
        const caja = document.getElementById("solucion");
        caja.querySelector("pre").textContent = datos.solucion.join("\n");
        caja.hidden = false;
        botonPista.hidden = true;
      } else if (datos.quedan === 0) {
        botonPista.hidden = true;
      }
    });
  }

  terminal.addEventListener("click", () => input.focus());
})();
