"""
Feature engineering shared by the training notebook and the Flask app.

Why a shared file?
    The model must receive the *same* columns during training (in the
    Jupyter notebook) and during prediction (in Flask). Keeping the logic in
    one place guarantees both sides stay in sync.

Everything here is derived from the real CSV columns:
    Animal_Type, Breed, Age, Gender, Weight, Symptom_1..Symptom_4, Duration,
    Appetite_Loss, Vomiting, Diarrhea, Coughing, Labored_Breathing, Lameness,
    Skin_Lesions, Nasal_Discharge, Eye_Discharge, Body_Temperature,
    Heart_Rate, Disease_Prediction, Medicine suggestion
"""

import re

import pandas as pd

TARGET_COLUMN = "Disease_Prediction"
MEDICINE_COLUMN = "Medicine suggestion"
SYMPTOM_TEXT_COLUMNS = ["Symptom_1", "Symptom_2", "Symptom_3", "Symptom_4"]

# Yes/No columns in the CSV and the symptom name each one represents.
YES_NO_SYMPTOM_COLUMNS = {
    "Appetite_Loss": "Loss of Appetite",
    "Vomiting": "Vomiting",
    "Diarrhea": "Diarrhea",
    "Coughing": "Coughing",
    "Labored_Breathing": "Labored Breathing",
    "Lameness": "Lameness",
    "Skin_Lesions": "Skin Lesions",
    "Nasal_Discharge": "Nasal Discharge",
    "Eye_Discharge": "Eye Discharge",
}

# Different spellings of the SAME symptom found in the CSV -> one name.
SYMPTOM_SPELLING_FIXES = {
    "Appetite Loss": "Loss of Appetite",
    "Reduced Milk Production": "Decreased Milk Yield",
    "Reduced Wool Growth": "Reduced Wool Production",
}
INVALID_SYMPTOM_VALUES = {"No", ""}

# Different spellings of the SAME disease found in the CSV -> one name.
# Only pure naming variants are merged; different diseases are never merged.
DISEASE_SPELLING_FIXES = {
    "Foot and Mouth Disease": "Foot-and-Mouth Disease",
    "Bluetongue Virus": "Bluetongue",
    "Blue Tongue Virus": "Bluetongue",
    "Blue Tongue": "Bluetongue",
    "Blue Tongue Disease": "Bluetongue",
    "Scrapie Disease": "Scrapie",
    "Caprine Arthritis Encephalitis Virus": "Caprine Arthritis Encephalitis",
    "Swine Flu": "Swine Influenza",
    "Feline Leukemia": "Feline Leukemia Virus",
    "Feline Panleukopenia Virus": "Feline Panleukopenia",
    "Porcine Epidemic Diarrhea Virus": "Porcine Epidemic Diarrhea",
    "Equine Influenza Virus": "Equine Influenza",
    "Rabbit Viral Hemorrhagic Disease": "Rabbit Hemorrhagic Disease",
    "Canine Flu": "Canine Influenza",
    "Bovine Mastitis": "Mastitis",
    # Iteration 3: more naming variants of the SAME disease in the SAME species
    # (e.g. 'Parvovirus' rows are all dogs = 'Canine Parvovirus').
    "Parvovirus": "Canine Parvovirus",
    "Distemper": "Canine Distemper",
    "Leptospirosis": "Canine Leptospirosis",
    "Canine Infectious Hepatitis": "Canine Hepatitis",
    "Heartworm Disease": "Canine Heartworm Disease",
    "Canine Cough": "Kennel Cough",
    "Johne's Disease": "Bovine Johne's Disease",
    "Tuberculosis": "Bovine Tuberculosis",
    "Bovine Respiratory Disease Complex": "Bovine Respiratory Disease",
    "Respiratory Syncytial Virus": "Bovine Respiratory Syncytial Virus",
    "Panleukopenia": "Feline Panleukopenia",
    "Feline Chlamydia": "Feline Chlamydiosis",
    "Feline Viral Rhinotracheitis": "Feline Rhinotracheitis",
    "Feline Respiratory Infection": "Feline Upper Respiratory Infection",
    "Laminitis": "Equine Laminitis",
    "West Nile Virus": "Equine West Nile Virus",
    "Equine Encephalitis": "Equine Encephalomyelitis",
    "Equine Rhinopneumonitis": "Equine Herpesvirus",
    "Degenerative Joint Disease": "Equine Osteoarthritis",
    "Caprine Arthritis": "Caprine Arthritis Encephalitis",
    "Caprine Viral Arthritis": "Caprine Arthritis Encephalitis",
    "Rabbit Calicivirus": "Rabbit Hemorrhagic Disease",
    "Viral Hemorrhagic Disease": "Rabbit Hemorrhagic Disease",
}

CATEGORICAL_FEATURES = ["Animal_Type", "Breed", "Gender"]
NUMERIC_FEATURES = ["Age", "Weight", "Duration_Days", "Body_Temperature_C", "Heart_Rate"]

# Normal (healthy) body temperature in °C and resting heart rate per species
# (standard veterinary reference values). A 39.5 °C fever means something very
# different in a horse (normal 37.8) than in a goat (normal 39.3), so the model
# also receives the values *relative* to what is normal for the species.
NORMAL_TEMPERATURE_C = {"Dog": 38.6, "Cat": 38.6, "Cow": 38.6, "Horse": 37.8,
                        "Sheep": 39.1, "Goat": 39.3, "Pig": 39.0, "Rabbit": 39.0}
