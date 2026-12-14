# Развёртывание CampusMeal 3.1

Выполняйте команды из распакованной папки CampusMeal. Выберите один режим на порт. Перед обновлением сделайте резервную копию. Новую версию разворачивайте в чистом каталоге с отдельной БД. Миграций старых пользовательских записей нет.

## Docker Compose с PostgreSQL

На сервере нужны Docker Engine, Compose v2 с поддержкой --wait, Bash, openssl и доступ к реестру образов и PyPI. На чистом сервере выполните

    bash deploy.sh

Скрипт создаёт .env с двумя случайными паролями, если файла нет. Существующий .env он сохраняет. Если вы скопировали .env.example вручную, заполните POSTGRES_PASSWORD и APP_DB_PASSWORD разными случайными значениями, например выводом openssl rand -hex 32. Храните файл с правами 600. Не публикуйте его. При повторном запуске используйте те же пароли.

Основной compose.yaml поднимает db, reference и app. Начальная инициализация нового pg_data создаёт роль campus_app. Приложение использует эту роль. Схема и меню загружаются при первом запуске. Пустая production-база не содержит демонстрационных логинов. Проверка check_db.py создаёт временного пользователя в транзакции и откатывает её. smoke.py проверяет HTTP, подбор и справочник.

    docker compose ps
    docker compose logs --tail=80 app
    docker compose exec -T app python check_db.py
    docker compose exec -T app python smoke.py
    docker compose exec -T app python benchmark.py

По умолчанию сайт слушает 127.0.0.1:8765 на хосте. Для другого порта задайте PORT в .env до запуска. Внутри контейнера остаётся 8765. Для доступа со своего компьютера можно использовать SSH-туннель

    ssh -L 8765:127.0.0.1:8765 user@server

Для публикации настройте обратный прокси с HTTPS, ограничьте частоту обращений к входу, закройте внешний доступ к /api/admin/ и документации. Служебные команды выполняйте внутри app. Порты БД и имитатора наружу не пробрасываются.

Резервная копия и остановка с сохранением томов

    umask 077
    docker compose exec -T db pg_dump -U campus_owner -Fc campus > campus-$(date +%Y%m%d-%H%M%S).dump
    docker compose down

Файл init-db.sh выполняется только при создании пустого тома. Смена паролей в .env не обновляет уже созданные роли. Не удаляйте том с нужными данными.

## Автоматическое развертывание с GitHub

Воркфлоу .github/workflows/deploy.yml срабатывает при пуше в main и по workflow_dispatch. Он прогоняет юнит-тесты, подключается к серверу по SSH, обновляет репозиторий до origin/main и выполняет deploy.sh. Параллельные запуски не конфликтуют, предыдущий деплой не прерывается.

Однократная подготовка сервера. Установите Docker Engine с плагином Compose v2, git и openssl. Склонируйте репозиторий пользователем развертывания, например в /opt/campus-meal, и один раз выполните bash deploy.sh, чтобы создать .env со случайными паролями. Задайте файлу права 600. Создайте отдельный ключ развертывания ssh-keygen -t ed25519 -f deploy-key и добавьте его публичный ключ в ~/.ssh/authorized_keys этого пользователя.

В настройках репозитория GitHub задайте секреты DEPLOY_HOST, DEPLOY_USER и DEPLOY_SSH_KEY с полным текстом приватного ключа. При другом каталоге задайте DEPLOY_PATH, по умолчанию /opt/campus-meal. Имя окружения production можно использовать для обязательного подтверждения деплоя в настройках environments.

## Публичный доступ через Caddy

Приложение слушает только 127.0.0.1. Для публичного доступа поставьте на сервер Caddy из официального репозитория:

    sudo apt install -y debian-keyring debian-archive-keyring apt-transport-https curl
    curl -1sLf 'https://dl.cloudsmith.io/public/caddy/stable/gpg.key' | sudo gpg --dearmor -o /usr/share/keyrings/caddy-stable-archive-keyring.gpg
    curl -1sLf 'https://dl.cloudsmith.io/public/caddy/stable/debian.deb.txt' | sudo tee /etc/apt/sources.list.d/caddy-stable.list
    sudo apt update
    sudo apt install -y caddy

