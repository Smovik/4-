from flask import Flask, render_template, request, redirect, url_for, jsonify
import sqlite3
import json
import random
import math
import requests
from datetime import datetime, timedelta

app = Flask(__name__)

# --- ГЕНЕРАТОРЫ ---
SURNAMES = ["Смирнов", "Иванов", "Кузнецов", "Соколов", "Попов", "Лебедев", "Козлов", "Новиков", "Морозов", "Петров"]
NAMES = ["Александр", "Сергей", "Дмитрий", "Андрей", "Алексей", "Максим", "Евгений", "Иван", "Михаил"]
PATRONYMICS = ["Викторович", "Иванович", "Петрович", "Сергеевич", "Александрович", "Николаевич"]
TYPES = ["Классический", "Ежемесячный", "Капитализация"]


# --- КУРСЫ ВАЛЮТ (ЦБ РФ) ---
def get_cbr_rates():
    try:
        r = requests.get('https://www.cbr-xml-daily.ru/daily_json.js', timeout=2)
        data = r.json()
        return {
            'USD': data['Valute']['USD']['Value'],
            'EUR': data['Valute']['EUR']['Value'],
            'CNY': data['Valute']['CNY']['Value']
        }
    except:
        return {'USD': 0.0, 'EUR': 0.0, 'CNY': 0.0}


@app.context_processor
def inject_rates():
    return dict(rates=get_cbr_rates())


# --- БАЗА ДАННЫХ ---
def init_db():
    with sqlite3.connect('komkov_final_v11.db') as conn:
        cursor = conn.cursor()

        cursor.execute(
            '''CREATE TABLE IF NOT EXISTS deposits (id INTEGER PRIMARY KEY AUTOINCREMENT, client TEXT, passport TEXT, amount REAL, term INTEGER, type TEXT, profit REAL, date_created TEXT)''')
        cursor.execute(
            '''CREATE TABLE IF NOT EXISTS tariffs (id INTEGER PRIMARY KEY, name TEXT, rate REAL, description TEXT)''')
        cursor.execute(
            '''CREATE TABLE IF NOT EXISTS rules (id INTEGER PRIMARY KEY, name TEXT, min_amount REAL, min_term INTEGER, bonus_rate REAL)''')
        cursor.execute('''CREATE TABLE IF NOT EXISTS employees (id INTEGER PRIMARY KEY, fio TEXT, position TEXT)''')
        cursor.execute('''CREATE TABLE IF NOT EXISTS branches (id INTEGER PRIMARY KEY, address TEXT, phone TEXT)''')

        cursor.execute("SELECT COUNT(*) FROM tariffs")
        if cursor.fetchone()[0] == 0:
            # Тарифы
            cursor.execute("INSERT INTO tariffs (name, rate, description) VALUES (?,?,?)",
                           ("Классический", 16.0, "Максимальная доходность"))
            cursor.execute("INSERT INTO tariffs (name, rate, description) VALUES (?,?,?)",
                           ("Ежемесячный", 13.0, "Рентный доход"))
            cursor.execute("INSERT INTO tariffs (name, rate, description) VALUES (?,?,?)",
                           ("Капитализация", 14.5, "Сложный процент"))

            # Правила
            cursor.execute("INSERT INTO rules (name, min_amount, min_term, bonus_rate) VALUES (?,?,?,?)",
                           ("Бонус за крупную сумму", 1000000, 0, 1.0))
            cursor.execute("INSERT INTO rules (name, min_amount, min_term, bonus_rate) VALUES (?,?,?,?)",
                           ("Бонус за долгий срок", 0, 12, 1.5))

            # Клиенты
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

            conn.commit()


@app.template_filter('money')
def money_filter(value):
    return "{:,.0f}".format(value or 0).replace(',', ' ')


# --- API ---
@app.route('/api/get_config')
def get_config():
    with sqlite3.connect('komkov_final_v11.db') as conn:
        conn.row_factory = sqlite3.Row
        tariffs = conn.execute("SELECT name, rate FROM tariffs").fetchall()
        rules = conn.execute("SELECT min_amount, min_term, bonus_rate FROM rules").fetchall()
        return jsonify({
            "rates": {row['name']: row['rate'] for row in tariffs},
            "rules": [dict(row) for row in rules]
        })