NORMAL_HEART_RATE = {"Dog": 100, "Cat": 180, "Cow": 65, "Horse": 36,
                     "Sheep": 75, "Goat": 80, "Pig": 80, "Rabbit": 200}
DERIVED_FEATURES = ["Temperature_Above_Normal", "Heart_Rate_Ratio", "Symptom_Count"]


def symptom_to_column(symptom_name):
    """Turn 'Loss of Appetite' into a safe column name 'sym_loss_of_appetite'."""
    return "sym_" + re.sub(r"[^a-z0-9]+", "_", symptom_name.lower()).strip("_")


def clean_symptom(raw_symptom):
    """Normalise one symptom string. Returns None when it is not a real symptom."""
    text = str(raw_symptom).strip()
    if text in INVALID_SYMPTOM_VALUES or text.lower() == "nan":
        return None
    return SYMPTOM_SPELLING_FIXES.get(text, text)


def duration_to_days(duration_text):
    """Convert '3 days' / '2 weeks' into a number of days (3 / 14)."""
    match = re.match(r"\s*(\d+)\s*(day|days|week|weeks)", str(duration_text).lower())
    if not match:
        return None
    number, unit = int(match.group(1)), match.group(2)
    return number * 7 if unit.startswith("week") else number


def temperature_to_float(temperature_text):
    """Convert '39.5°C' into 39.5."""
    match = re.search(r"\d+(\.\d+)?", str(temperature_text))
    return float(match.group()) if match else None


def symptoms_of_row(row):
    """Collect every symptom of one CSV row (text columns + Yes/No columns)."""
    found = set()
    for column in SYMPTOM_TEXT_COLUMNS:
        symptom = clean_symptom(row[column])
        if symptom:
            found.add(symptom)
    for column, symptom in YES_NO_SYMPTOM_COLUMNS.items():
        if str(row[column]).strip().lower() == "yes":
            found.add(symptom)
    return found


def clean_raw_dataframe(raw_df):
    """Strip text, fix disease spellings and drop exact duplicate rows."""
    df = raw_df.copy()
    df.columns = [column.strip().lstrip("\ufeff") for column in df.columns]
    for column in df.select_dtypes(include="object").columns.tolist() + ["Animal_Type", "Breed"]:
        df[column] = df[column].astype(str).str.strip()
    df[TARGET_COLUMN] = df[TARGET_COLUMN].replace(DISEASE_SPELLING_FIXES)
    return df.drop_duplicates().reset_index(drop=True)


def build_symptom_vocabulary(df):
    """Sorted list of all real symptom names found in the dataset."""
    vocabulary = set()
    for _, row in df.iterrows():
        vocabulary |= symptoms_of_row(row)
    return sorted(vocabulary)


def add_derived_features(features):
    """
    Add engineered columns (same code at training and prediction time):
      * Temperature_Above_Normal: body temperature minus the species' normal temperature
      * Heart_Rate_Ratio: heart rate divided by the species' normal heart rate
      * Symptom_Count: how many symptoms are present
    """
    species = features["Animal_Type"]
    normal_temperature = species.map(NORMAL_TEMPERATURE_C).fillna(38.8)
    normal_heart_rate = species.map(NORMAL_HEART_RATE).fillna(100)
    symptom_columns = [column for column in features.columns if column.startswith("sym_")]
    features["Temperature_Above_Normal"] = features["Body_Temperature_C"] - normal_temperature
    features["Heart_Rate_Ratio"] = features["Heart_Rate"] / normal_heart_rate
    features["Symptom_Count"] = features[symptom_columns].sum(axis=1).astype(float)
    return features


def build_feature_frame(df, symptom_vocabulary):
    """
    Build the model input table from a cleaned dataframe.

    Output columns = categorical + numeric + one 0/1 column per symptom + derived features.
    """
    features = pd.DataFrame()
    features["Animal_Type"] = df["Animal_Type"].astype(str)
    features["Breed"] = df["Breed"].astype(str)
    features["Gender"] = df["Gender"].astype(str)
    features["Age"] = df["Age"].astype(float)
    features["Weight"] = df["Weight"].astype(float)
    features["Duration_Days"] = df["Duration"].apply(duration_to_days).astype(float)
    features["Body_Temperature_C"] = df["Body_Temperature"].apply(temperature_to_float).astype(float)
    features["Heart_Rate"] = df["Heart_Rate"].astype(float)

    row_symptoms = [symptoms_of_row(row) for _, row in df.iterrows()]
    for symptom in symptom_vocabulary:
        features[symptom_to_column(symptom)] = [int(symptom in s) for s in row_symptoms]
    return add_derived_features(features)


def build_single_input(form_values, symptom_vocabulary):
    """
    Build a one-row feature table from the web form values.

    form_values keys: species, breed, gender, age, weight, duration_days,
    body_temperature, heart_rate, symptoms (list of names).
    """
    row = {
        "Animal_Type": form_values["species"],
        "Breed": form_values["breed"],
        "Gender": form_values["gender"],
        "Age": float(form_values["age"]),
        "Weight": float(form_values["weight"]),
        "Duration_Days": float(form_values["duration_days"]),
        "Body_Temperature_C": float(form_values["body_temperature"]),
        "Heart_Rate": float(form_values["heart_rate"]),
    }
    selected = set(form_values["symptoms"])
    for symptom in symptom_vocabulary:
        row[symptom_to_column(symptom)] = int(symptom in selected)
    return add_derived_features(pd.DataFrame([row]))
