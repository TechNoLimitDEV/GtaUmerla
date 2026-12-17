<div align="center">

# GtaUmerla · Miami Studio

**PS5 → HDMI → Windows** · Изображение, субтитры и мониторинг в одном окне

[![Windows release](https://img.shields.io/github/v/release/TechNoLimitDEV/GtaUmerla?include_prereleases&label=Windows%20x64&color=ef73bd&style=for-the-badge)](https://github.com/TechNoLimitDEV/GtaUmerla/releases)
[![Build](https://img.shields.io/github/actions/workflow/status/TechNoLimitDEV/GtaUmerla/build-windows.yml?branch=main&label=Windows%20build&style=for-the-badge)](https://github.com/TechNoLimitDEV/GtaUmerla/actions)

**[Скачать GtaUmerla.exe · Download](https://github.com/TechNoLimitDEV/GtaUmerla/releases)**　·　[English](#english)　·　[Помощь](https://github.com/TechNoLimitDEV/GtaUmerla/issues)

![Окно Miami Studio с панелью нейрообработки и шейдеров](assets/miami-studio.png)

</div>

## Быстрый старт

1. Подключите PS5 к HDMI-входу карты захвата, а карту к компьютеру с Windows 11 x64. Для минимальной задержки выведите изображение на телевизор через HDMI passthrough.
2. В [Releases](https://github.com/TechNoLimitDEV/GtaUmerla/releases) откройте последний релиз и скачайте **GtaUmerla.exe** из Assets. Это установщик. Выберите папку, завершите установку и запускайте GtaUmerla через «Пуск». Не переносите внутренний EXE отдельно от папки _internal.
3. Нажмите **Обновить**, выберите USB-карту **по названию** (например, USB Video или HDMI Capture), оставьте **1080p 60 → 30** и **Авто** и нажмите **Подключить**. Дождитесь LIVE. Сначала проверьте «Оригинал». Чтобы включить эффекты, нажмите «С обработкой» и выберите Clean HDR Lite или Performance. Сравните результат с оригиналом в режиме A/B.

### Если на ноутбуке чёрный экран

1. Проверьте подключение **PS5 → HDMI IN карты → USB 3.0 ноутбука**. В списке выберите карту, а не встроенную веб-камеру. После переподключения нажмите «Обновить».
2. Закройте OBS, «Камеру» и другие программы захвата. В параметрах конфиденциальности Windows проверьте разрешение для классических приложений на доступ к камере.
3. По умолчанию приложение запрашивает **1920×1080 при 60 FPS**, затем 30 FPS. Режим 640×480 отклоняется. Если карта работает в OBS, закройте OBS перед подключением. Проверьте «1080p30» с FFmpeg, MJPEG или YUY2. Режимы 720p доступны вручную. Фактическое разрешение отображается в блоке «Видеовход».
4. Если карта видна, но сигнала нет, проверьте источник вне приложения в «Камере» Windows, затем закройте её. Для игровой трансляции проверьте совместимость HDMI-сигнала и HDCP. Защищённые видеосервисы не предназначены для захвата.

## Что нового в 0.5.4 BETA

**Установка.** Приложение и его библиотеки устанавливаются один раз в выбранную папку. Настройки, загруженные модели и дополнительные компоненты остаются в профиле пользователя.

**Видео.** Новый модуль DirectShow подключается к устройству через Windows, выбирает доступный режим карты и передаёт последний кадр в приложение. «Авто» пробует DirectShow первым, затем FFmpeg и OpenCV. Для ручной проверки выберите DirectShow, DS · MJPEG, DS · YUY2 или DS · NV12. Закройте OBS и Streamlabs, чтобы освободить карту. Для запуска LIVE требуются три непустых кадра выбранного разрешения. В режиме «Оригинал» нейрофильтр и эффекты отключены.

**USB и NVIDIA на ноутбуках.** Захват работает без установки CUDA. Приложение проверяет NVML, CUDA Driver и затем NVIDIA SMI. Отсутствие показаний температуры или загрузки больше не исключает видеокарту из списка. Во время захвата мониторинг работает через NVML без вызовов консольных утилит.

Для ускорения отключите захват и откройте **GPU → Проверить GPU → Настроить CUDA**. При согласии установщик скачает компоненты CuPy 14 и CUDA 12 в профиль Windows. Для этого нужен интернет и несколько гигабайт свободного места. После установки выполняется проверка фильтра на GPU. Журнал установки находится в `%LOCALAPPDATA%\GtaUmerla\cuda_install.log`.

| Раздел | Что попробовать |
| --- | --- |
| **Качество** | Ползунок «Шум и детали» регулирует локальную нейросетевую коррекцию яркости. При 0% фильтр отключён. Семь пресетов меняют цвет и эффекты. |
| **Цвет** | Настройте палитру, резкость, экспозицию, свечение и другие эффекты. Кнопка «Снимок» сохраняет текущий кадр в PNG. |
| **HUD** | Выберите задания и субтитры, только нижнюю часть экрана или весь кадр. Символ ◆ отмечает вероятную цель задания. |
| **GPU** | Включите оверлей клавишей **F8**. Розовая линия показывает бюджет обработки. График хранит до 120 замеров. |
| **Профили** | Сохраните настройки, экспортируйте пресет, настройте запуск Lossless Scaling или проверьте обновления. |

### Перевод английской речи по субтитрам

Включите английские субтитры в игре. В **HUD** включите Smart HUD и выберите **English**, нажмите **Скачать Argos · 196 МБ** и дождитесь проверки SHA-256. Переключатель **Локальный перевод · EN → RU** включится после загрузки. Перевод работает без интернета. Приложение читает видимый текст и не распознаёт звук. При пропусках попробуйте «Только субтитры» и увеличьте шрифт в игре.

Tesseract с английскими и русскими моделями входит в установщик. [Модель Argos EN → RU](https://community.libretranslate.com/t/new-argos-model-en-ru-and-ru-en/872/) хранится в `%LOCALAPPDATA%\GtaUmerla\translate-en_ru-1_9`. Кадры и распознанные строки обрабатываются локально. Загрузка модели, проверка релизов и необязательная установка CUDA используют интернет.

### Производительность

- **F11** открывает полноэкранный режим. **Esc** или **F11** возвращают в студию. **F8** работает в обоих режимах.
- Цель 30, 45 или 60 FPS задаёт бюджет **обработки**. Режим «Авто» использует частоту карты захвата. Отображаемый FPS относится к приложению. Вход ограничен 1080p60.
- При перегрузке адаптивный режим снижает эффекты и с уровня L2 приостанавливает нейрофильтр. С запасом времени качество возвращается. Для слабых ПК начните с Performance и 0% нейрообработки.
- CUDA 12 для поддерживаемых NVIDIA устанавливается по желанию. CPU доступен и на AMD/Intel. Нейрофильтр и перевод работают на CPU. Генерацией кадров LSFG занимается отдельное приложение Lossless Scaling.
- Программа обрабатывает захваченное видео без изменения файлов игры и настроек PS5. Она не восстанавливает скрытую геометрию сцены. OCR и перевод могут ошибаться.

### Обновления и поддержка

Начиная с 0.4.0 сборки 2 приложение проверяет GitHub Releases при запуске и каждые 15 минут. Установку запускаете вы. [Версия 0.4.0](https://github.com/TechNoLimitDEV/GtaUmerla/releases/tag/v0.4.0) доступна для отката.

[GitHub Issues](https://github.com/TechNoLimitDEV/GtaUmerla/issues) · [Telegram](https://t.me/Sokratsq). Укажите версию Windows, модель карты захвата, GPU, драйвер и шаги воспроизведения. Уберите личные данные со скриншотов.

---

## English

**Miami Studio 0.5.4 BETA** processes a PS5 HDMI capture feed on Windows 11 x64. Download **GtaUmerla.exe** from [Releases](https://github.com/TechNoLimitDEV/GtaUmerla/releases) only. Run the installer, choose a folder and launch from Start. Keep the installed executable alongside its _internal directory. Auto starts with a native DirectShow capture graph and falls back to FFmpeg and OpenCV. Manual DirectShow formats include MJPEG, YUY2 and NV12. Connect the card, click **Refresh**, select the capture card by name and click **Connect**. The default requests 1080p60 with a 1080p30 fallback. Close OBS first. Start in Original and select Enhanced for effects. Use HDMI passthrough to a TV for the lowest input latency.

- **Quality / Color** offers seven presets and a CPU neural filter for detail and noise. Set strength to zero to bypass it. The network is trained on procedural edges and noise. Its weights and [training script](tools/train_detail.py) are included in this repository.
- **HUD** uses bundled English and Russian OCR. For offline English-to-Russian subtitles choose English and download the optional Argos model once (196 MB, SHA-256 checked). Frames and recognized text stay on your PC. Text recognition and translations may be inaccurate.
- **GPU** shows processing time for up to 120 frames. **F8** toggles telemetry. **F11** toggles fullscreen and **Esc** exits it. Adaptive quality can suspend the neural filter under sustained load. FPS describes app throughput, independent of console or LSFG frame rates.
- **Profiles** manages presets, optional Lossless Scaling helpers and release checks. GitHub checks run at startup and every 15 minutes. Updates require manual installation.
- Capture is capped at 1080p60. Disconnect capture before using GPU → Rescan GPU → Set up CUDA. Detection tolerates missing sensors and falls back from NVML to the CUDA driver and NVIDIA SMI. Optional CUDA setup downloads several GB of components and tests GPU computation. CPU processing works without CUDA. The app does not modify the game or console. Lossless Scaling handles frame generation.

[Report an issue](https://github.com/TechNoLimitDEV/GtaUmerla/issues) with your Windows version, capture card, GPU, driver and reproduction steps. Omit personal information.

### Capture libraries

The Windows build includes [PyAV](https://github.com/PyAV-Org/PyAV) and its [FFmpeg libraries](https://github.com/PyAV-Org/pyav-ffmpeg). See the respective projects for source and licensing.
