# FastGo Inference Engine

Questo modulo gestisce l'analisi dei dati sensoriali per il monitoraggio delle consegne. Il sistema orchestra l'acquisizione dei dati dai sensori (tramite eseguibile C++), estrae le feature, esegue l'inferenza tramite un modello Machine Learning e genera un report finale sulla qualità del trasporto.

## Struttura del Repository

.
├── run_inference_cycle.py   # Script principale: orchestra acquisizione, analisi e archiviazione
├── process_chunk.py         # Analizza un singolo blocco di dati (10s) usando il modello ML
├── finalize_order.py        # Genera il report finale, calcola il punteggio di danno e i punti rider
├── feature_extractor.py     # Classe per il calcolo delle feature statistiche (media, std, rms)
├── sensor_manager.py        # Utility per la gestione dell'eseguibile di acquisizione C++
├── predict_delivery.py      # Classe wrapper per il caricamento del modello e la predizione
└── README.md                # Documentazione del modulo

## Prerequisiti

Il modulo richiede Python 3 e le seguenti librerie per l'elaborazione scientifica e il caricamento del modello:

* numpy
* pandas
* joblib
* scikit-learn (necessario per il modello serializzato)

Inoltre, è necessario che il file del modello addestrato (`modello_consegna.pkl`) sia presente nella directory di lavoro o nel percorso specificato negli script.

## Funzionamento

Il sistema opera in due modalità principali gestite dallo script `run_inference_cycle.py`:

1. Modalità Ciclo (Acquisizione e Inferenza)
Viene eseguita periodicamente durante il trasporto.
* Avvia l'eseguibile C++ per acquisire 10 secondi di dati.
* Sposta i dati nella cartella dell'ordine (`orders_data/<ORDER_ID>`).
* Estrae le feature (accelerometro, giroscopio, temperatura, pressione).
* Esegue l'inferenza per classificare l'evento (es. VERY_POSITIVE, NEGATIVE).
* Registra il risultato nel log dell'ordine.

Comando:
python3 run_inference_cycle.py <ORDER_ID>

2. Modalità Finalizzazione
Viene eseguita al termine della consegna.
* Legge lo storico delle predizioni e dei dati termici.
* Calcola un "Damage Score" da 0 a 100.
* Assegna un punteggio al Rider.
* Genera un file `final_report.json`.
* Esegue la pulizia dei dati grezzi (raw) per risparmiare spazio.

Comando:
python3 run_inference_cycle.py <ORDER_ID> --finalize

## Logica di Scoring

Il sistema valuta la qualità del trasporto basandosi su due fattori: stress meccanico (urti/vibrazioni) e stress termico.

Classificazione Eventi (Modello ML)
* VERY_POSITIVE (Peso 0): Nessun problema.
* POSITIVE (Peso 1): Vibrazioni lievi.
* MEDIUM (Peso 5): Urti moderati.
* NEGATIVE (Peso 25): Urti forti.
* VERY_NEGATIVE (Peso 100): Caduta o impatto critico.

Soglie Punteggio Finale (Damage Score)
Il punteggio varia da 0 (Perfetto) a 100 (Danneggiato).
* < 5: VERY_POSITIVE (+30 Punti Rider)
* < 20: POSITIVE (+20 Punti Rider)
* < 50: MEDIUM (+5 Punti Rider)
* < 80: NEGATIVE (0 Punti Rider)
* >= 80: VERY_NEGATIVE (-5 Punti Rider)

## Output

Al termine della finalizzazione, viene generato un file `final_report.json` contenente:
* Status finale della consegna.
* Punti assegnati al rider.
* Statistiche termiche (min, max, delta).
* Conteggio degli eventi rilevati.