# --- РОУТЫ ---
@app.route('/')
def home():
    init_db()
    return render_template('home.html')


@app.route('/analytics')
def analytics():
    init_db()
    with sqlite3.connect('komkov_final_v11.db') as conn:
        total_sum = conn.execute("SELECT SUM(amount) FROM deposits").fetchone()[0] or 0
        count = conn.execute("SELECT COUNT(*) FROM deposits").fetchone()[0] or 0
        types_data = conn.execute("SELECT type, COUNT(*) FROM deposits GROUP BY type").fetchall()
        dates_data = conn.execute("SELECT date_created, amount FROM deposits ORDER BY date_created ASC").fetchall()
        terms_data = conn.execute("SELECT term, COUNT(*) FROM deposits GROUP BY term ORDER BY term").fetchall()
        avg_data = conn.execute("SELECT type, AVG(amount) FROM deposits GROUP BY type").fetchall()
    return render_template('analytics.html', total=total_sum, count=count,
                           c1_labels=json.dumps([r[0] for r in types_data]),
                           c1_values=json.dumps([r[1] for r in types_data]),
                           c2_labels=json.dumps([r[0] for r in dates_data]),
                           c2_values=json.dumps([int(r[1]) for r in dates_data]),
                           c3_labels=json.dumps([f"{r[0]} мес." for r in terms_data]),
                           c3_values=json.dumps([r[1] for r in terms_data]),
                           c4_labels=json.dumps([r[0] for r in avg_data]),
                           c4_values=json.dumps([int(r[1]) for r in avg_data]))


@app.route('/journal')
def journal():
    init_db()
    with sqlite3.connect('komkov_final_v11.db') as conn:
        conn.row_factory = sqlite3.Row
        rows = conn.execute("SELECT * FROM deposits ORDER BY id DESC").fetchall()
        deposits = []
        for row in rows:
            d = dict(row)
            d['rate'] = round((d['profit'] * 1200) / (d['amount'] * d['term']), 1) if d['profit'] > 0 else 0
            deposits.append(d)
    return render_template('journal.html', deposits=deposits)


@app.route('/reference', methods=['GET', 'POST'])
def reference():
    init_db()
    if request.method == 'POST':
        action = request.form.get('action')
        with sqlite3.connect('komkov_final_v11.db') as conn:
            if action == 'edit_client':
                conn.execute("UPDATE deposits SET client = ?, passport = ? WHERE id = ?",
                             (request.form.get('client_name'), request.form.get('client_pass'),
                              request.form.get('client_id')))
            elif action == 'edit_operation':
                dep_id = request.form.get('op_id')
                new_amount = float(request.form.get('op_amount'))
                new_type = request.form.get('op_type')

                # Пересчет прибыли при изменении
                row = conn.execute("SELECT term FROM deposits WHERE id = ?", (dep_id,)).fetchone()
                rate_row = conn.execute("SELECT rate FROM tariffs WHERE name = ?", (new_type,)).fetchone()
                rate = rate_row[0] if rate_row else 10.0
                term = row[0]

                if new_type == "Капитализация":
                    profit = new_amount * (math.pow((1 + (rate / 100) / 12), term)) - new_amount
                else:
                    profit = (new_amount * rate * term) / 1200

                conn.execute("UPDATE deposits SET amount = ?, type = ?, profit = ? WHERE id = ?",
                             (new_amount, new_type, profit, dep_id))

            conn.commit()
        return redirect(url_for('reference'))

    with sqlite3.connect('komkov_final_v11.db') as conn:
        conn.row_factory = sqlite3.Row
        clients = conn.execute("SELECT id, client, passport FROM deposits ORDER BY id DESC LIMIT 50").fetchall()
        deposits = conn.execute(
            "SELECT id, client, amount, type, date_created FROM deposits ORDER BY id DESC LIMIT 50").fetchall()

    return render_template('reference.html', clients=clients, deposits=deposits)


