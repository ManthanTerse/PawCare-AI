"""Fixed text used in the PDF reports, in English and Hindi."""

from .dataset_info import MEDICAL_DISCLAIMER

MEDICAL_DISCLAIMER_HI = (
    "PawCare AI केवल शैक्षिक उद्देश्य के लिए AI द्वारा बनाए गए अनुमान देता है। यह पशु चिकित्सक द्वारा पुष्टि किया गया "
    "निदान नहीं है और किसी लाइसेंस प्राप्त पशु चिकित्सक की जाँच का विकल्प नहीं है। दवा के सुझाव प्रशिक्षण डेटासेट से लिए गए हैं "
    "और इन्हें केवल पशु चिकित्सक की देखरेख में ही इस्तेमाल करें। आपात स्थिति में तुरंत नज़दीकी पशु चिकित्सालय से संपर्क करें।"
)

REPORT_LABELS = {
    "en": {
        "title": "Animal Disease Prediction Report", "details": "Report details", "user": "User",
        "type": "Prediction type", "type_form": "Symptom form (ML model)", "type_image": "Image diagnosis (CNN)",
        "date": "Date and time (UTC)", "species": "Animal species", "breed": "Breed", "pet_name": "Animal name",
        "not_provided": "Not provided", "input": "Input", "symptoms": "Symptoms",
        "age_gender_weight": "Age / gender / weight", "years": "years", "duration": "Duration", "days": "days",
        "temperature": "Body temperature", "heart_rate": "Heart rate", "bpm": "beats/min",
        "uploaded_image": "Uploaded image", "result": "Prediction result", "predicted": "Predicted disease",
        "confidence": "Confidence", "not_available": "Not available", "possible": "Possible disease",
        "probability": "Probability", "medicine": "Medicine guide (from dataset)",
        "no_medicine": "No medicine suggestion is available in the dataset for this disease.",
        "original_english": "Original (English)", "ai_translation_note": "",
        "disclaimer_title": "Veterinary disclaimer", "disclaimer": MEDICAL_DISCLAIMER,
    },
    "hi": {
        "title": "पशु रोग अनुमान रिपोर्ट", "details": "रिपोर्ट विवरण", "user": "उपयोगकर्ता",
        "type": "अनुमान का प्रकार", "type_form": "लक्षण फ़ॉर्म (ML मॉडल)", "type_image": "चित्र जाँच (CNN)",
        "date": "दिनांक और समय (UTC)", "species": "पशु की प्रजाति", "breed": "नस्ल", "pet_name": "पशु का नाम",
        "not_provided": "नहीं दिया गया", "input": "दी गई जानकारी", "symptoms": "लक्षण",
        "age_gender_weight": "आयु / लिंग / वज़न", "years": "वर्ष", "duration": "लक्षणों की अवधि", "days": "दिन",
        "temperature": "शरीर का तापमान", "heart_rate": "हृदय गति", "bpm": "धड़कन/मिनट",
        "uploaded_image": "अपलोड किया गया चित्र", "result": "अनुमान का परिणाम", "predicted": "संभावित रोग",
        "confidence": "विश्वास स्तर", "not_available": "उपलब्ध नहीं", "possible": "संभावित रोग",
        "probability": "संभावना", "medicine": "दवा मार्गदर्शिका (डेटासेट से)",
        "no_medicine": "इस रोग के लिए डेटासेट में कोई दवा सुझाव उपलब्ध नहीं है।",
        "original_english": "मूल (अंग्रेज़ी)",
        "ai_translation_note": "रोग, लक्षण और दवा का हिंदी अनुवाद AI द्वारा किया गया है; मूल अंग्रेज़ी पाठ कोष्ठक में दिया गया है।",
        "disclaimer_title": "पशु चिकित्सा अस्वीकरण", "disclaimer": MEDICAL_DISCLAIMER_HI,
    },
}
