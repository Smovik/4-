import sqlite3
import random
from datetime import datetime, timedelta

DB_NAME = 'komkov_final_v8.db'


def reset_database():
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()

    # 1. Удаляем старые таблицы (чтобы наверняка)
    cursor.execute("DROP TABLE IF EXISTS deposits")
    cursor.execute("DROP TABLE IF EXISTS tariffs")
    cursor.execute("DROP TABLE IF EXISTS employees")
    cursor.execute("DROP TABLE IF EXISTS branches")

    # 2. Создаем заново
    cursor.execute(
        '''CREATE TABLE deposits (id INTEGER PRIMARY KEY AUTOINCREMENT, client TEXT, passport TEXT, amount REAL, term INTEGER, type TEXT, profit REAL, date_created TEXT)''')
    cursor.execute('''CREATE TABLE tariffs (id INTEGER PRIMARY KEY, name TEXT, rate REAL, description TEXT)''')
    cursor.execute('''CREATE TABLE employees (id INTEGER PRIMARY KEY, fio TEXT, position TEXT)''')
    cursor.execute('''CREATE TABLE branches (id INTEGER PRIMARY KEY, address TEXT, phone TEXT)''')

    # 3. Наполняем Тарифами
    print("Добавляем тарифы...")
    cursor.execute("INSERT INTO tariffs (name, rate, description) VALUES (?,?,?)",
                   ("Классический", 16.0, "Максимальная доходность"))
    cursor.execute("INSERT INTO tariffs (name, rate, description) VALUES (?,?,?)",
                   ("Ежемесячный", 13.0, "Рентный доход"))
    cursor.execute("INSERT INTO tariffs (name, rate, description) VALUES (?,?,?)",
                   ("Капитализация", 14.5, "Сложный процент"))

    # 4. Наполняем Клиентами (45 штук)
    print("Генерируем клиентов...")
    SURNAMES = ["Смирнов", "Иванов", "Кузнецов", "Соколов", "Попов", "Лебедев", "Козлов", "Новиков", "Морозов",
                "Петров"]
    NAMES = ["Александр", "Сергей", "Дмитрий", "Андрей", "Алексей", "Максим", "Евгений", "Иван", "Михаил"]
    PATRONYMICS = ["Викторович", "Иванович", "Петрович", "Сергеевич", "Александрович", "Николаевич"]
    TYPES = ["Классический", "Ежемесячный", "Капитализация"]

    fake_data = []
    for _ in range(45):
        full_name = f"{random.choice(SURNAMES)} {random.choice(NAMES)} {random.choice(PATRONYMICS)}"
        passport = f"{random.randint(1000, 9999)} {random.randint(100000, 999999)}"
        amount = random.randint(100, 10000) * 1000
        term = random.choice([6, 12, 24, 36])
        dtype = random.choice(TYPES)
        rate = 13.5
        profit = (amount * rate * term) / 1200
        date_created = (datetime.now() - timedelta(days=random.randint(0, 365))).strftime("%Y-%m-%d")
        fake_data.append((full_name, passport, amount, term, dtype, profit, date_created))

    cursor.executemany(
        "INSERT INTO deposits (client, passport, amount, term, type, profit, date_created) VALUES (?,?,?,?,?,?,?)",
        fake_data)

    # 5. Остальное
    cursor.execute("INSERT INTO employees (fio, position) VALUES (?,?)", ("Комков Ярослав", "CEO"))
    cursor.execute("INSERT INTO branches (address, phone) VALUES (?,?)", ("СПб, Садовая 21", "8-800-555-35-35"))

    conn.commit()
    conn.close()
    print("БАЗА ДАННЫХ УСПЕШНО ВОССТАНОВЛЕНА! ЗАПУСКАЙ APP.PY")


if __name__ == "__main__":
    reset_database()
