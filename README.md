<div align="center">

# GtaUmerla

### Console Visual Enhancement Studio / Студия улучшения изображения для консолей

[![Build](https://github.com/TechNoLimitDEV/GtaUmerla/actions/workflows/build-windows.yml/badge.svg)](https://github.com/TechNoLimitDEV/GtaUmerla/actions/workflows/build-windows.yml)
[![Latest Release](https://img.shields.io/github/v/release/TechNoLimitDEV/GtaUmerla?include_prereleases&label=latest%20beta)](https://github.com/TechNoLimitDEV/GtaUmerla/releases/latest)
[![License](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

**0.2.0 BETA · NVIDIA ONLY / ТОЛЬКО NVIDIA**

[Download latest EXE / Скачать последнюю версию](https://github.com/TechNoLimitDEV/GtaUmerla/releases/latest/download/GtaUmerla.exe) · [All releases / Все версии](https://github.com/TechNoLimitDEV/GtaUmerla/releases)

</div>

---

## 🇷🇺 Русский

GtaUmerla — Windows-компаньон для HDMI-захвата с PS5 и экранной постобработки изображения. Настраивайте цвет, свечение, резкость и эффекты, сравнивайте оригинал с обработкой и следите за производительностью.

> **ПУБЛИЧНАЯ БЕТА.** Сейчас поддерживаются только видеокарты NVIDIA. AMD пока не поддерживается. Ошибки, пожелания и запросы на совместимость видеокарт: [служба поддержки](https://t.me/Sokratsq).

### Скачать и запустить

1. Нажмите **[Скачать GtaUmerla.exe](https://github.com/TechNoLimitDEV/GtaUmerla/releases/latest/download/GtaUmerla.exe)**.
2. Запустите EXE в Windows 11 — Python устанавливать не нужно.
3. Подключите PS5 к HDMI IN карты захвата, а HDMI OUT/Passthrough — к телевизору.
4. В GtaUmerla выберите устройство и нажмите **Connect / Подключить**.

Драйвер карты захвата устанавливается отдельно. Для Smart HUD нужен Tesseract OCR. Lossless Scaling также является отдельной программой.

### Возможности 0.2.0 BETA

- **NVIDIA Performance Engine:** опциональный CUDA backend через CuPy, CUDA-операции OpenCV, мониторинг GPU, температуры и VRAM.
- **Adaptive Quality:** автоматическое снижение тяжёлых эффектов при превышении времени обработки кадра и восстановление качества при появлении запаса.
- **Smart HUD:** распознавание видимого текста заданий через OCR и оверлей поверх предпросмотра.
- Цветовые профили Vice City, Natural, Cinematic, Night Drive и Performance.
- Bloom, Glow, Shadow Lift, Sharpening, Fog, Film Grain и Vignette.
- Original / Processed / A-B, полноэкранный предпросмотр, Low Input Lag.
- Сохранение, импорт и экспорт пользовательских пресетов.
- Мониторинг GPU/VRAM/температуры и времени обработки кадров.

### Важно знать

Стандартный EXE работает без отдельной установки CUDA и использует CPU fallback, если CUDA backend недоступен в сборке. Для CUDA из исходников установите \`requirements-gpu.txt\` и используйте совместимый NVIDIA CUDA 12.x runtime. Проверьте показатели **Backend** и **CUDA use** — наличие NVIDIA само по себе не означает, что CUDA активна.

Smart HUD анализирует только видимые пиксели видеозахвата. Он не читает память игры и не отправляет изображения в сеть. Установите [Tesseract OCR](https://github.com/UB-Mannheim/tesseract/wiki), выберите \`tesseract.exe\` в настройках HUD и установите языковые данные English и/или Russian. OCR может ошибаться и показывает возможные цели, а не гарантированные инструкции.

Полноэкранный режим — это предпросмотр захваченного HDMI-сигнала, а не passthrough. Для минимальной задержки играйте через HDMI OUT карты захвата напрямую на телевизор. FPS приложения — скорость захвата/обработки, а не внутренний FPS PS5 и не результат LSFG.

Lossless Scaling в этой бета-версии можно запустить из приложения и сохранить желаемый профиль, но автоматическое изменение настроек LS/LSFG пока не интегрировано.

### Документация

- [Подробная инструкция на русском](README_RU.md)
- [English documentation](README_EN.md)
- [История изменений / Changelog](CHANGELOG.md)
- [Скачать релиз / Download a release](https://github.com/TechNoLimitDEV/GtaUmerla/releases)

---

## 🇬🇧 English

GtaUmerla is a Windows companion for PS5 HDMI capture and screen-space image post-processing. Tune color, glow, sharpness and visual effects, compare the original feed with the processed image, and monitor performance.

> **PUBLIC BETA.** NVIDIA GPUs only; AMD is not supported yet. Bug reports, suggestions and GPU compatibility requests: [support](https://t.me/Sokratsq).

### Download and launch

1. Click **[Download GtaUmerla.exe](https://github.com/TechNoLimitDEV/GtaUmerla/releases/latest/download/GtaUmerla.exe)**.
2. Run the EXE on Windows 11 — Python is not required.
3. Connect PS5 to the capture card HDMI IN and connect HDMI OUT/Passthrough to your TV.
4. Select the capture device in GtaUmerla and click **Connect / Подключить**.

Capture-card drivers are installed separately. Smart HUD requires Tesseract OCR. Lossless Scaling is a separate application.

### 0.2.0 BETA features

- **NVIDIA Performance Engine:** optional CuPy CUDA backend, OpenCV CUDA operations, GPU/temperature/VRAM monitoring.
- **Adaptive Quality:** reduces expensive effects when frame processing exceeds its time budget and restores quality when headroom returns.
- **Smart HUD:** OCR of visible mission text with an overlay on the capture preview.
- Vice City, Natural, Cinematic, Night Drive and Performance color profiles.
- Bloom, Glow, Shadow Lift, Sharpening, Fog, Film Grain and Vignette.
- Original / Processed / A-B, fullscreen preview and Low Input Lag.
- Save, import and export user presets.
- GPU/VRAM/temperature telemetry and frame processing-time monitoring.

### Important limitations

The standard EXE runs without a separate CUDA installation and uses the CPU fallback if a CUDA backend is unavailable in that build. For CUDA from source, install \`requirements-gpu.txt\` and use a compatible NVIDIA CUDA 12.x runtime. Check **Backend** and **CUDA use** — detecting an NVIDIA GPU does not mean CUDA is active.

Smart HUD analyzes visible capture pixels only. It does not read game memory or upload images. Install [Tesseract OCR](https://github.com/UB-Mannheim/tesseract/wiki), select \`tesseract.exe\` in the HUD panel, and install English and/or Russian language data. OCR can be inaccurate; it shows possible objectives, not guaranteed instructions.

Fullscreen is a preview of the captured HDMI feed, not passthrough. For lowest added latency, connect capture-card HDMI OUT directly to your TV. The app's FPS is its capture/processing rate, not PS5 internal game FPS or LSFG output FPS.

Lossless Scaling can be launched from the app and a desired profile can be saved, but automatic external control of LS/LSFG settings is not integrated in this beta.

### Documentation

- [Русская документация](README_RU.md)
- [English documentation](README_EN.md)
- [Changelog / История изменений](CHANGELOG.md)
- [All releases / Все версии](https://github.com/TechNoLimitDEV/GtaUmerla/releases)

---

## Community / Сообщество

You can voluntarily submit hardware benchmarks through GitHub Issues. No background telemetry or automatic uploads are used.  
Вы можете добровольно отправлять результаты тестирования оборудования через GitHub Issues. Фоновая телеметрия и автоматическая отправка данных не используются.

**Support / Поддержка:** [Telegram Sokratsq](https://t.me/Sokratsq)

**License / Лицензия:** MIT.
