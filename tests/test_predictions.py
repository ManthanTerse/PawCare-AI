"""ML model loading, form prediction, CNN inference, invalid uploads and PDF tests."""

import pytest
from conftest import make_image_bytes

from pawcare.services import cnn_service, ml_service, pdf_service

ml_missing = not ml_service.MODEL_FILE.exists()
cnn_missing = not (cnn_service.CNN_MODEL_FILE.exists() or cnn_service.LEGACY_CNN_MODEL_FILE.exists())


@pytest.mark.skipif(ml_missing, reason="models/disease_model.joblib missing - run notebooks/ml_model.ipynb")
def test_ml_model_loads_and_predicts():
    predictor = ml_service.get_disease_predictor()
    meta = predictor.metadata
    species = meta["species"][0]
    values = {"species": species, "breed": meta["breeds_by_species"][species][0], "gender": meta["genders"][0],
              "age": 3, "weight": 20, "duration_days": 5, "body_temperature": 39.5, "heart_rate": 100,
              "symptoms": meta["symptoms"][:3]}
    top = predictor.predict_top_diseases(values, top_k=5)
    assert len(top) == 5
    assert top[0]["disease"] in meta["labels"]
    assert top[0]["probability"] >= top[-1]["probability"]
    assert 0 <= sum(item["probability"] for item in top) <= 100.01


@pytest.mark.skipif(ml_missing, reason="ML model missing")
def test_form_prediction_is_saved(app, logged_in_client):
    from pawcare.models import Prediction

    meta = ml_service.get_disease_predictor().metadata
    response = logged_in_client.post("/predict", data={
        "pet_id": 0, "species": "Dog", "breed": meta["breeds_by_species"]["Dog"][0], "gender": "Male",
        "age": 4, "weight": 25, "duration_days": 3, "body_temperature": 39.5, "heart_rate": 120,
        "symptoms": ["Fever", "Vomiting", "Lethargy"]})
    assert response.status_code == 302
    page = logged_in_client.get(response.headers["Location"])
    assert b"Medical disclaimer" in page.data
    with app.app_context():
        assert Prediction.query.count() == 1


@pytest.mark.skipif(ml_missing, reason="ML model missing")
def test_form_rejects_breed_from_other_species(logged_in_client):
    response = logged_in_client.post("/predict", data={
        "pet_id": 0, "species": "Cow", "breed": "Labrador", "gender": "Male", "age": 4, "weight": 25,
        "duration_days": 3, "body_temperature": 39.5, "heart_rate": 120, "symptoms": ["Fever"]})
    assert response.status_code == 200
    assert b"belongs to the selected species" in response.data


@pytest.mark.skipif(cnn_missing, reason="models/animal_disease_cnn.keras missing - run notebooks/cnn_model.ipynb")
def test_cnn_loads_and_classifies_image():
    classifier = cnn_service.get_image_classifier()
    image = cnn_service.load_rgb_image(make_image_bytes())
    top = classifier.predict_top_diseases(image, top_k=3)
    assert len(top) == 3
    assert top[0]["disease"] in classifier.class_names


@pytest.mark.skipif(cnn_missing, reason="CNN model missing")
def test_image_diagnosis_saves_prediction(logged_in_client):
    response = logged_in_client.post("/image-diagnosis", data={"pet_id": 0, "image": (make_image_bytes(), "pet.jpg")},
                                     content_type="multipart/form-data")
    assert response.status_code == 302


@pytest.mark.skipif(cnn_missing, reason="CNN model missing")
def test_invalid_upload_extension_rejected(logged_in_client):
    import io

    response = logged_in_client.post("/image-diagnosis", data={"pet_id": 0, "image": (io.BytesIO(b"hello"), "notes.txt")},
                                     content_type="multipart/form-data")
    assert b"Only JPG, PNG or WEBP" in response.data


@pytest.mark.skipif(cnn_missing, reason="CNN model missing")
def test_fake_image_rejected(logged_in_client):
    import io

    response = logged_in_client.post("/image-diagnosis", data={"pet_id": 0, "image": (io.BytesIO(b"not really a jpg"), "fake.jpg")},
                                     content_type="multipart/form-data")
    assert b"not a valid image" in response.data


def test_too_large_upload_rejected(logged_in_client):
    import io

    big_file = io.BytesIO(b"0" * (6 * 1024 * 1024))
    response = logged_in_client.post("/image-diagnosis", data={"image": (big_file, "big.jpg")}, content_type="multipart/form-data")
    assert response.status_code == 413


@pytest.mark.skipif(not pdf_service.pdflatex_available(), reason="pdflatex (TeX Live) not installed")
@pytest.mark.skipif(ml_missing, reason="ML model missing")
def test_pdf_report_download(logged_in_client):
    meta = ml_service.get_disease_predictor().metadata
    response = logged_in_client.post("/predict", data={
        "pet_id": 0, "species": "Cat", "breed": meta["breeds_by_species"]["Cat"][0], "gender": "Female",
        "age": 2, "weight": 4.5, "duration_days": 7, "body_temperature": 38.9, "heart_rate": 150,
        "symptoms": ["Coughing", "Sneezing", "Eye Discharge"]})
    pdf = logged_in_client.get(response.headers["Location"] + "/pdf")
    assert pdf.status_code == 200
    assert pdf.data.startswith(b"%PDF")


@pytest.mark.skipif(not pdf_service.xelatex_available(), reason="xelatex (TeX Live) not installed - needed for Hindi PDFs")
@pytest.mark.skipif(ml_missing, reason="ML model missing")
def test_hindi_pdf_report_download(logged_in_client):
    """Hindi report uses xelatex; the AI translation is replaced by a fake one."""
    from unittest.mock import patch

    meta = ml_service.get_disease_predictor().metadata
    response = logged_in_client.post("/predict", data={
        "pet_id": 0, "species": "Dog", "breed": meta["breeds_by_species"]["Dog"][0], "gender": "Male",
        "age": 4, "weight": 20, "duration_days": 3, "body_temperature": 39.8, "heart_rate": 110,
        "symptoms": ["Fever", "Vomiting"]})
    with patch("pawcare.services.language_service.load_terms", return_value={"Dog": "कुत्ता"}):
        pdf = logged_in_client.get(response.headers["Location"] + "/pdf?lang=hi")
    assert pdf.status_code == 200
    assert pdf.data.startswith(b"%PDF")
    assert "_hi.pdf" in pdf.headers["Content-Disposition"]
