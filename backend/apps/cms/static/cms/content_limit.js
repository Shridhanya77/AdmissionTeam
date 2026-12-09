document.addEventListener("DOMContentLoaded", () => {
  document.querySelectorAll("[data-char-limit]").forEach((field) => {
    const max = Number(field.getAttribute("data-char-limit"));
    if (!max) return;
    const note = document.createElement("p");
    note.className = "cms-char-count";
    field.insertAdjacentElement("afterend", note);

    const render = (blocked) => {
      if (blocked) {
        note.textContent = `Character limit reached. Maximum allowed: ${max} characters. ${field.value.length} / ${max}`;
        return;
      }
      note.textContent = `${field.value.length} / ${max}`;
    };

    let accepted = field.value;

    field.addEventListener("beforeinput", (event) => {
      if (!event.inputType || !event.inputType.startsWith("insert")) return;
      const start = field.selectionStart ?? field.value.length;
      const end = field.selectionEnd ?? field.value.length;
      const addition = event.data || "";
      const nextLength = field.value.length - (end - start) + addition.length;
      if (nextLength > max) {
        event.preventDefault();
        render(true);
      }
    });

    field.addEventListener("input", () => {
      if (field.value.length > max) {
        field.value = accepted;
        render(true);
        return;
      }
      accepted = field.value;
      render(false);
    });

    render(false);
  });
});