@app.route('/conditions')
def conditions(): return render_template('conditions.html')


@app.route('/thanks')
def thanks(): return render_template('thanks.html')


@app.route('/document/<int:id>')
def view_contract(id):
    with sqlite3.connect('komkov_final_v11.db') as conn:
        conn.row_factory = sqlite3.Row
        row = conn.execute("SELECT * FROM deposits WHERE id = ?", (id,)).fetchone()
        if not row: return "404", 404
        d = dict(row)
        rate = round((d['profit'] * 1200) / (d['amount'] * d['term']), 1) if d['profit'] > 0 else 0
        dt = datetime.strptime(d['date_created'], "%Y-%m-%d")
        contract = {'id': d['id'], 'client': d['client'], 'passport': d.get('passport', 'Не указан'),
                    'amount': d['amount'], 'term': d['term'], 'rate': rate, 'profit': d['profit'], 'type': d['type'],
                    'date': dt.strftime('%d.%m.%Y'),
                    'end_date': (dt + timedelta(days=d['term'] * 30)).strftime("%d.%m.%Y"),
                    'amount_text': f"{int(d['amount'])}"}
    return render_template('contract_view.html', contract=contract)


@app.route('/order/<int:id>')
def view_order(id):
    with sqlite3.connect('komkov_final_v11.db') as conn:
        conn.row_factory = sqlite3.Row
        row = conn.execute("SELECT * FROM deposits WHERE id = ?", (id,)).fetchone()
        if not row: return "404", 404
        d = dict(row)
        dt = datetime.strptime(d['date_created'], "%Y-%m-%d")
        order = {'id': d['id'], 'client': d['client'], 'passport': d.get('passport', 'Не указан'),
                 'amount': d['amount'], 'amount_text': f"{int(d['amount'])}", 'date': dt.strftime('%d.%m.%Y')}
    return render_template('order_view.html', order=order)


@app.route('/create', methods=['GET', 'POST'])
def create():
    init_db()
    timestamp = datetime.now().strftime("%d.%m.%Y")
    contract = None

    with sqlite3.connect('komkov_final_v11.db') as conn:
        conn.row_factory = sqlite3.Row
        t_rows = conn.execute("SELECT name, rate FROM tariffs").fetchall()
        r_rows = conn.execute("SELECT min_amount, min_term, bonus_rate FROM rules").fetchall()
        rates_db = {row['name']: row['rate'] for row in t_rows}
        rules_db = [dict(row) for row in r_rows]

    if request.method == 'POST':
        client = request.form.get('client')
        pass_s = request.form.get('pass_series')
        pass_n = request.form.get('pass_num')
        passport = f"{pass_s} {pass_n}"

        amount = float(request.form.get('amount'))
        term = int(request.form.get('term'))
        dtype = request.form.get('type')

        rate = rates_db.get(dtype, 10.0)
        for r in rules_db:
            if amount >= r['min_amount'] and term >= r['min_term']:
                rate += r['bonus_rate']

        if dtype == "Капитализация":
            profit = amount * (math.pow((1 + (rate / 100) / 12), term)) - amount
        else:
            profit = (amount * rate * term) / 1200

        with sqlite3.connect('komkov_final_v11.db') as conn:
            cur = conn.cursor()
            cur.execute(
                "INSERT INTO deposits (client, passport, amount, term, type, profit, date_created) VALUES (?,?,?,?,?,?,?)",
                (client, passport, amount, term, dtype, profit, datetime.now().strftime("%Y-%m-%d")))
            new_id = cur.lastrowid

        contract = {'id': new_id, 'client': client, 'passport': passport, 'amount': amount, 'term': term,
                    'rate': round(rate, 1), 'profit': profit,
                    'date': timestamp, 'end_date': (datetime.now() + timedelta(days=term * 30)).strftime('%d.%m.%Y'),
                    'type': dtype, 'amount_text': f"{int(amount)}"}
    return render_template('create.html', contract=contract, timestamp=timestamp)


if __name__ == '__main__':
    app.run(debug=True)
