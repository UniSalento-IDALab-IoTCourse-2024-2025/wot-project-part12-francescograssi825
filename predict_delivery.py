import joblib
import pandas as pd
import numpy as np

# --- CONFIGURAZIONE PESI ---
# Più è alto il peso, più grave è l'evento
WEIGHTS = {
    0: 0,    # VERY_POSITIVE
    1: 1,    # POSITIVE
    2: 5,    # MEDIUM
    3: 25,   # NEGATIVE
    4: 100   # VERY_NEGATIVE (Basta un evento o pochi per bocciare)
}

# Mappatura inversa per stampare i risultati
LABEL_MAP = {0: 'VERY_POSITIVE', 1: 'POSITIVE', 2: 'MEDIUM', 3: 'NEGATIVE', 4: 'VERY_NEGATIVE'}

class DeliveryAnalyzer:
    def __init__(self, model_path="modello_consegna.pkl"):
        print(f"[INIT] Caricamento modello da {model_path}...")
        try:
            self.model = joblib.load(model_path)
        except FileNotFoundError:
            raise Exception("Modello non trovato! Esegui prima train_model.py")

    def predict_chunk(self, features_dict):
        """
        Fa l'inferenza su un singolo blocco di 10 secondi.
        features_dict: dizionario con le chiavi (acc_x_mean, temp_current, ecc.)
        """
        # Convertiamo il dizionario in DataFrame (formato atteso dal modello)
        df = pd.DataFrame([features_dict])
        
        # Predizione (restituisce numero 0-4)
        prediction = self.model.predict(df)[0]
        return prediction

    def calculate_final_verdict(self, predictions_list):
        """
        Calcola lo stato finale della consegna basandosi sulla media ponderata dei danni.
        """
        total_samples = len(predictions_list)
        if total_samples == 0:
            return "UNKNOWN"

        damage_score = 0
        counts = {0:0, 1:0, 2:0, 3:0, 4:0}

        # Calcolo somma pesata
        for pred in predictions_list:
            counts[pred] += 1
            damage_score += WEIGHTS[pred]

        # Normalizziamo il punteggio sulla durata del viaggio?
        # Opzione A: Punteggio Assoluto (Meglio per rilevare singoli urti forti)
        # Opzione B: Punteggio Medio (Meglio per vibrazioni continue)
        
        # Usiamo un approccio Ibrido:
        # Se c'è anche solo UN Very Negative -> Score esplode
        
        print("\n--- REPORT CONSEGNA ---")
        print(f"Durata Analizzata: {total_samples * 10} secondi")
        print(f"Distribuzione Eventi:")
        for k, v in counts.items():
            print(f"  - {LABEL_MAP[k]}: {v}")
        
        print(f"Punteggio Danno Totale: {damage_score}")

        # --- LOGICA DELLE SOGLIE ---
        # Definiamo le soglie per il giudizio finale
        
        # Se il punteggio danno supera 100 (es. 1 Very Neg, o 4 Neg), è andata male.
        if damage_score >= 100:
            return "VERY_NEGATIVE"  # Merce danneggiata
        
        elif damage_score >= 50:
            return "NEGATIVE"       # Merce a rischio
            
        elif damage_score >= 20:
            return "MEDIUM"         # Trasporto non ottimale
            
        elif damage_score >= 5:
            return "POSITIVE"       # Trasporto buono
            
        else:
            return "VERY_POSITIVE"  # Trasporto perfetto

# --- ESEMPIO DI UTILIZZO ---
if __name__ == "__main__":
    # 1. Carichiamo un po' di dati dal dataset per simulare una consegna
    df = pd.read_csv("dataset_test.csv")
    
    analyzer = DeliveryAnalyzer()
    
    # SIMULAZIONE 1: Consegna Perfetta
    print("\n>>> SIMULAZIONE 1: Viaggio tranquillo")
    # Prendiamo 10 campioni a caso che sono VERY_POSITIVE
    samples_ok = df[df['label'] == 'VERY_POSITIVE'].sample(10).drop('label', axis=1).to_dict('records')
    preds_ok = [analyzer.predict_chunk(s) for s in samples_ok]
    result = analyzer.calculate_final_verdict(preds_ok)
    print(f"GIUDIZIO FINALE: {result}")

    # SIMULAZIONE 2: Consegna con Incidente
    print("\n>>> SIMULAZIONE 2: Caduta del pacco")
    # 9 campioni OK + 1 VERY_NEGATIVE
    samples_mix = df[df['label'] == 'VERY_POSITIVE'].sample(9).drop('label', axis=1).to_dict('records')
    sample_bad = df[df['label'] == 'VERY_NEGATIVE'].sample(1).drop('label', axis=1).to_dict('records')[0]
    
    all_samples = samples_mix + [sample_bad]
    preds_mix = [analyzer.predict_chunk(s) for s in all_samples]
    
    result = analyzer.calculate_final_verdict(preds_mix)
    print(f"GIUDIZIO FINALE: {result}")