Домены campus.medslots.ru, medslots.ru и www.medslots.ru должны смотреть A-записями на IP сервера, порты 80 и 443 открыты в брандмауэре. Caddy выпустит один сертификат на все три имени. Соедините конфиг из репозитория симлинком, чтобы обновления применялись автоматически:

    sudo rm -f /etc/caddy/Caddyfile
    sudo ln -s /opt/campus-meal/caddy/Caddyfile /etc/caddy/Caddyfile
    sudo caddy validate --config /etc/caddy/Caddyfile
    sudo systemctl reload caddy

Чтобы deploy.sh мог перезагружать Caddy без пароля, разрешите ровно одну команду:

    echo 'archuser ALL=(root) NOPASSWD: /usr/bin/systemctl reload caddy' | sudo tee /etc/sudoers.d/caddy-reload
    sudo chmod 440 /etc/sudoers.d/caddy-reload
    sudo visudo -c

Замените archuser на своего пользователя развертывания. Если правила нет, deploy.sh просто пропускает перезагрузку и пишет caddy reload skipped. Перезагрузка выполняется после всех проверок приложения.

Сертификат Let's Encrypt Caddy получит сам при первом обращении и продлит автоматически. Конфиг закрывает снаружи /api/admin/ и документацию FastAPI. Ограничение частоты запросов к входу во встроенной сборке Caddy отсутствует, при необходимости используйте плагин caddy-ratelimit. Если меняете PORT в .env, поправьте адрес reverse_proxy в Caddyfile.

## Docker Compose с SQLite

    docker compose -p campus-local -f compose.sqlite.yaml up -d --build --wait
    docker compose -p campus-local -f compose.sqlite.yaml exec -T app python check_db.py
    docker compose -p campus-local -f compose.sqlite.yaml down

Это отдельный учебный стек. В контейнер не копируются SQLite и тестовые пароли. Используйте регистрацию. Для готовых двух логинов используйте локальный запуск ниже.

## Локальный Linux

    sudo apt update
    sudo apt install -y python3 python3-venv python3-pip
    chmod +x start.sh
    ./start.sh

Для запуска без открытия браузера — NO_BROWSER=1 bash start.sh. start.sh также включает автоперезагрузку страницы при изменении файлов в web/ (LIVE_RELOAD=1); отключить — LIVE_RELOAD=0 bash start.sh. Скрипт загружает локальный .env, поэтому используйте только собственный доверенный файл. В Windows start.bat использует системные переменные окружения. Учебная база готова. Для пересборки только демонстрационной SQLite остановите сервер и выполните python3 rebuild_demo_db.py. Прежняя копия сохраняется рядом с базой. Активная база будет заменена новой, с каталогом и двумя тестовыми профилями без истории.

## PostgreSQL без Docker на Debian или Ubuntu

Для новой локальной базы

    sudo apt install -y postgresql postgresql-client python3-venv
    sudo systemctl enable --now postgresql
    sudo -u postgres createuser --login --pwprompt campus_app
    sudo -u postgres createdb -O campus_app campus
    python3 -m venv .venv
    .venv/bin/python -m pip install -r requirements.txt

Сохраните параметры в .env с правами 600. Подставьте пароль роли campus_app. При использовании Bash заключайте значения с особыми символами в одинарные кавычки.

    DB_ENGINE=postgresql
    APP_ENV=production
    PGHOST=127.0.0.1
    PGPORT=5432
    PGDATABASE=campus
    PGUSER=campus_app
    PGPASSWORD='замените_паролем_роли'
    LUNCH_PERCENT=35
    WEEKLY_MENU=1

Для удалённого сервера используйте проверку сертификата. Альтернатива переменным PG — DATABASE_URL с параметрами psycopg. В первом терминале запустите .venv/bin/python reference.py. Во втором выполните

    set -a
    source ./.env
    set +a
    .venv/bin/python -m uvicorn fast_app:app --host 127.0.0.1 --port 8765

Для проверки в третьем терминале также загрузите .env и запустите .venv/bin/python check_db.py. Для возврата к локальной базе задайте DB_ENGINE=sqlite и APP_ENV=development, перезапустите сервер. Смена движка переключает хранилище, без копирования профилей и истории. Сервер отклоняет SQLite при APP_ENV=production.

