import os
import sys
import subprocess
import json
import time
import glob
from pathlib import Path


CURRENT_DIR = Path(__file__).parent.absolute()
ROOT_DIR = CURRENT_DIR.parent
CLI_BUILD_DIR = ROOT_DIR / "Sensore" / "cli" / "build"
CLI_EXECUTABLE = CLI_BUILD_DIR / "cli_example"

class SensorManager:
    def __init__(self):
        self.verify_paths()

    def verify_paths(self):
        """Verifica che l'eseguibile C++ esista."""
        if not CLI_EXECUTABLE.exists():
            print(f"[ERRORE] Eseguibile C++ non trovato in: {CLI_EXECUTABLE}")
            print("Esegui 'cmake' e 'make' nella cartella cli/build prima di lanciare questo script.")
            sys.exit(1)

    def run_acquisition(self, duration_sec):
        """Avvia l'acquisizione C++, attende e restituisce il percorso dati."""
        print(f"\n[INFO] Avvio acquisizione per {duration_sec} secondi...")
        
        # Comando: sudo ./cli_example -t <duration>
        cmd = ["sudo", str(CLI_EXECUTABLE), "-t", str(duration_sec)]
        
        try:
            # cwd=CLI_BUILD_DIR è fondamentale perché il C++ crea la cartella 
            # nella directory di lavoro corrente
            result = subprocess.run(cmd, cwd=CLI_BUILD_DIR, check=True)
        except subprocess.CalledProcessError as e:
            print(f"[ERRORE] Il processo C++ è terminato con errore: {e}")
            return None

        print("[INFO] Acquisizione terminata. Elaborazione dati...")
        return self.get_latest_data_folder()

    def get_latest_data_folder(self):
        """Trova la cartella più recente creata in cli/build."""
        # Elenca tutte le directory in build che iniziano con '20' (anno)
        search_path = CLI_BUILD_DIR / "20*"
        dirs = glob.glob(str(search_path))
        
        if not dirs:
            print("[ERRORE] Nessuna cartella dati trovata.")
            return None
            
        # Ordina per data di modifica 
        latest_dir = max(dirs, key=os.path.getmtime)
        return Path(latest_dir)

    def parse_data(self, data_folder):
        """Legge i JSON, applica la sensibilità e restituisce un dizionario strutturato."""
        if not data_folder:
            return None

        print(f"[INFO] Lettura dati da: {data_folder.name}")
        
        # Lettura info di acquisizione per ottenere le sensibilità
        info_file = data_folder / "acquisition_info.json"
        sensitivities = {}
        
        if info_file.exists():
            with open(info_file, 'r') as f:
                info_json = json.load(f)
                try:
                    components = info_json['devices'][0]['components']
                    for comp in components:
                        # Ogni componente è un dict con una sola chiave (il nome del sensore)
                        for sensor_name, sensor_data in comp.items():
                            if 'sensitivity' in sensor_data:
                                sensitivities[sensor_name] = sensor_data['sensitivity']
                except (KeyError, IndexError) as e:
                    print(f"[WARN] Impossibile parsing completo acquisition_info: {e}")

        # Lettura dati
        results = {}
        json_files = list(data_folder.glob("*.json"))
        
        for jf in json_files:
            if jf.name == "acquisition_info.json":
                continue 
            
            sensor_name = jf.stem # toglie .json
            
            with open(jf, 'r') as f:
                raw_data = json.load(f)
            
            # conversione
            sensitivity = sensitivities.get(sensor_name, 1.0)
            processed_data = []
            
            is_scalar = "value" in raw_data[0] if raw_data else False
            
            for sample in raw_data:
                timestamp = sample['timestamp']
                
                if is_scalar:
                    # Press/Temp sono scalari
                    val = sample['value'] * sensitivity
                    processed_data.append({'ts': timestamp, 'val': val})
                else:
                    # Acc/Gyro/Mag sono RAW Int16, serve sensibilità
                    x = sample['x'] * sensitivity
                    y = sample['y'] * sensitivity
                    z = sample['z'] * sensitivity
                    processed_data.append({'ts': timestamp, 'x': x, 'y': y, 'z': z})
            
            results[sensor_name] = processed_data
            
            
            print(f"   -> {sensor_name}: {len(processed_data)} campioni caricati.")
            if processed_data:
                first = processed_data[0]
                if 'val' in first:
                    print(f"      Primo valore: {first['val']:.2f}")
                else:
                    print(f"      Primo vettore: X={first['x']:.2f}, Y={first['y']:.2f}, Z={first['z']:.2f}")

        return results


def main():
    manager = SensorManager()
    
    print("========================================")
    print("   IOT SENSOR MANAGER - Python Controller")
    print("========================================")
    print("Comandi disponibili:")
    print("  start <sec>  -> Avvia acquisizione per N secondi")
    print("  exit         -> Chiude lo script")
    print("========================================")

    while True:
        try:
            user_input = input("\n> ").strip().lower()
            parts = user_input.split()
            
            if not parts:
                continue
                
            cmd = parts[0]
            
            if cmd == "exit":
                print("Chiusura.")
                break
            
            elif cmd == "start":
                duration = 5 # Default
                if len(parts) > 1:
                    try:
                        duration = int(parts[1])
                    except ValueError:
                        print("Durata non valida, uso default 5s.")
                
                # Esecuzione
                folder = manager.run_acquisition(duration)
                
                # lettura e estrazione dati
                if folder:
                    data = manager.parse_data(folder)
                    print("[SUCCESS] Dati pronti in memoria per l'invio.")
                    
            else:
                print("Comando sconosciuto.")
                
        except KeyboardInterrupt:
            print("\nInterrotto dall'utente.")
            break
        except Exception as e:
            print(f"[EXCEPTION] {e}")

if __name__ == "__main__":
    main()