# NY Video - generatore automatico di video pronti per YouTube

Questo progetto genera video MP4 e prepara titolo, descrizione e tag da copiare in YouTube Studio. **Non carica i video su YouTube**: il caricamento viene fatto manualmente dall'utente.

## Cosa fa ogni giorno

Il workflow GitHub Actions parte ogni giorno alle 00:00 UTC (01:00 in Italia in inverno, 02:00 in estate), così i file hanno molte ore per essere generati prima della prima pubblicazione. Può anche essere avviato manualmente dalla scheda Actions.

A ogni esecuzione, per impostazione predefinita:

1. Cerca immagini su Openverse usando i temi definiti in `make_videos.py`.
2. Filtra i risultati per licenze CC0, Public Domain Mark e CC BY.
3. Scarica una nuova immagine e prepara i crediti da inserire nella descrizione.
4. Sceglie una traccia MP3 dalla cartella `audio/`; la musica viene ripetuta fino alla durata del video.
5. Crea fino a 6 video MP4 da 1 ora ciascuno, con audio AAC stereo a 64 kbit/s per ridurre il peso dei file.
6. Crea un file `video_XX_dati.txt` con titolo, descrizione, tag e informazioni sul video.
7. Consegna i file come artifact scaricabile della run GitHub Actions.

## Come scaricare i risultati

1. Apri la repository su GitHub.
2. Vai su **Actions**.
3. Apri l'ultima esecuzione completata di **Genera video pronti per YouTube**.
4. Scorri fino alla sezione **Artifacts** in fondo alla pagina.
5. Scarica `ny-video-N` ed estrai lo ZIP sul computer.
6. Per ogni MP4, apri il file TXT con lo stesso numero e copia titolo, descrizione e tag in YouTube Studio.
7. Carica il video manualmente e, se vuoi rispettare gli orari indicati, usa la programmazione di YouTube Studio.

## Orari di pubblicazione giornalieri

I file TXT indicano già l'orario da assegnare a ciascun video (ora italiana, fuso `Europe/Rome`):

- `video_01` e `video_02`: **15:00**.
- `video_03` e `video_04`: **17:00**.
- `video_05` e `video_06`: **19:00**.

Questi sono promemoria per la programmazione manuale: il workflow genera i file, ma non pubblica né programma i video su YouTube.

Gli artifact sono conservati per **1 giorno** per limitare lo spazio occupato. Scarica i risultati entro quel periodo.

## Impostazioni facoltative

In **Settings → Secrets and variables → Actions → Variables** puoi impostare:

- `DURATION_HOURS`: durata di ogni video in ore. Predefinito: `1`. Valori consentiti: maggiore di 0 e fino a 12.
- `VIDEOS_PER_RUN`: quanti video creare a ogni esecuzione. Predefinito: `6`. Valori consentiti: da 1 a 6.

Non serve creare GitHub Secrets per YouTube. La variabile `PRIVACY` non viene più utilizzata.

## File del progetto

- `make_videos.py`: cerca immagini, sceglie l'audio, crea MP4 più leggeri e schede dati con gli orari di pubblicazione.
- `.github/workflows/daily.yml`: avvia la generazione e conserva i risultati come artifact.
- `audio/`: contiene le tracce MP3.
- `state.json`: conserva il conteggio dell'audio e gli ultimi titoli.
- `used_ids.txt`: evita di riutilizzare gli stessi ID immagine.
- `output/`: viene creata durante l'esecuzione; contiene i video e i file TXT.

## Licenze e controlli

Openverse è un motore di ricerca, non il proprietario delle immagini e non garantisce che i dati di licenza siano corretti. Prima di caricare un video, verifica la pagina originale e i termini della singola immagine. Verifica anche che la musica MP3 sia autorizzata per il tipo di pubblicazione che intendi fare.

Il progetto non garantisce che ogni esecuzione riesca: Openverse, GitHub Actions, FFmpeg e i limiti di spazio o tempo possono causare errori. Controlla sempre la run e scarica gli artifact entro la scadenza.
