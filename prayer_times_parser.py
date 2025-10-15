# prayer_times_parser.py
import requests
from bs4 import BeautifulSoup
import logging

# Настройка логирования для парсера
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# URL главной страницы mihrab.ru
BASE_URL = "https://mihrab.ru/"

def get_prayer_times():
    """
    Функция для получения времени молитв с главной страницы mihrab.ru.
    Возвращает словарь с названиями молитв и временем или None в случае ошибки.
    """
    try:
        logger.info(f"Попытка получить данные с {BASE_URL}")
        response = requests.get(BASE_URL, headers={
            'User-Agent': 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
        })
        response.raise_for_status() # Вызывает исключение для кодов ошибок HTTP

        soup = BeautifulSoup(response.text, 'lxml')

        # Находим контейнер с временами молитв
        # Ищем div с классом 'islamicontainer'
        prayer_container = soup.find('div', class_='islamicontainer')
        if not prayer_container:
            logger.error("Контейнер с временами молитв не найден.")
            return None

        # Находим список молитв внутри контейнера
        # Ищем ul с классом 'modiptultimer'
        prayer_list = prayer_container.find('ul', class_='modiptultimer')
        if not prayer_list:
            logger.error("Список молитв не найден внутри контейнера.")
            return None

        # Извлекаем каждую молитву (li с классом 'modiptprayer')
        prayer_times = {}
        for li in prayer_list.find_all('li', class_='modiptprayer'):
            # Время молитвы - это текст внутри тега <span>
            time_span = li.find('span')
            if time_span:
                prayer_time = time_span.get_text(strip=True)
                # Название молитвы - это текст LI до (и не включая) текста SPAN
                # Получаем полный текст LI
                full_text = li.get_text(strip=True)
                # Убираем из него текст времени
                prayer_name = full_text.replace(prayer_time, '', 1).strip() # Удаляем первое вхождение времени и лишние пробелы

                prayer_times[prayer_name] = prayer_time
            else:
                # Если span с временем не найден, используем весь текст как название, время = "Неизвестно"
                logger.warning(f"Время для молитвы '{li.get_text(strip=True)}' не найдено.")
                prayer_times[li.get_text(strip=True)] = "Неизвестно"

        return prayer_times

    except requests.exceptions.RequestException as e:
        logger.error(f"Ошибка при запросе к сайту: {e}")
        return None
    except Exception as e:
        logger.error(f"Произошла ошибка при парсинге: {e}")
        return None

def get_daily_quote():
    """
    Функция для получения 'Аята дня' с главной страницы mihrab.ru.
    Возвращает строку с текстом аята или None в случае ошибки.
    """
    try:
        logger.info(f"Попытка получить 'Аят дня' с {BASE_URL}")
        response = requests.get(BASE_URL, headers={
            'User-Agent': 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
        })
        response.raise_for_status() # Вызывает исключение для кодов ошибок HTTP

        soup = BeautifulSoup(response.text, 'lxml')

        # Находим блок с цитатой
        # Ищем div с id 'srq_quote' внутри div с class 'random_quote'
        quote_div = soup.find('div', class_='random_quote')
        if not quote_div:
            logger.error("Блок 'Аят дня' не найден.")
            return None

        quote_text_element = quote_div.find('div', id='srq_quote')
        if not quote_text_element:
            logger.error("Текст 'Аята дня' не найден.")
            return None

        quote_text = quote_text_element.get_text(strip=True)

        # (Опционально) Попробуем найти автора/источник (тег b внутри srq_author)
        # author_element = quote_div.find('div', id='srq_author').find('b')
        # author = author_element.get_text(strip=True) if author_element else ""

        # Возвращаем только текст цитаты
        return quote_text

    except requests.exceptions.RequestException as e:
        logger.error(f"Ошибка при запросе к сайту для получения цитаты: {e}")
        return None
    except Exception as e:
        logger.error(f"Произошла ошибка при парсинге 'Аята дня': {e}")
        return None

if __name__ == "__main__":
    # Тестовый запуск парсера
    times = get_prayer_times()
    if times:
        print("Время молитв:")
        for name, time in times.items():
            print(f"{name}: {time}")
    else:
        print("Не удалось получить время молитв.")

    print("\n---\n")

    quote = get_daily_quote()
    if quote:
        print(f"Аят дня:\n{quote}")
    else:
        print("Не удалось получить 'Аят дня'.")