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

## Pré-requisitos

- **Python 3.10+**
- **FFmpeg** e **FFprobe** disponíveis no `PATH` do sistema

---

## Instalação e Execução

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python main.py
```

No Windows, após configurar o `.venv`, você também pode iniciar dando duplo clique em `run.bat` ou passar uma URL diretamente como argumento:

```powershell
.\.venv\Scripts\python.exe main.py "https://www.youtube.com/watch?v=<VIDEO_ID>"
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
