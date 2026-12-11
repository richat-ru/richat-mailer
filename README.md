# richat-mailer

Небольшой агент для рассылок: читает ваш почтовый ящик по IMAP, находит тех, кто уже писал вам и может стать клиентом, и отправляет им HTML-рассылку с обращением по имени.

Работает только с [API RiChat](https://richat.ru/api): разбор писем делает модель из 300+ доступных через один ключ. Другие провайдеры не поддерживаются, см. [LICENSE](LICENSE).

## Что умеет
- Читает папки ящика только на чтение, ничего не удаляет и не меняет.
- Группирует переписку по контактам, оценивает заинтересованность и стадию разговора, пишет `contacts.csv`.
- Отправляет тестовое письмо на ваш адрес.
- Отправляет рассылку по списку `recipients.csv` с паузой между письмами; повторно никому не отправляет.
- Добавляет в письмо заголовок List-Unsubscribe.

## Что нужно
- Python 3, зависимости не нужны.
- Ящик с доступом по IMAP/SMTP и паролем приложения.
- Ключ RiChat: [richat.ru/api](https://richat.ru/api).

## Запуск
```bash
cp .env.example .env              # заполните значения
cp product_facts.example.txt product_facts.txt   # факты о вашем продукте
set -a; . ./.env; set +a
python3 scan.py --folders         # имена папок
python3 scan.py                   # -> contacts.csv
```
Отредактируйте `newsletter.html` и `subject.txt`, создайте `recipients.csv` с колонками `email,name,approve` (рассылка уходит только строкам с `approve=yes`).
```bash
python3 newsletter.py --preview                       # письмо откроется в браузере, ничего не отправляется
python3 newsletter.py --send recipients.csv --dry-run  # кому и с каким обращением уйдёт рассылка
python3 newsletter.py --test you@example.com --name "Иван Иванов"
python3 newsletter.py --send recipients.csv --delay 600
```

## Ответственность
Рассылайте только тем, кто дал согласие или с кем у вас есть переписка по теме, и всегда давайте возможность отписаться. Начинайте с 20–30 писем в день и проверьте SPF, DKIM и DMARC вашего домена.
