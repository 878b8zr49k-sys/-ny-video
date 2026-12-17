# NY Video - aggiornamento Openverse

## Cosa cambia
- Le immagini vengono cercate e scaricate automaticamente tramite API Openverse.
- Non serve `UNSPLASH_KEY`.
- La ricerca accetta solo risultati marcati CC0, Public Domain Mark o CC BY.
- Nel testo del video vengono aggiunti autore, pagina originale e licenza.
- Gli ID delle immagini già usate vengono salvati in `used_ids.txt`.
- I temi da cercare si modificano all'inizio di `make_and_upload.py`, nella lista `IMAGE_THEMES`.

## File da sostituire
1. `make_and_upload.py`
2. `.github/workflows/daily.yml`

`requirements.txt`, `state.json`, `used_ids.txt` e la cartella `audio/` restano invariati.

## Secrets GitHub
In Settings -> Secrets and variables -> Actions -> Repository secrets devono esserci:
- `YT_CLIENT_ID`
- `YT_CLIENT_SECRET`
- `YT_REFRESH_TOKEN`

Non creare più `UNSPLASH_KEY`: questa versione non la usa.
Non condividere mai questi valori in chat o inserirli nei file.

## Variables GitHub per il primo test
In Settings -> Secrets and variables -> Actions -> Variables imposta:
- `DURATION_HOURS` = `0.02` (circa 72 secondi)
- `VIDEOS_PER_RUN` = `1`
- `PRIVACY` = `private`

Dopo aver controllato il video privato su YouTube Studio, si potranno ripristinare:
- `DURATION_HOURS` = `1`
- `VIDEOS_PER_RUN` = `6`
- `PRIVACY` = `private` finché non decidi consapevolmente di cambiarlo.

## Importante sulle licenze
Openverse è un motore di ricerca, non il proprietario delle immagini e non garantisce che i dati di licenza siano corretti. Il programma applica un filtro prudenziale e aggiunge i crediti, ma prima di rendere un video pubblico è opportuno verificare la pagina originale e i termini della singola immagine. Anche il file audio deve essere utilizzabile su YouTube.

## Pianificazione
Il workflow parte ogni giorno alle 15:00 UTC: in Italia sono le 16:00 in inverno e le 17:00 in estate.
