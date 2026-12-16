# NY Video - guida rapida

## File inclusi
- `make_and_upload.py`: crea il video e lo carica su YouTube.
- `requirements.txt`: librerie Python.
- `.github/workflows/daily.yml`: automazione giornaliera GitHub Actions.
- `audio/`: carica qui almeno un MP3 (meglio due o più).
- `state.json` e `used_ids.txt`: memoria dei video e delle immagini già usate.

## Prima di attivare
1. Carica tutti i file e le cartelle mantenendo la struttura.
2. Carica almeno un MP3 dentro `audio/`.
3. In GitHub vai su Settings -> Secrets and variables -> Actions -> New repository secret.
4. Crea questi 4 Secrets:
   - `UNSPLASH_KEY`
   - `YT_CLIENT_ID`
   - `YT_CLIENT_SECRET`
   - `YT_REFRESH_TOKEN`
5. In Settings -> Secrets and variables -> Actions -> Variables puoi creare:
   - `DURATION_HOURS` = `1`
   - `PRIVACY` = `private`

## Test
Apri Actions -> "Crea e carica video" -> Run workflow.
Il primo test è impostato su `private`: il video non sarà pubblico.
Controlla il risultato su YouTube Studio prima di cambiare `PRIVACY`.

## Attenzione
- Non inserire mai chiavi API, token o password nei file del repository.
- Non caricare file `client_secret*.json` o token OAuth su GitHub.
- Il video attuale usa una singola immagine statica per tutta la durata e una traccia audio in loop.
- Assicurati di avere i diritti necessari per usare l'audio e che l'immagine rispetti i termini Unsplash.
- La pianificazione è alle 15:00 UTC: in Italia corrisponde alle 16:00 in inverno e alle 17:00 in estate.
- GitHub Actions può avere limiti di durata e disponibilità; un video di un'ora può richiedere tempo e spazio di elaborazione.
