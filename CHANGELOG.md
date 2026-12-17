# Changelog / История изменений

## [GtaUmerla 0.8.1](https://github.com/TechNoLimitDEV/GtaUmerla/releases/tag/v0.8.1) — 2026-12-18

- Лаунчер, стартовый экран, превью и окно RTX используют единое название GtaUmerla. Папки настроек и идентификатор установки сохранены.
- На главной странице собраны варианты загрузки, инструкции для карт захвата, сведения о генерации кадров и новые снимки интерфейса.

## 0.8.0 — 2026-12-18

- Исправлен отбор кадров при согласовании формата USB. Добавлен режим «Как у карты». При затемнении сцены студия сохраняет подключение.
- Обновлены экран запуска, рабочая область, лаунчер и панель «Кадры».
- Добавлен экспериментальный вывод через Streamline, DLSS FG и Reflex. Опциональный MFG-Unlocker 1.7.3 загружается только в окне вывода.

## 0.4.0 BETA — 2026-12-17
- Rebuilt the desktop interface around the selected neon Miami concept: sidebar, live preview, Smart HUD, shader cards, GPU panel and live metrics. / Полностью переработан интерфейс по выбранному неоновому концепту: боковая панель, предпросмотр, Smart HUD, карточки шейдеров, GPU-панель и метрики.
- Added an original GtaUmerla app icon and startup identity. / Добавлена оригинальная иконка GtaUmerla и обновлённая заставка.
- Bundled Tesseract OCR 5.5.3 and English/Russian fast models into the Windows EXE. / Tesseract OCR 5.5.3 и быстрые английская/русская модели встроены в Windows EXE.
- Smart HUD starts without a separate OCR installation and shows recognized text in its own panel. / Smart HUD запускается без отдельной установки OCR и показывает распознанный текст в отдельной панели.
- Fixed dependency setup by removing pip from runtime requirements; pip is packaged only for optional first-run CUDA setup. / Исправлена установка зависимостей: pip убран из runtime requirements и упаковывается отдельно для опциональной настройки CUDA при первом запуске.
- Windows release workflow verifies the Tesseract installer SHA256, tests OCR resources, builds one EXE, launches the packaged GUI/OCR self-test, and publishes downloads only in Releases. / Windows workflow проверяет SHA256 установщика Tesseract, тестирует OCR-ресурсы, собирает EXE, запускает проверку готового GUI/OCR и публикует загрузки только в Releases.

## 0.3.0 BETA — 2026-12-17
- Added lightweight shader presets and adaptive CPU/CUDA processing. / Добавлены лёгкие шейдерные пресеты и адаптивная обработка CPU/CUDA.
- Added optional CUDA runtime bootstrap for compatible NVIDIA systems. / Добавлена опциональная настройка CUDA runtime для совместимых NVIDIA.
- Limited Bloom working size and added free-VRAM fallback. / Ограничен размер обработки Bloom и добавлен переход при нехватке VRAM.
- Restricted user downloads to GitHub Releases. / Загрузки для пользователей ограничены GitHub Releases.

## 0.2.0 BETA — 2026-12-17
- Added NVIDIA Performance Engine, Smart HUD OCR, LS profile controls and bilingual release notes. / Добавлены NVIDIA Performance Engine, Smart HUD OCR, управление профилем LS и двуязычные заметки релиза.
