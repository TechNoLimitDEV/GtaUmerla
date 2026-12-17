# Changelog / История изменений

## 0.3.0 BETA — 2026-12-17
- Added seven lightweight shader presets for NVIDIA, AMD and Intel systems, with CPU fallback. / Добавлено семь лёгких шейдерных пресетов для NVIDIA, AMD и Intel с CPU fallback.
- Moved Bloom to a downsampled <=640 px working image to reduce temporary memory and processing cost. / Bloom перенесён на уменьшенную копию до 640 px для снижения временной памяти и нагрузки.
- Added free-VRAM guard, periodic CUDA memory-pool cleanup and automatic CPU fallback. / Добавлена проверка свободной VRAM, периодическая очистка пула CUDA и автоматический переход на CPU.
- Added first-run per-user CUDA 12 component setup for compatible NVIDIA drivers; no system-wide Toolkit or administrator rights. / Добавлена первичная установка компонентов CUDA 12 в профиль пользователя для совместимых драйверов NVIDIA; системный Toolkit и права администратора не нужны.
- Removed public Actions artifact downloads; Windows EXE is attached to GitHub Releases only. / Убраны публичные скачивания EXE из Actions Artifacts; готовый EXE публикуется только в GitHub Releases.
- Added shader, bloom, CUDA driver and fallback smoke tests. / Добавлены smoke-тесты шейдеров, Bloom, совместимости драйвера CUDA и fallback.

## 0.2.0 BETA — 2026-12-17
- Added NVIDIA Performance Engine with optional CuPy CUDA and OpenCV CUDA backends. / Добавлен NVIDIA Performance Engine с опциональными backend CuPy CUDA и OpenCV CUDA.
- Added adaptive visual-quality control based on frame processing time. / Добавлено адаптивное управление качеством эффектов по времени обработки кадра.
- Added GPU, VRAM, temperature, average/P95 frame-time and backend metrics. / Добавлены метрики GPU, VRAM, температуры, среднего/P95 времени кадра и backend.
- Added Smart HUD OCR, possible-objective highlighting and preview overlay. / Добавлен Smart HUD OCR, выделение возможных целей и оверлей предпросмотра.
- Added English/Russian OCR language selection and Tesseract path picker. / Добавлен выбор языка OCR (английский/русский) и путь к Tesseract.
- Added bilingual interface labels, documentation, issue templates and versioned GitHub Releases workflow. / Добавлены двуязычные подписи интерфейса, документация, шаблоны обращений и workflow публикации релизов с версиями.

## 0.1.0 BETA
- Initial HDMI capture preview, screen-space effects, presets, telemetry and Lossless Scaling handoff. / Первая версия: HDMI-предпросмотр, экранные эффекты, пресеты, мониторинг и запуск Lossless Scaling.
