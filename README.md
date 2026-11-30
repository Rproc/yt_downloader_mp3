# YouTube → MP3 320 kbps (Qt + yt-dlp + FFmpeg)

Aplicativo desktop em **Python + PySide6 (Qt 6)** para extrair áudio do YouTube na melhor qualidade disponível e converter para **MP3 320 kbps CBR** (ou salvar no formato original sem recodificação), com capa (thumbnail) e metadados ID3 embutidos.

---

## Recursos

- **Extração em MP3 320 kbps CBR:** baixa o melhor stream de áudio disponibilizado pelo YouTube (`bestaudio/best`) via `yt-dlp` e converte via **FFmpeg** (`-b:a 320k`, ID3v2.3).
- **Transparência da fonte:** ao clicar em **Analisar**, exibe título, canal, duração, miniatura e o codec/bitrate real do stream original no YouTube (ex.: `AAC ~129 kbps` ou `OPUS ~160 kbps`).
- **Verificação real com FFprobe:** após a conversão, inspeciona o arquivo salvo e confirma codec, bitrate real, taxa de amostragem, tamanho e presença de capa embutida.
- **Formatos disponíveis:** MP3 320 / 256 / 192 kbps CBR ou **Áudio original** (Opus/M4A sem re-encode).
- **Temas alternáveis ao vivo (Menu Tema):**
  - **Clássico (VLC / MPC)** *(padrão)*: visual tradicional de utilitário/player desktop com caixas de grupo (`QGroupBox`), ícones vetoriais clássicos, viewport rebaixado e barra de status inferior.
  - **Moderno (Escuro)**: visual escuro com cards arredondados.
- **Extras:** suporte opcional a playlists, cookies de navegador (para YouTube Premium 256 kbps ou vídeos restritos), cancelamento de download, histórico com duplo clique para revelar no Explorer e memória da última pasta utilizada.

---

## Como Executar

- Dê duplo clique no atalho **`YouTube MP3.lnk`** na pasta raiz ou em **`run.bat`**.
- Ou via terminal:

```powershell
cd yt_mp3_downloader
.\.venv\Scripts\python.exe main.py
```

Também é possível passar uma URL diretamente como argumento:

```powershell
.\.venv\Scripts\python.exe main.py "https://www.youtube.com/watch?v=fprFSOPLPZw"
```

---

## Testes Automatizados

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s . -p "test_*.py" -v
```

---

## Gerar Executável Standalone (`.exe` no Windows)

```powershell
.\.venv\Scripts\python.exe make_icon.py
.\.venv\Scripts\pyinstaller.exe --noconfirm --clean --windowed --onedir --name YouTubeMP3 --icon app_icon.ico --add-data "app_icon.ico;." --collect-all yt_dlp_ejs --collect-data certifi --exclude-module PySide6.QtWebEngineCore --exclude-module PySide6.QtWebEngineWidgets --exclude-module PySide6.QtQuick --exclude-module PySide6.QtQml --exclude-module PySide6.Qt3DCore main.py
```

O executável é gerado em `dist\YouTubeMP3\YouTubeMP3.exe`.
