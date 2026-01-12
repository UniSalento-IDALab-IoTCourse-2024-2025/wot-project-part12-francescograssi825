import json
import numpy as np
import os
from pathlib import Path

class FeatureExtractor:
    def __init__(self, order_id, orders_base_path="orders_data"):
        self.order_id = order_id
        # Creazione cartella per i dati persistenti dell'ordine
        self.order_dir = Path(orders_base_path) / str(order_id)
        self.order_dir.mkdir(parents=True, exist_ok=True)
        self.state_file = self.order_dir / "temp_history_state.json"

    def get_sensitivity(self, data_folder):
        """Legge le sensibilità dal file acquisition_info.json."""
        sensitivities = {}
        try:
            info_path = data_folder / "acquisition_info.json"
            if info_path.exists():
                with open(info_path, 'r') as f:
                    info = json.load(f)
                    components = info['devices'][0]['components']
                    for comp in components:
                        for name, data in comp.items():
                            if 'sensitivity' in data:
                                sensitivities[name] = data['sensitivity']
        except Exception as e:
            print(f"[WARN] Impossibile leggere sensibilità: {e}. Uso default.")
        return sensitivities

    def update_temp_history(self, current_temp):
        """
        Aggiorna lo storico temperatura persistente per l'ordine.
        Usa somma e somma quadrati per calcolare media e std incrementali.
        """
        if self.state_file.exists():
            with open(self.state_file, 'r') as f:
                state = json.load(f)
        else:
            state = {"count": 0, "sum": 0.0, "sum_sq": 0.0, "min": 100.0, "max": -100.0}

        # Aggiornamento statistiche
        state["count"] += 1
        state["sum"] += current_temp
        state["sum_sq"] += current_temp ** 2
        state["min"] = min(state["min"], current_temp)
        state["max"] = max(state["max"], current_temp)

        # Calcolo statistiche storiche
        mean = state["sum"] / state["count"]
        
        # Varianza
        variance = (state["sum_sq"] / state["count"]) - (mean ** 2)
        std = np.sqrt(max(0, variance)) # Max 0 per evitare errori di precisione float

        # Salvataggio stato aggiornato
        with open(self.state_file, 'w') as f:
            json.dump(state, f)

        return mean, std, state["min"], state["max"]

    def extract(self, data_folder_path):
        data_folder = Path(data_folder_path)
        if not data_folder.exists():
            print(f"[ERR] Cartella dati non trovata: {data_folder}")
            return None

        sens = self.get_sensitivity(data_folder)
        features = {}

        # ---  ACCELEROMETRO (lsm6dsv16x_acc) ---
        s_acc = sens.get('lsm6dsv16x_acc', 0.000488) 
        try:
            with open(data_folder / "lsm6dsv16x_acc.json") as f:
                d = json.load(f)
                if d:
                    # Conversi9ne dati grezzi in dati fisici 
                    arr = np.array([[x['x'], x['y'], x['z']] for x in d]) * s_acc
                    for i, ax in enumerate(['x', 'y', 'z']):
                        signal = arr[:, i]
                        features[f'acc_{ax}_mean'] = np.mean(signal)
                        features[f'acc_{ax}_std'] = np.std(signal)
                        features[f'acc_{ax}_min'] = np.min(signal)
                        features[f'acc_{ax}_max'] = np.max(signal)
                        features[f'acc_{ax}_rms'] = np.sqrt(np.mean(signal**2))
        except FileNotFoundError: pass

        # ---  GIROSCOPIO (lsm6dsv16x_gyro) ---
        s_gyro = sens.get('lsm6dsv16x_gyro', 0.140)
        try:
            with open(data_folder / "lsm6dsv16x_gyro.json") as f:
                d = json.load(f)
                if d:
                    arr = np.array([[x['x'], x['y'], x['z']] for x in d]) * s_gyro
                    for i, ax in enumerate(['x', 'y', 'z']):
                        signal = arr[:, i]
                        features[f'gyro_{ax}_mean'] = np.mean(signal)
                        features[f'gyro_{ax}_std'] = np.std(signal)
                        features[f'gyro_{ax}_min'] = np.min(signal)
                        features[f'gyro_{ax}_max'] = np.max(signal)
                        features[f'gyro_{ax}_rms'] = np.sqrt(np.mean(signal**2))
        except FileNotFoundError: pass

        # ---  MAGNETOMETRO (lis2mdl_mag) ---
        s_mag = sens.get('lis2mdl_mag', 0.0015)
        try:
            with open(data_folder / "lis2mdl_mag.json") as f:
                d = json.load(f)
                if d:
                    arr = np.array([[x['x'], x['y'], x['z']] for x in d]) * s_mag
                    for i, ax in enumerate(['x', 'y', 'z']):
                        signal = arr[:, i]
                        features[f'mag_{ax}_mean'] = np.mean(signal)
                        features[f'mag_{ax}_std'] = np.std(signal)
                        features[f'mag_{ax}_min'] = np.min(signal)
                        features[f'mag_{ax}_max'] = np.max(signal)
                        features[f'mag_{ax}_rms'] = np.sqrt(np.mean(signal**2))
        except FileNotFoundError: pass

        # --- TEMPERATURA (stts22h_temp) ---
        try:
            with open(data_folder / "stts22h_temp.json") as f:
                d = json.load(f)
                if d:
                    temps = np.array([x['value'] for x in d])
                    current_temp_mean = np.mean(temps)
                    
                    # Aggiornamento storico persistente
                    h_mean, h_std, h_min, h_max = self.update_temp_history(current_temp_mean)
                    
                    features['temp_current'] = current_temp_mean
                    features['temp_history_mean'] = h_mean
                    features['temp_history_std'] = h_std
                    features['temp_history_min'] = h_min
                    features['temp_history_max'] = h_max
        except FileNotFoundError: pass

        # --- PRESSIONE (lps22df_press) ---
        try:
            with open(data_folder / "lps22df_press.json") as f:
                d = json.load(f)
                if d:
                    press = np.array([x['value'] for x in d])
                    features['press_mean'] = np.mean(press)
                    features['press_std'] = np.std(press)
        except FileNotFoundError: pass

        return features