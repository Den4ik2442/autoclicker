# AutoClicker 2.1

Лёгкий автокликер для Windows с компактным игровым HUD-интерфейсом с неоновыми акцентами (бирюзовый / фиолетовый).

![screenshot](docs/screenshot.png)

## Возможности
- **F6** — старт/стоп, **F7** — запомнить точку под курсором (горячие клавиши переназначаются)
- Интервал в мс / сек / мин, кнопки ± и пресеты 50 / 100 / 200 / 500
- Счётчик кликов, режим «Поверх всех окон»
- Параметры: кнопка мыши, тип клика, лимит повторов, фиксированная точка, разброс интервала
- Настройки сохраняются в `%APPDATA%\AutoClicker\settings.json`

## Скачать
Готовый `AutoClicker.exe` — в [Releases](https://github.com/Den4ik2442/autoclicker/releases).

## Запуск из исходников
```
pip install -r requirements.txt
python autoclicker.py
```

## Сборка
```
pyinstaller --onefile --windowed --name AutoClicker --icon icon.ico --add-data "icon.ico;." --collect-all customtkinter autoclicker.py
```