## Обновление каталога

Используйте копию dishes.csv, кодировка UTF-8, разделитель — точка с запятой. Сохраняйте ID, уникальные названия и категории. Для новых блюд выделяйте новые ID. Числа задаются на порцию, цены в целых рублях. Метки из core.TAGS разделяются запятыми. Проверяйте состав вручную. Пустые КБЖУ запускают запрос справочника. Если тот недоступен, позиция видна с отметкой об отсутствии данных и исключена из расчёта. Строки с available=0 и пропущенные ID снимаются с витрины.

Локально при работающем сервере из той же папки

    python3 admin.py dishes.csv

Команда python3 storage.py import dishes.csv также использует API. Служебный ключ создаётся на сервере в data/.admin-key. Не отправляйте его посетителям. Для явной настройки можно задать одинаковый MENU_ADMIN_TOKEN минимум из 32 случайных символов ASCII в окружении сервера и клиента. При нестандартном PORT экспортируйте его также в терминале клиента.

В Docker для своего файла

    docker compose cp ./my-menu.csv app:/tmp/menu.csv
    docker compose exec -T app python admin.py /tmp/menu.csv

Администратор получает номера ошибочных строк до записи. Сбой транзакции отменяет изменения. После успеха в ответе есть число позиций, версия и список блюд без нормативов. Активные подносы проверяют версию каждые 5 секунд. Чтобы обновить автономную копию, после проверки замените локальный dishes.csv и выполните python3 build_demo.py.

## Расписание и наблюдение

Таймер работает в одном процессе приложения. По понедельникам с 10:00 по Москве выполняется однократная проверка. Для планового импорта заранее положите утверждённый файл в inbox/ГГГГ-ММ-ДД.csv с датой понедельника. В Docker используйте docker compose cp ./my-menu.csv app:/app/inbox/ГГГГ-ММ-ДД.csv. Итог или напоминание об обходе раздачи сохраняется в одноимённом .txt. После ошибки либо отсутствия файла выполните ручную команду импорта. Отключение — WEEKLY_MENU=0. Доля обеда задаётся LUNCH_PERCENT от 1 до 100, стандартно 35. После изменения перезапустите приложение.

Для независимых ежеминутных замеров запустите на хосте python3 monitor.py с нужным PORT. Период наблюдения — понедельник–суббота с 08:00 до 20:00 МСК. Файл data/availability.csv содержит время и отметку 1 или 0. Пропуски наблюдения сами по себе не подтверждают доступность. Контейнеры перезапускаются при выходе процесса. Доступность 99% и восстановление за 5 минут проверяются на действующем стенде.

## Проверка выпуска 3.1

В этой версии у meal_plan появилось поле deal_name. Не подключайте к ней старый том 3.0. Для параллельной установки без удаления старых данных распакуйте архив в отдельную папку, выделите другой порт и имя проекта.

    PORT=8767 COMPOSE_PROJECT_NAME=campus31 bash deploy.sh
    PORT=8767 docker compose -p campus31 ps

Для следующих команд используйте то же имя проекта и порт. Сохраните PORT и COMPOSE_PROJECT_NAME в созданном .env. На новой базе схема и каталог из 165 позиций создаются один раз. В локальной поставке SQLite каталог и две тестовые записи уже пересозданы без миграций. Для тестовой PostgreSQL вне production после установки зависимостей и экспорта PG-переменных выполните

    export APP_ENV=development DB_ENGINE=postgresql
    .venv/bin/python storage.py seed-demo
    .venv/bin/python storage.py verify-demo

Используйте отдельную тестовую базу. В образ не копируются TEST_USERS.txt и локальная SQLite. Для проверки имитации справочника выполните при работающем проекте одну из команд

    python3 check_reference.py
    docker compose exec -T app python check_reference.py

Проверка отправит название и категорию блюда из lookup-demo.csv на POST /lookup. Сервис читает независимый reference.csv. Для борща с говядиной ожидается 130 ккал и Б/Ж/У 5/6/14 г. Проверка не записывает данные в БД. Для проверки недоступности на учебном стенде остановите reference, повторите проверку, запустите reference снова. Полный импорт во время сбоя опубликует блюда без найденных КБЖУ с пометкой «нет данных».
