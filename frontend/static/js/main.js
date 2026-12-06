/*
 * PawCare AI – small page helpers (no frameworks).
 *  1. Species -> breed dropdown on the prediction form
 *  2. Prefill the form from a saved animal
 *  3. Image preview + client-side file checks
 *  4. Delete confirmation, loading buttons, history filter
 *  5. Language switcher that keeps typed form data
 *
 * Translated texts come from <script id="i18n-data"> in base.html (keys "js.*").
 */

const I18N = JSON.parse(document.getElementById("i18n-data").textContent);
function tr(key) {
  return I18N[key] || key;
}

// 1 + 2. Breed dropdown that depends on the selected species
function setupBreedDropdown() {
  const dataTag = document.getElementById("breeds-data");
  const speciesSelect = document.getElementById("species");
  const breedSelect = document.getElementById("breed");
  if (!dataTag || !speciesSelect || !breedSelect) return;

  const breedsBySpecies = JSON.parse(dataTag.textContent);

  function fillBreeds(preferredBreed) {
    const breeds = breedsBySpecies[speciesSelect.value] || [];
    breedSelect.innerHTML = "";
    breeds.forEach((breed) => {
      const option = new Option(breed, breed, false, breed === preferredBreed);
      breedSelect.add(option);
    });
  }

  speciesSelect.addEventListener("change", () => fillBreeds(null));
  fillBreeds(breedSelect.dataset.selected);

  const petSelect = document.getElementById("pet_id");
  if (petSelect && petSelect.tagName === "SELECT") {
    petSelect.addEventListener("change", () => {
      const option = petSelect.selectedOptions[0];
      if (!option.dataset.species) return;
      if (breedsBySpecies[option.dataset.species]) {
        speciesSelect.value = option.dataset.species;
        fillBreeds(option.dataset.breed);
      }
      const fields = { age: option.dataset.age, gender: option.dataset.gender, weight: option.dataset.weight };
      Object.entries(fields).forEach(([id, value]) => {
        if (value) document.getElementById(id).value = value;
      });
    });
  }
}

// 3. Show the chosen image before upload and reject wrong files early
function setupImagePreview() {
  const input = document.getElementById("imageInput");
  if (!input) return;
  const preview = document.getElementById("imagePreview");
  const hint = document.getElementById("dropzoneHint");
  const errorBox = document.getElementById("fileError");
  const allowedTypes = ["image/jpeg", "image/png", "image/webp"];
  const maxBytes = 5 * 1024 * 1024;

  input.addEventListener("change", () => {
    errorBox.textContent = "";
    const file = input.files[0];
    if (!file) return;
    if (!allowedTypes.includes(file.type)) {
      errorBox.textContent = tr("only_images");
      input.value = "";
      return;
    }
    if (file.size > maxBytes) {
      errorBox.textContent = tr("too_large");
      input.value = "";
      return;
    }
    preview.src = URL.createObjectURL(file);
    preview.classList.remove("d-none");
    hint.classList.add("d-none");
  });
}

// 4. Small UX helpers
function setupHelpers() {
  document.querySelectorAll("form.confirm-delete").forEach((form) => {
    form.addEventListener("submit", (event) => {
      if (!confirm(form.dataset.confirm || tr("are_you_sure"))) event.preventDefault();
    });
  });

  document.querySelectorAll(".submit-loading").forEach((button) => {
    button.closest("form").addEventListener("submit", () => {
      setTimeout(() => {
        button.disabled = true;
        button.innerHTML = `<span class="spinner-border spinner-border-sm me-2"></span>${tr("working")}`;
      }, 0);
    });
  });

  const search = document.getElementById("historySearch");
  if (search) {
    search.addEventListener("input", () => {
      const term = search.value.toLowerCase();
      document.querySelectorAll(".history-row").forEach((row) => {
        const text = `${row.textContent} ${row.dataset.search || ""}`.toLowerCase();
        row.style.display = text.includes(term) ? "" : "none";
      });
    });
  }
}

// 5. Language switcher: remember what the user typed, reload in the new language, restore it
const FORM_STATE_KEY = "pawcare-form-state:" + window.location.pathname;
const SKIPPED_FIELDS = ["password", "file", "hidden", "submit"];

function saveFormState() {
  const state = {};
  document.querySelectorAll("main form input, main form select, main form textarea").forEach((field) => {
    if (!field.name || SKIPPED_FIELDS.includes(field.type)) return;
    if (field.type === "checkbox" || field.type === "radio") {
      state[`${field.name}=${field.value}`] = field.checked;
    } else {
      state[field.name] = field.value;
    }
  });
  sessionStorage.setItem(FORM_STATE_KEY, JSON.stringify(state));
}

function restoreFormState() {
  const saved = sessionStorage.getItem(FORM_STATE_KEY);
  if (!saved) return;
  sessionStorage.removeItem(FORM_STATE_KEY);
  const state = JSON.parse(saved);
  document.querySelectorAll("main form input, main form select, main form textarea").forEach((field) => {
    if (!field.name || SKIPPED_FIELDS.includes(field.type)) return;
    if (field.type === "checkbox" || field.type === "radio") {
      const key = `${field.name}=${field.value}`;
      if (key in state) field.checked = state[key];
    } else if (field.name in state) {
      field.value = state[field.name]; // also restores fields the user deliberately cleared
      field.dispatchEvent(new Event("change"));
    }
  });
}

function setupLanguageSwitcher() {
  const select = document.getElementById("languageSelect");
  if (!select) return;
  select.addEventListener("change", () => {
    saveFormState();
    window.location.href = select.value; // Flask saves the language, then redirects back here
  });
}

document.addEventListener("DOMContentLoaded", () => {
  setupLanguageSwitcher();
  setupBreedDropdown();
  setupImagePreview();
  setupHelpers();
  restoreFormState(); // after the breed list exists, so a saved breed can be selected again
});
