import sys
import pandas as pd
import joblib
import warnings
from pathlib import Path
from feature_extractor import FeatureExtractor


warnings.filterwarnings("ignore")

# Mappatura classi 
LABEL_MAP = {0: 'VERY_POSITIVE', 1: 'POSITIVE', 2: 'MEDIUM', 3: 'NEGATIVE', 4: 'VERY_NEGATIVE'}
MODEL_PATH = "modello_consegna.pkl"

def process_chunk(order_id, raw_data_folder):
    #  Modello
    if not Path(MODEL_PATH).exists():
        print(f"[ERR] Modello '{MODEL_PATH}' non trovato.")
        sys.exit(1)
        
    model = joblib.load(MODEL_PATH)

    # Estrazione Features
    extractor = FeatureExtractor(order_id)
    features = extractor.extract(raw_data_folder)
    
    if not features:
        print("[ERR] Nessuna feature estratta. Dati vuoti o corrotti.")
        return

    # Preparazione DataFrame
    df_features = pd.DataFrame([features])
    
    # Riempimento colonne mancanti (se un sensore non ha dato dati)
    if hasattr(model, 'feature_names_in_'):
        for col in model.feature_names_in_:
            if col not in df_features.columns:
                df_features[col] = 0.0
        # Riordina colonne secondo il training
        df_features = df_features[model.feature_names_in_]

    # Predizione
    prediction_code = model.predict(df_features)[0]
    prediction_label = LABEL_MAP.get(prediction_code, "UNKNOWN")
    
    print(f"[INFERENZA] Ordine {order_id} -> Chunk Status: {prediction_label} ({prediction_code})")

    # Salvataggio nel Log dell'Ordine
    log_file = Path("orders_data") / str(order_id) / "predictions.log"
    with open(log_file, "a") as f:
        import time
        ts = int(time.time())
        f.write(f"{ts},{prediction_code},{prediction_label}\n")

if __name__ == "__main__":
    if len(sys.argv) < 3:
        print("Uso: python process_chunk.py <ORDER_ID> <PATH_DATI_RAW>")
        print("Es: python process_chunk.py ORD-001 ../Sensore/cli/build/20251229_...")
        sys.exit(1)
        
    order_id = sys.argv[1]
    data_path = sys.argv[2]
    
    process_chunk(order_id, data_path)