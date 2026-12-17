# GtaUmerla

**0.4.0 BETA · Neon Visual Enhancement Studio / Неоновая студия улучшения изображения**

[![Latest Beta](https://img.shields.io/github/v/release/TechNoLimitDEV/GtaUmerla?include_prereleases&label=beta)](https://github.com/TechNoLimitDEV/GtaUmerla/releases)
[![Build](https://github.com/TechNoLimitDEV/GtaUmerla/actions/workflows/build-windows.yml/badge.svg)](https://github.com/TechNoLimitDEV/GtaUmerla/actions)

**Official download / Официальная загрузка:** [GitHub Releases — download GtaUmerla.exe / Релизы — скачать GtaUmerla.exe](https://github.com/TechNoLimitDEV/GtaUmerla/releases)

> **Download rule / Правило загрузки:** users must download the ready-to-run EXE only from GitHub Releases. Do not use repository ZIP/source archives or Actions artifacts. / Пользователям нужно скачивать готовый EXE только из GitHub Releases. Не используйте ZIP с исходниками или артефакты Actions.

---

## English

GtaUmerla is a Windows visual-enhancement companion for a PS5 HDMI capture setup. It processes the captured image on the PC, provides lightweight color and glow presets, Smart HUD OCR, live performance metrics and optional Lossless Scaling launch/profile helpers.

### 0.4.0 highlights
- Build 2 checks public GitHub Releases at startup and every 15 minutes, including betas. Use Profiles to check manually. The banner opens the official release page, with options to defer or skip a build. Installation is manual.
- Redesigned Neon Miami desktop interface with a live preview, tabbed controls, shader presets, Smart HUD and GPU dashboard.
- Seven lightweight shader presets: Clean HDR Lite, Cinematic Lite, Neon Night Lite, Vice City Lite, Soft Bloom Lite, Sharp Clarity and Performance.
- Smart HUD includes Tesseract OCR 5.5.3 and English/Russian fast language models inside the EXE. No separate OCR installation is needed.
- Optional NVIDIA CUDA 12 runtime setup on first launch, installed into the current user's app folder. No system-wide CUDA Toolkit or admin rights are required.
- Automatic CPU fallback when CUDA is unavailable or VRAM headroom is low. Shader presets remain available on NVIDIA, AMD and Intel through CPU processing.
- Custom app icon, bilingual interface labels, fullscreen preview, low-latency capture option and live frame-time metrics.

### Download and run
1. Open the [Releases page](https://github.com/TechNoLimitDEV/GtaUmerla/releases).
2. Download **GtaUmerla.exe** from the Assets section of the latest beta release.
3. Run the EXE on Windows 11. Smart HUD OCR is already bundled.
4. On a compatible NVIDIA PC, accept the first-run CUDA setup if you want GPU acceleration. Internet access is required for that optional download.

### Important limitations
- The app processes the HDMI capture feed; it does not inject code into GTA VI, modify game files or change PS5 graphics settings.
- Screen-space effects cannot create true game geometry, dynamic lighting or depth-aware shadows.
- Lossless Scaling performs LSFG frame generation. GtaUmerla stores preferences and can launch Lossless Scaling; it does not replace the LSFG engine.
- Fullscreen is a fullscreen preview of the captured signal, not HDMI passthrough. For lowest input lag, connect the capture card's HDMI passthrough directly to the TV.
- Performance depends on the capture device, CPU, GPU, driver and selected effects. A 4 GB GPU should start with Performance or Clean HDR Lite.

### Support
Report bugs and GPU compatibility feedback through [Telegram support](https://t.me/Sokratsq) or [GitHub Issues](https://github.com/TechNoLimitDEV/GtaUmerla/issues). Include Windows version, GPU model/VRAM, driver version and a short description. Do not attach private account information.

---

## Русский

GtaUmerla — приложение-компаньон для Windows и PS5 с HDMI-картой захвата. Оно обрабатывает изображение, поступающее с карты захвата на ПК, добавляет лёгкие цветовые и световые пресеты, распознаёт видимый игровой текст через Smart HUD, показывает метрики производительности и помогает запускать Lossless Scaling с сохранёнными настройками.

### Главное в версии 0.4.0
- Сборка 2 проверяет публичные релизы GitHub при запуске и каждые 15 минут, включая бета-версии. Ручная проверка доступна во вкладке «Профили». Можно открыть страницу релиза, отложить обновление или пропустить сборку. Установка выполняется вручную.
- Полностью обновлённый интерфейс Neon Miami: предпросмотр, вкладки настроек, пресеты шейдеров, Smart HUD и мониторинг GPU.
- Семь лёгких пресетов: Clean HDR Lite, Cinematic Lite, Neon Night Lite, Vice City Lite, Soft Bloom Lite, Sharp Clarity и Performance.
- Smart HUD уже содержит Tesseract OCR 5.5.3 и английскую/русскую fast-модели внутри EXE. Отдельно устанавливать OCR не нужно.
- При первом запуске на совместимой NVIDIA можно автоматически установить CUDA 12 runtime в папку пользователя. Системный CUDA Toolkit и права администратора не нужны.
- Автоматический переход на CPU, если CUDA недоступна или свободной VRAM недостаточно. Шейдеры доступны на NVIDIA, AMD и Intel через CPU.
- Собственная иконка приложения, двуязычные подписи, полноэкранный предпросмотр, режим снижения задержки и метрики времени кадра.

### Скачать и запустить
1. Откройте [страницу Releases](https://github.com/TechNoLimitDEV/GtaUmerla/releases).
2. В разделе Assets последнего beta-релиза скачайте **GtaUmerla.exe**.
3. Запустите EXE в Windows 11. Smart HUD OCR уже встроен.
4. На совместимой NVIDIA-системе при первом запуске можно согласиться на настройку CUDA. Для необязательной загрузки компонентов нужен интернет.

### Важные ограничения
- Программа обрабатывает HDMI-сигнал карты захвата; она не внедряется в GTA VI, не меняет файлы игры и не меняет настройки графики PS5.
- Экранные эффекты не создают настоящую геометрию, динамическое освещение или тени с учётом глубины.
- Генерацию кадров LSFG выполняет Lossless Scaling. GtaUmerla сохраняет предпочтения и может запускать Lossless Scaling, но не заменяет его движок.
- Полноэкранный режим — это полноэкранный предпросмотр захваченного сигнала, а не HDMI passthrough. Для минимальной задержки подключите HDMI passthrough карты захвата напрямую к телевизору.
- Производительность зависит от карты захвата, процессора, видеокарты, драйвера и эффектов. На GPU с 4 ГБ VRAM начните с Performance или Clean HDR Lite.

### Поддержка
Сообщайте об ошибках и совместимости видеокарт через [Telegram поддержки](https://t.me/Sokratsq) или [GitHub Issues](https://github.com/TechNoLimitDEV/GtaUmerla/issues). Укажите Windows, модель GPU и объём VRAM, версию драйвера и краткое описание проблемы. Не отправляйте личные данные аккаунтов.
