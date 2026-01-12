import os
import sys
import subprocess
import shutil
import time
import argparse
from pathlib import Path

# --- CONFIGURAZIONE PERCORSI ---
BASE_DIR = Path(__file__).resolve().parent.parent 
SENSOR_BUILD_DIR = BASE_DIR / "Sensore" / "cli" / "build"
SENSOR_EXECUTABLE = SENSOR_BUILD_DIR / "cli_example"
DATA_READING_DIR = BASE_DIR / "Lettura Dati"
ORDERS_DATA_DIR = DATA_READING_DIR / "orders_data"
VENV_PYTHON = DATA_READING_DIR / ".env" / "bin" / "python3"


def get_latest_directory(parent_dir):
    try:
        dirs = [d for d in parent_dir.iterdir() if d.is_dir()]
        if not dirs: return None
        return max(dirs, key=os.path.getmtime)
    except Exception as e:
        print(f"[ERR] Errore ricerca cartella: {e}")
        return None

def cleanup_raw_data(order_dir):
    """Cancella le sottocartelle raw (dati pesanti) usando SUDO."""
    print(f"[CLEANUP] Pulizia dati raw in {order_dir}...")
    count = 0
    
    # Itera sugli elementi nella cartella dell'ordine
    for item in order_dir.iterdir():
        # Identifica le cartelle di acquisizione 
        if item.is_dir() and item.name[0].isdigit(): 
            try:
                # Usa SUDO per forzare la rimozione (i file sono di root)
                subprocess.run(["sudo", "rm", "-rf", str(item)], check=True)
                count += 1
            except subprocess.CalledProcessError as e:
                print(f"[WARN] Impossibile cancellare {item.name}: {e}")
                
    print(f"[CLEANUP] Rimossi {count} chunk raw.")


def run_cycle(order_id, finalize_mode=False):
    target_order_dir = ORDERS_DATA_DIR / str(order_id)
    target_order_dir.mkdir(parents=True, exist_ok=True)

    # --- MODALITÀ FINALIZZAZIONE ---
    if finalize_mode:
        print(f"\nINALIZZAZIONE ORDINE: {order_id}")
        
        # Chiama lo script di finalizzazione e genera JSON report
        if not VENV_PYTHON.exists():
            print(f"[ERR] Venv python non trovato: {VENV_PYTHON}")
            sys.exit(1)

        cmd_finalize = [
            str(VENV_PYTHON),
            "finalize_order.py",
            str(order_id)
        ]
        
        try:
            subprocess.run(cmd_finalize, cwd=DATA_READING_DIR, check=True)
            # Se successo, pulisce i dati pesanti
            cleanup_raw_data(target_order_dir)
            print("Ordine chiuso e archiviato.")
        except subprocess.CalledProcessError:
            print("[ERR] Errore durante la finalizzazione.")
            sys.exit(1)
            
        return

    # --- MODALITÀ NORMALE (ACQUISIZIONE) ---
    print(f"\nAVVIO CICLO INFERENZA - ORDINE: {order_id}")

    # ACQUISIZIONE DATI (10 SECONDI)
    print("[INFO] Acquisizione sensore in corso...")
    if not SENSOR_EXECUTABLE.exists():
        print(f"[ERR] Eseguibile non trovato: {SENSOR_EXECUTABLE}")
        sys.exit(1)

    try:
        subprocess.run(["sudo", "./cli_example", "-t", "10"], cwd=SENSOR_BUILD_DIR, check=True)
    except subprocess.CalledProcessError as e:
        print(f"[ERR] Errore acquisizione: {e}")
        sys.exit(1)

    #  RECUPERO DATI
    latest_data_folder = get_latest_directory(SENSOR_BUILD_DIR)
    if not latest_data_folder or not latest_data_folder.name[0].isdigit():
        print("[ERR] Nessuna cartella dati valida trovata.")
        sys.exit(1)
    print(f"[INFO] Acquisito: {latest_data_folder.name}")

    #  SPOSTAMENTO
    dest_path = target_order_dir / latest_data_folder.name
    if dest_path.exists():
        subprocess.run(["sudo", "rm", "-rf", str(dest_path)])

    subprocess.run(["sudo", "mv", str(latest_data_folder), str(dest_path)], check=True)

    #  INFERENZA
    print(f"[AI] Analisi dati...")
    cmd_process = [
        str(VENV_PYTHON),
        "process_chunk.py", 
        str(order_id),       
        str(dest_path)       
    ]
    try:
        subprocess.run(cmd_process, cwd=DATA_READING_DIR, check=True)
    except subprocess.CalledProcessError as e:
        print(f"[ERR] Errore inferenza: {e}")

    print("Ciclo completato.\n")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Gestore Ciclo Inferenza IoT")
    parser.add_argument("order_id", type=str, help="ID dell'ordine")
    parser.add_argument("--finalize", action="store_true", help="Finalizza l'ordine e pulisce i dati raw")
    
    args = parser.parse_args()
    run_cycle(args.order_id, args.finalize)