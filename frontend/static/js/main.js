/*
 * PawCare AI – small page helpers (no frameworks).
 *  1. Species -> breed dropdown on the prediction form
 *  2. Prefill the form from a saved animal
 *  3. Image preview + client-side file checks
 *  4. Delete confirmation, loading buttons, history filter
 */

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
      errorBox.textContent = "Only JPG, PNG or WEBP images are allowed.";
      input.value = "";
      return;
    }
    if (file.size > maxBytes) {
      errorBox.textContent = "File too large. Maximum size is 5 MB.";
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
      if (!confirm(form.dataset.confirm || "Are you sure?")) event.preventDefault();
    });
  });

  document.querySelectorAll(".submit-loading").forEach((button) => {
    button.closest("form").addEventListener("submit", () => {
      setTimeout(() => {
        button.disabled = true;
        button.innerHTML = '<span class="spinner-border spinner-border-sm me-2"></span>Working…';
      }, 0);
    });
  });

  const search = document.getElementById("historySearch");
  if (search) {
    search.addEventListener("input", () => {
      const term = search.value.toLowerCase();
      document.querySelectorAll(".history-row").forEach((row) => {
        row.style.display = row.textContent.toLowerCase().includes(term) ? "" : "none";
      });
    });
  }
}

document.addEventListener("DOMContentLoaded", () => {
  setupBreedDropdown();
  setupImagePreview();
  setupHelpers();
});
