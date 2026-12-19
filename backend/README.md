# Сервис модерации объявлений

FastAPI отвечает за HTTP, PostgreSQL хранит объявления, задания и исходящие события. Асинхронную модерацию выполняет отдельный процесс, получающий сообщения через Redpanda. Все команды выполняются из каталога `backend` в окружении Python 3.12.

## Запуск

Установите Docker с Compose v2 или новее. Используйте свободные локальные порты 5435, 8080, 9092 и 8000. Драйвер PostgreSQL уже входит в зависимости в виде бинарного пакета.

```sh
python3.12 -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
pip install --no-deps yandex-pgmigrate==1.0.13
docker compose up -d --wait
pgmigrate -d db -t latest migrate
sh docker/redpanda/create_topics.sh
mkdir -p logs
```

В каждом из трёх терминалов активируйте то же окружение. Запустите по одному процессу.

| Процесс | Команда |
|---|---|
| API | `python -m uvicorn main:app --port 8000` |
| Relay | `python -m jobs.outbox_relay` |
| Воркер | `python -m jobs.moderation_worker` |

При работе с другой БД задайте `DATABASE_URL` и передайте ту же строку в `pgmigrate -c "$DATABASE_URL" -d db -t latest migrate`. Для смены брокера задайте `KAFKA_BOOTSTRAP_SERVERS`. Схемы запросов есть в [Swagger UI](http://localhost:8000/docs).

## Проверка API

Добавьте объявление в пустую базу. Если база уже содержит данные, подставьте возвращённый идентификатор в следующие запросы.

```sh
docker compose exec -T postgres psql -U postgres -d hw <<'SQL'
WITH seller AS (
  INSERT INTO users(first_name,last_name) VALUES ('Иван','Иванов') RETURNING id
)
INSERT INTO advertisements(seller_id,name,description,category,images_qty)
SELECT id,'Стол','Дуб',1,0 FROM seller RETURNING id;
SQL
curl -s http://localhost:8000/predict -H 'Content-Type: application/json' \
  -d '{"seller_id":1,"is_verified_seller":false,"item_id":1,"name":"Стол","description":"Дуб","category":1,"images_qty":0}'
curl -s http://localhost:8000/simple_predict -H 'Content-Type: application/json' -d '{"item_id":1}'
curl -s http://localhost:8000/async_predict -H 'Content-Type: application/json' -d '{"item_id":1}'
# В последней команде укажите task_id, полученный в ответе на /async_predict.
curl -s http://localhost:8000/moderation_result/1
```

Объявление без фотографий у неподтверждённого продавца получает `true` (нарушение). Для `/simple_predict` объявление и статус продавца читаются одним JOIN. Ошибки валидации возвращают 400, отсутствующая запись — 404.

`POST /async_predict` фиксирует задачу в состоянии `pending` и строку outbox в одной транзакции. Ответ содержит `task_id` и `status`. Relay выбирает неопубликованную строку с `FOR UPDATE SKIP LOCKED`, ждёт подтверждения брокера и ставит время публикации. При сбое после отправки возможен дубль. Воркер проверяет событие перед предсказанием, а затем атомарно фиксирует `event_id` и результат. Состояние задачи меняется один раз на `completed` с логическим значением либо `failed` с причиной.

Временная ошибка допускает до трёх попыток с экспоненциальной паузой и jitter. После их исчерпания или при постоянной ошибке исходное сообщение с диагностикой попадает в `moderation.requests.dlq`. Если запись в DLQ или БД недоступна, смещение не подтверждается. После восстановления зависимостей возможна повторная доставка.

**Аудит.** После ответа `/predict` и `/simple_predict` фоновая задача пишет JSON в `logs/predictions.jsonl`. При перезапуске процесса сразу после ответа запись может потеряться, поскольку задача остаётся в памяти. Модерация должна пережить перезапуск, поэтому API сохраняет её вместе с событием в PostgreSQL до ответа клиенту.

## Масштабирование и порядок

Для проверки запустите команду воркера ещё в двух терминалах. Откройте [Consumer Groups в Redpanda Console](http://localhost:8080/groups/moderation-worker). В пробном запуске три участника группы получили по одной партиции. Из 12 задач выполнены все 12, конечные смещения 5, 4 и 3, отставание нулевое.

![Участники группы moderation-worker и смещения партиций](docs/worker-group.jpg)

Порядок для одного объявления сохраняется при неизменном числе партиций. Транзакции постановки последовательно блокируют строку объявления. Relay пропускает события, перед которыми ещё есть неопубликованное событие с тем же ключом. Ключ Kafka равен строковому `item_id`, поэтому сообщения попадают в одну партицию, которую в группе читает один воркер. Он обрабатывает записи последовательно, включая ретраи. Для разных партиций общего порядка нет.

При SIGINT или SIGTERM воркер завершает текущую обработку, подтверждает смещение и закрывает consumer и producer. При аварийной остановке неподтверждённое сообщение читается заново.

## Регламентные задачи и тесты

```sh
python -m jobs.moderation_monitor
tail -1 logs/moderation_monitor.log
python -m jobs.outbox_cleanup
python -m pytest -q
```

Для cron замените `/srv/moderation/backend` в [примере](jobs/crontab.example) абсолютным путём к каталогу сервиса, создайте `logs` и добавьте строки через `crontab -e`. Для нестандартной базы задайте переменную окружения процесса. Монитор раз в пять минут пишет число ожидающих задач, число неопубликованных событий, их максимальный возраст в секундах и количество ошибок за час. Ожидание свыше 600 секунд поднимает флаг `alert`. Параллельный запуск пропускается благодаря `flock`. Ежедневная очистка под advisory lock удаляет опубликованные события старше суток и отметки обработки старше семи дней.

Тесты используют временный PostgreSQL через pgserver и применяют миграции. Тестовые данные откатываются, клиенты Kafka заменены моками.
