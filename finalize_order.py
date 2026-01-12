import sys
import json
import numpy as np
from pathlib import Path

# --- CONFIGURAZIONE ---
SEVERITY_MAP = {
    'VERY_POSITIVE': 0.0, 'POSITIVE': 2.0, 'MEDIUM': 15.0,
    'NEGATIVE': 60.0, 'VERY_NEGATIVE': 100.0
}


RIDER_POINTS_MAP = {
    'VERY_POSITIVE': 30,  
    'POSITIVE': 20,       
    'MEDIUM': 5,          
    'NEGATIVE': 0,        
    'VERY_NEGATIVE': -5    
}

TEMP_THRESHOLDS = {
    'CRITICAL': {'limit': 15.0, 'penalty': 40},
    'HIGH':     {'limit': 10.0, 'penalty': 20},
    'MEDIUM':   {'limit': 5.0,  'penalty': 5},
}

def finalize(order_id):
    base_dir = Path("orders_data") / str(order_id)
    log_file = base_dir / "predictions.log"
    state_file = base_dir / "temp_history_state.json"
    report_file = base_dir / "final_report.json"
    
    if not log_file.exists():
        print(f"[ERR] Nessun log trovato per l'ordine {order_id}")
        return False

    chunk_severities = []
    counts = {k: 0 for k in SEVERITY_MAP.keys()}

    try:
        with open(log_file, 'r') as f:
            for line in f:
                parts = line.strip().split(',')
                if len(parts) < 3: continue
                label = parts[2]
                if label in SEVERITY_MAP:
                    chunk_severities.append(SEVERITY_MAP[label])
                    counts[label] += 1
    except Exception as e:
        print(f"[ERR] Errore lettura log: {e}")
        return False

    total_chunks = len(chunk_severities)
    

    if total_chunks == 0:
        avg_sev, max_sev, motion_score = 0.0, 0.0, 0.0
    else:

        avg_sev = np.mean(chunk_severities)
        
  
        max_sev = np.max(chunk_severities)
        

        motion_score = (avg_sev * 0.3) + (max_sev * 0.7)

    # Analisi Termica
    temp_penalty = 0.0
    t_min, t_max, t_delta = 0.0, 0.0, 0.0
    if state_file.exists():
        try:
            with open(state_file, 'r') as f:
                state = json.load(f)
                t_min = state.get('min', 0.0)
                t_max = state.get('max', 0.0)
                t_delta = t_max - t_min if t_min <= t_max else 0.0
                
                if t_delta >= TEMP_THRESHOLDS['CRITICAL']['limit']: temp_penalty = TEMP_THRESHOLDS['CRITICAL']['penalty']
                elif t_delta >= TEMP_THRESHOLDS['HIGH']['limit']: temp_penalty = TEMP_THRESHOLDS['HIGH']['penalty']
                elif t_delta >= TEMP_THRESHOLDS['MEDIUM']['limit']: temp_penalty = TEMP_THRESHOLDS['MEDIUM']['penalty']
        except: pass

    # Score Danno (0 = Perfetto, 100 = Rotto)
    final_score = min(100.0, motion_score + temp_penalty)
    
    # --- ASSEGNAZIONE STATUS ---
    if final_score >= 80: status = "VERY_NEGATIVE"
    elif final_score >= 50: status = "NEGATIVE"
    elif final_score >= 20: status = "MEDIUM"
    elif final_score >= 5: status = "POSITIVE"
    else: status = "VERY_POSITIVE"

    # --- CALCOLO PUNTI RIDER ---
    rider_points = RIDER_POINTS_MAP.get(status, 0)

    # Creazione Report JSON
    report_data = {
        "order_id": order_id,
        "final_status": status,         
        "rider_points": rider_points,    
        "damage_score": round(final_score, 2), 
        "duration_minutes": round((total_chunks * 10) / 60, 2),
        "events_count": counts,
        "motion_stats": {
            "avg_stress": round(avg_sev, 2),
            "peak_trauma": round(max_sev, 2)
        },
        "thermal_stats": {
            "min_temp": round(t_min, 2),
            "max_temp": round(t_max, 2),
            "delta_temp": round(t_delta, 2),
            "penalty": temp_penalty
        }
    }

    with open(report_file, 'w') as f:
        json.dump(report_data, f, indent=4)

    print(f"\n[REPORT] Ordine {order_id} finalizzato.")
    print(f"Status: {status} | Damage Score: {final_score:.1f}")
    print(f">>> PUNTI RIDER ASSEGNATI: {rider_points}")
    print(f"[FILE] Salvato in: {report_file}")
    return True

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Uso: python finalize_order.py <ORDER_ID>")
        sys.exit(1)
    finalize(sys.argv[1])