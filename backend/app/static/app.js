document.addEventListener("DOMContentLoaded", () => {
  document.querySelectorAll("[data-status-select]").forEach((select) => {
    const row = select.closest(".content-edit-row");
    const description = row?.querySelector("[data-description-for]");
    const update = () => {
      if (description) description.hidden = select.value !== "yes";
    };
    select.addEventListener("change", update);
    update();
  });

  document.querySelectorAll("[data-tracking-status]").forEach((select) => {
    const form = select.closest("form");
    const urlField = form?.querySelector("[data-tracking-url]");
    const update = () => {
      if (urlField) urlField.hidden = select.value !== "yes";
    };
    select.addEventListener("change", update);
    update();
  });
});
