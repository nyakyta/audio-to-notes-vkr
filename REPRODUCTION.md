# Воспроизведение эксперимента

## Окружение

Для проверенного варианта использовались macOS, Python 3.10 и Basic Pitch 0.4.0. Полный список пакетов сохранён в `requirements.lock-macos-py310.txt`.

Перед повторным экспериментом запишите в отчёт:

- коммит репозитория;
- версию Python и ОС;
- версию Basic Pitch и выбранный runtime;
- версию MAESTRO;
- список треков и используемый split;
- параметры Basic Pitch: onset 0,55, frame 0,30, минимальная длина ноты 60 мс, `melodia_trick=False`;
- параметры постобработки: минимальная длительность 0,06 с и максимальный разрыв 0,04 с.

## Подготовка данных

1. Скачайте нужную версию MAESTRO с официальной страницы.
2. Поместите аудио и MIDI в `data/raw/`.
3. Создайте отдельные manifest-файлы для validation и test по примеру `experiments/maestro_5_template.csv`.
4. Проверьте, что путь в каждом столбце ведёт к существующему WAV и MIDI.

Для загрузки пяти коротких пар из каждого split можно использовать скрипт репозитория:

```bash
.venv/bin/python -m experiments.download_maestro_subset \
  --split validation \
  --output-dir data/raw/maestro-v3-validation \
  --manifest experiments/maestro_5_validation.csv

.venv/bin/python -m experiments.download_maestro_subset \
  --split test \
  --output-dir data/raw/maestro-v3 \
  --manifest experiments/maestro_5.csv
```

Данные и локальные manifest-файлы не добавляются в Git.

## Подбор параметров

Для подбора используйте только validation split. Скрипт выполняет инференс один раз на каждый трек и затем перебирает параметры создания нот:

```bash
.venv/bin/python -m experiments.tune_basic_pitch \
  --manifest experiments/maestro_5_validation.csv \
  --output reports/validation-grid.csv \
  --reference-mode upper-voice \
  --onset-thresholds 0.45,0.50,0.55 \
  --frame-thresholds 0.20,0.25,0.30 \
  --minimum-note-lengths 30,40,50,60 \
  --melodia-options false
```

В проверенном варианте лучшими оказались onset 0,55, frame 0,30, минимальная длина 60 мс и `melodia_trick=false`. Не изменяйте их после просмотра результатов test split.

## Запуск оценки

```bash
.venv/bin/python -m experiments.evaluate_maestro \
  --manifest experiments/maestro_5.csv \
  --output-dir reports/your-run \
  --tolerance 0.05 \
  --reference-mode upper-voice \
  --onset-threshold 0.55 \
  --frame-threshold 0.30 \
  --minimum-note-length 60 \
  --no-melodia-trick
```

Результат сохраняется в двух файлах: `per_track.csv` и `summary.csv`. Время считается только для транскрипции одного трека. Скрипт сравнивает onset и высоту ноты; offset в оценку не входит. Режим `upper-voice` формирует proxy-эталон мелодии из верхнего голоса MIDI. Для сравнения со всей фортепианной партией используйте `--reference-mode all`.

## Ранее полученные результаты

В `reports/metrics.csv` сохранены результаты, использованные в сравнительной таблице ВКР: BasicPitch и вариант с постобработкой и MusicXML. Они относятся к пяти трекам MAESTRO. Первичные входы и параметры исходного запуска отсутствуют, поэтому повторно полученные значения могут отличаться. Новые результаты сохраняйте в отдельной папке и указывайте все параметры рядом с ними.
