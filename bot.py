import telebot
from telebot import types
import os
import random
import psycopg2
from psycopg2.extras import RealDictCursor
from flask import Flask
import threading
import time

# ========== НАСТРОЙКИ ИЗ ПЕРЕМЕННЫХ ОКРУЖЕНИЯ ==========
TOKEN = os.environ.get('TOKEN')
ADMIN_ID = int(os.environ.get('ADMIN_ID', 0))
DATABASE_URL = os.environ.get('DATABASE_URL')

if not TOKEN or not ADMIN_ID or not DATABASE_URL:
    raise ValueError("❌ Не заданы переменные окружения: TOKEN, ADMIN_ID, DATABASE_URL")

bot = telebot.TeleBot(TOKEN)
app = Flask(__name__)

# ========== ПОДКЛЮЧЕНИЕ К POSTGRESQL ==========
def get_db_connection():
    """Создает подключение к базе данных"""
    return psycopg2.connect(DATABASE_URL, cursor_factory=RealDictCursor)

def init_database():
    """Создает таблицы, если их нет"""
    conn = get_db_connection()
    cur = conn.cursor()
    
    # Создаем таблицу для модов
    cur.execute('''
        CREATE TABLE IF NOT EXISTS mods (
            id SERIAL PRIMARY KEY,
            name TEXT NOT NULL,
            link TEXT NOT NULL,
            category TEXT NOT NULL,
            added_by TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    
    # Создаем таблицу для языковых предпочтений пользователей
    cur.execute('''
        CREATE TABLE IF NOT EXISTS user_language (
            user_id BIGINT PRIMARY KEY,
            language TEXT DEFAULT 'ru'
        )
    ''')
    
    conn.commit()
    cur.close()
    conn.close()
    print("✅ База данных инициализирована")

# ========== РАБОТА С ЯЗЫКОМ ==========
def get_user_lang(user_id):
    """Получает язык пользователя из БД"""
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute('SELECT language FROM user_language WHERE user_id = %s', (user_id,))
    result = cur.fetchone()
    cur.close()
    conn.close()
    return result['language'] if result else 'ru'

def set_user_lang(user_id, lang):
    """Сохраняет язык пользователя в БД"""
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute('''
        INSERT INTO user_language (user_id, language) 
        VALUES (%s, %s)
        ON CONFLICT (user_id) DO UPDATE SET language = %s
    ''', (user_id, lang, lang))
    conn.commit()
    cur.close()
    conn.close()

# ========== РАБОТА С МОДАМИ ==========
def get_mods_by_category(category):
    """Получает моды из категории"""
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute('SELECT name, link, added_by FROM mods WHERE category = %s ORDER BY name', (category,))
    mods = cur.fetchall()
    cur.close()
    conn.close()
    return mods

def get_all_mods():
    """Получает все моды"""
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute('SELECT name, link, added_by, category FROM mods ORDER BY category, name')
    mods = cur.fetchall()
    cur.close()
    conn.close()
    return mods

def add_mod(name, link, category, added_by):
    """Добавляет новый мод"""
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute(
        'INSERT INTO mods (name, link, category, added_by) VALUES (%s, %s, %s, %s)',
        (name, link, category, added_by)
    )
    conn.commit()
    cur.close()
    conn.close()

def delete_mod(name, category):
    """Удаляет мод"""
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute('DELETE FROM mods WHERE name = %s AND category = %s', (name, category))
    deleted = cur.rowcount > 0
    conn.commit()
    cur.close()
    conn.close()
    return deleted

def search_mods(query):
    """Ищет моды по названию"""
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute(
        'SELECT name, link, added_by, category FROM mods WHERE LOWER(name) LIKE %s',
        (f'%{query.lower()}%',)
    )
    results = cur.fetchall()
    cur.close()
    conn.close()
    return results

def get_random_mod():
    """Получает случайный мод"""
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute('SELECT name, link, added_by, category FROM mods ORDER BY RANDOM() LIMIT 1')
    mod = cur.fetchone()
    cur.close()
    conn.close()
    return mod

# ========== ТЕКСТЫ НА РАЗНЫХ ЯЗЫКАХ ==========
TEXTS = {
    'ru': {
        'welcome': "👋 Добро пожаловать в **GMod Mod Sorter Bot**!\n\n"
                   "🤖 Я помогу тебе найти лучшие моды для Garry's Mod, Half-Life 2 и Team Fortress 2\n\n"
                   "📚 **Доступные команды:**\n"
                   "/categories - посмотреть категории модов\n"
                   "/search - поиск модов\n"
                   "/random - случайный мод\n"
                   "/hl2 - моды по Half-Life 2\n"
                   "/gmod - моды по Garry's Mod\n"
                   "/tf2 - моды по Team Fortress 2\n\n"
                   "❓ Если есть вопросы - пиши @DurovDachshund",
        
        'choose_lang': "🌍 Выбери язык / Choose language:",
        'lang_changed': "✅ Язык изменен на Русский",
        
        'no_mods': "😕 В этой категории пока нет модов",
        'added_by': "Добавлено:",
        'search_prompt': "🔍 Введите название мода для поиска:",
        'no_results': "😕 Ничего не найдено",
        'random_mod': "🎲 Случайный мод:",
        'categories': "📂 Доступные категории:",
        'weapons': "🔫 Оружие",
        'maps': "🗺️ Карты",
        'skins': "👕 Скины и модели",
        'tools': "🛠️ Инструменты",
        'hl2': "🧪 Half-Life 2",
        'gmod': "🎮 Garry's Mod",
        'tf2': "🏃 Team Fortress 2",
        'not_admin': "⛔ Только администратор может использовать эту команду!"
    },
    'en': {
        'welcome': "👋 Welcome to **GMod Mod Sorter Bot**!\n\n"
                   "🤖 I'll help you find the best mods for Garry's Mod, Half-Life 2 and Team Fortress 2\n\n"
                   "📚 **Available commands:**\n"
                   "/categories - browse mod categories\n"
                   "/search - search mods\n"
                   "/random - random mod\n"
                   "/hl2 - Half-Life 2 mods\n"
                   "/gmod - Garry's Mod mods\n"
                   "/tf2 - Team Fortress 2 mods\n\n"
                   "❓ Questions? Contact @DurovDachshund",
        
        'choose_lang': "🌍 Choose language / Выбери язык:",
        'lang_changed': "✅ Language changed to English",
        
        'no_mods': "😕 No mods in this category yet",
        'added_by': "Added by:",
        'search_prompt': "🔍 Enter mod name to search:",
        'no_results': "😕 Nothing found",
        'random_mod': "🎲 Random mod:",
        'categories': "📂 Available categories:",
        'weapons': "🔫 Weapons",
        'maps': "🗺️ Maps",
        'skins': "👕 Skins & Models",
        'tools': "🛠️ Tools",
        'hl2': "🧪 Half-Life 2",
        'gmod': "🎮 Garry's Mod",
        'tf2': "🏃 Team Fortress 2",
        'not_admin': "⛔ Only admin can use this command!"
    }
}

# ========== ПРОВЕРКА АДМИНА ==========
def is_admin(user_id):
    return user_id == ADMIN_ID

# ========== ПРИВЕТСТВИЕ ДО /START ==========
@bot.message_handler(commands=['start'])
def start(message):
    # Отправляем красивое приветствие
    bot.send_message(
        message.chat.id,
        "👋 **Нужен быстрый и удобный поиск модов на игры?** 🎮\n"
        "✨ **тебе к нам!** ✅\n"
        "🔒 **У нас ты можешь быстро найти моды без вирусов**\n"
        "━━━━━━━━━━━━━━━━━━━━━",
        parse_mode='Markdown'
    )
    
    # Показываем выбор языка
    markup = types.InlineKeyboardMarkup(row_width=2)
    btn_ru = types.InlineKeyboardButton("🇷🇺 Русский", callback_data="lang_ru")
    btn_en = types.InlineKeyboardButton("🇬🇧 English", callback_data="lang_en")
    markup.add(btn_ru, btn_en)
    
    bot.send_message(
        message.chat.id,
        "🌍 Выбери язык / Choose language:",
        reply_markup=markup
    )

# ========== ОБРАБОТКА ВЫБОРА ЯЗЫКА ==========
@bot.callback_query_handler(func=lambda call: call.data.startswith('lang_'))
def language_callback(call):
    lang = call.data.split('_')[1]
    set_user_lang(call.from_user.id, lang)
    
    bot.edit_message_reply_markup(call.message.chat.id, call.message.message_id)
    
    bot.send_message(
        call.message.chat.id,
        TEXTS[lang]['welcome'],
        parse_mode='Markdown'
    )

# ========== КОМАНДА ДЛЯ КАТЕГОРИЙ ==========
@bot.message_handler(commands=['categories'])
def show_categories(message):
    lang = get_user_lang(message.from_user.id)
    
    markup = types.InlineKeyboardMarkup(row_width=2)
    categories = [
        ('weapons', TEXTS[lang]['weapons']),
        ('maps', TEXTS[lang]['maps']),
        ('skins', TEXTS[lang]['skins']),
        ('tools', TEXTS[lang]['tools']),
        ('hl2', TEXTS[lang]['hl2']),
        ('gmod', TEXTS[lang]['gmod']),
        ('tf2', TEXTS[lang]['tf2'])
    ]
    
    for cat_id, cat_name in categories:
        markup.add(types.InlineKeyboardButton(cat_name, callback_data=f"cat_{cat_id}"))
    
    bot.send_message(
        message.chat.id,
        TEXTS[lang]['categories'],
        reply_markup=markup
    )

# ========== ПОКАЗ МОДОВ ИЗ КАТЕГОРИИ ==========
@bot.callback_query_handler(func=lambda call: call.data.startswith('cat_'))
def show_category_mods(call):
    lang = get_user_lang(call.from_user.id)
    category = call.data[4:]
    
    mods = get_mods_by_category(category)
    
    if not mods:
        bot.answer_callback_query(call.id, TEXTS[lang]['no_mods'], show_alert=True)
        return
    
    response = f"{TEXTS[lang]['categories']} {TEXTS[lang][category]}\n━━━━━━━━━━━━━━\n\n"
    
    for mod in mods:
        response += f"📌 **{mod['name']}**\n"
        response += f"🔗 [Ссылка]({mod['link']})\n"
        response += f"👤 {TEXTS[lang]['added_by']} {mod['added_by']}\n"
        response += "━━━━━━━━━━━━━━\n\n"
    
    bot.edit_message_text(
        response,
        call.message.chat.id,
        call.message.message_id,
        parse_mode='Markdown',
        disable_web_page_preview=True
    )

# ========== ПОИСК МОДОВ ==========
@bot.message_handler(commands=['search'])
def search_prompt(message):
    lang = get_user_lang(message.from_user.id)
    msg = bot.send_message(message.chat.id, TEXTS[lang]['search_prompt'])
    bot.register_next_step_handler(msg, search_mods)

def search_mods(message):
    lang = get_user_lang(message.from_user.id)
    query = message.text
    
    results = search_mods(query)
    
    if not results:
        bot.reply_to(message, TEXTS[lang]['no_results'])
        return
    
    response = f"🔍 **Результаты поиска:**\n━━━━━━━━━━━━━━\n\n"
    for mod in results[:10]:
        response += f"📌 **{mod['name']}**\n"
        response += f"📂 Категория: {mod['category']}\n"
        response += f"🔗 [Ссылка]({mod['link']})\n"
        response += "━━━━━━━━━━━━━━\n\n"
    
    bot.reply_to(message, response, parse_mode='Markdown', disable_web_page_preview=True)

# ========== СЛУЧАЙНЫЙ МОД ==========
@bot.message_handler(commands=['random'])
def random_mod(message):
    lang = get_user_lang(message.from_user.id)
    
    mod = get_random_mod()
    
    if not mod:
        bot.reply_to(message, TEXTS[lang]['no_mods'])
        return
    
    response = f"{TEXTS[lang]['random_mod']}\n━━━━━━━━━━━━━━\n\n"
    response += f"📌 **{mod['name']}**\n"
    response += f"📂 Категория: {mod['category']}\n"
    response += f"🔗 [Ссылка]({mod['link']})\n"
    
    bot.reply_to(message, response, parse_mode='Markdown', disable_web_page_preview=True)

# ========== КОМАНДЫ ДЛЯ КОНКРЕТНЫХ ИГР ==========
@bot.message_handler(commands=['hl2'])
def hl2_mods(message):
    show_game_mods(message, 'hl2', 'Half-Life 2')

@bot.message_handler(commands=['gmod'])
def gmod_mods(message):
    show_game_mods(message, 'gmod', 'Garry\'s Mod')

@bot.message_handler(commands=['tf2'])
def tf2_mods(message):
    show_game_mods(message, 'tf2', 'Team Fortress 2')

def show_game_mods(message, category, game_name):
    lang = get_user_lang(message.from_user.id)
    mods = get_mods_by_category(category)
    
    if not mods:
        bot.reply_to(message, f"😕 {TEXTS[lang]['no_mods']} для {game_name}")
        return
    
    response = f"🎮 **Моды для {game_name}:**\n━━━━━━━━━━━━━━\n\n"
    
    for mod in mods:
        response += f"📌 **{mod['name']}**\n"
        response += f"🔗 [Ссылка]({mod['link']})\n"
        response += "━━━━━━━━━━━━━━\n\n"
    
    if len(response) > 4000:
        for i in range(0, len(response), 4000):
            bot.reply_to(message, response[i:i+4000], parse_mode='Markdown', disable_web_page_preview=True)
    else:
        bot.reply_to(message, response, parse_mode='Markdown', disable_web_page_preview=True)

# ========== АДМИНСКИЕ КОМАНДЫ ==========
@bot.message_handler(commands=['addmod'])
def add_mod_start(message):
    if not is_admin(message.from_user.id):
        bot.reply_to(message, TEXTS[get_user_lang(message.from_user.id)]['not_admin'])
        return
    
    lang = get_user_lang(message.from_user.id)
    
    markup = types.InlineKeyboardMarkup(row_width=2)
    categories = [
        ('weapons', TEXTS[lang]['weapons']),
        ('maps', TEXTS[lang]['maps']),
        ('skins', TEXTS[lang]['skins']),
        ('tools', TEXTS[lang]['tools']),
        ('hl2', TEXTS[lang]['hl2']),
        ('gmod', TEXTS[lang]['gmod']),
        ('tf2', TEXTS[lang]['tf2'])
    ]
    
    for cat_id, cat_name in categories:
        markup.add(types.InlineKeyboardButton(cat_name, callback_data=f"addmod_cat_{cat_id}"))
    
    bot.send_message(
        message.chat.id,
        "📥 **Выбери категорию для нового мода:**",
        reply_markup=markup,
        parse_mode='Markdown'
    )

@bot.callback_query_handler(func=lambda call: call.data.startswith('addmod_cat_'))
def add_mod_category(call):
    if not is_admin(call.from_user.id):
        bot.answer_callback_query(call.id, "⛔ Нет прав")
        return
    
    category = call.data[11:]
    bot.answer_callback_query(call.id)
    
    msg = bot.send_message(
        call.message.chat.id,
        f"📝 Отправь название и ссылку на мод в формате:\n`Название | ссылка`\n\n"
        f"Например: `M9K Weapons | https://steamcommunity.com/workshop/filedetails/?id=438924856`",
        parse_mode='Markdown'
    )
    
    bot.register_next_step_handler(msg, lambda m: save_new_mod(m, category))

def save_new_mod(message, category):
    if not is_admin(message.from_user.id):
        return
    
    try:
        parts = message.text.split('|')
        if len(parts) < 2:
            bot.reply_to(message, "❌ Неправильный формат! Используй: Название | ссылка")
            return
        
        name = parts[0].strip()
        link = parts[1].strip()
        
        add_mod(name, link, category, '@DurovDachshund')
        
        bot.reply_to(
            message, 
            f"✅ **Мод успешно добавлен!**\n\n"
            f"📌 **{name}**\n"
            f"📂 Категория: {category}\n"
            f"🔗 {link}",
            parse_mode='Markdown',
            disable_web_page_preview=True
        )
        
    except Exception as e:
        bot.reply_to(message, f"❌ Ошибка: {e}")

@bot.message_handler(commands=['mymods'])
def show_my_mods(message):
    if not is_admin(message.from_user.id):
        bot.reply_to(message, TEXTS[get_user_lang(message.from_user.id)]['not_admin'])
        return
    
    mods = get_all_mods()
    
    if not mods:
        bot.reply_to(message, "📭 База модов пуста")
        return
    
    response = "📚 **Все моды в базе:**\n━━━━━━━━━━━━━━\n\n"
    
    # Группируем по категориям
    by_category = {}
    for mod in mods:
        cat = mod['category']
        if cat not in by_category:
            by_category[cat] = []
        by_category[cat].append(mod)
    
    category_names = {
        'weapons': '🔫 Оружие',
        'maps': '🗺️ Карты',
        'skins': '👕 Скины',
        'tools': '🛠️ Инструменты',
        'hl2': '🧪 Half-Life 2',
        'gmod': '🎮 Garry\'s Mod',
        'tf2': '🏃 Team Fortress 2'
    }
    
    for cat, mod_list in by_category.items():
        cat_name = category_names.get(cat, cat)
        response += f"**{cat_name}** ({len(mod_list)} модов)\n"
        for mod in mod_list:
            response += f"  • {mod['name']}\n"
        response += "\n"
    
    if len(response) > 4000:
        for i in range(0, len(response), 4000):
            bot.reply_to(message, response[i:i+4000], parse_mode='Markdown')
    else:
        bot.reply_to(message, response, parse_mode='Markdown')

@bot.message_handler(commands=['delmod'])
def delete_mod(message):
    if not is_admin(message.from_user.id):
        bot.reply_to(message, TEXTS[get_user_lang(message.from_user.id)]['not_admin'])
        return
    
    bot.reply_to(
        message,
        "❌ Для удаления мода напиши:\n`/delmodconfirm Категория | Название`\n\n"
        "Например: `/delmodconfirm weapons | M9K Weapons`\n\n"
        "**Доступные категории:** weapons, maps, skins, tools, hl2, gmod, tf2",
        parse_mode='Markdown'
    )

@bot.message_handler(commands=['delmodconfirm'])
def delete_mod_confirm(message):
    if not is_admin(message.from_user.id):
        return
    
    try:
        text = message.text.replace('/delmodconfirm', '').strip()
        parts = text.split('|')
        if len(parts) < 2:
            bot.reply_to(message, "❌ Формат: /delmodconfirm Категория | Название")
            return
        
        category = parts[0].strip().lower()
        name = parts[1].strip()
        
        deleted = delete_mod(name, category)
        
        if deleted:
            bot.reply_to(message, f"✅ Мод **{name}** удален!", parse_mode='Markdown')
        else:
            bot.reply_to(message, f"❌ Мод '{name}' не найден в категории {category}")
            
    except Exception as e:
        bot.reply_to(message, f"❌ Ошибка: {e}")

# ========== FLASK ДЛЯ RENDER ==========
@app.route('/')
def index():
    return "Bot is running! 🤖"

def run_bot():
    """Запускает бота в отдельном потоке"""
    try:
        print("🤖 Бот запускается...")
        bot.infinity_polling()
    except Exception as e:
        print(f"❌ Ошибка бота: {e}")
        time.sleep(5)
        run_bot()

# ========== ЗАПУСК ==========
if __name__ == '__main__':
    # Инициализируем базу данных
    init_database()
    
    # Добавляем начальные моды, если база пуста
    if not get_all_mods():
        print("📦 Добавляю начальные моды...")
        initial_mods = [
            ('M9K Weapon Pack', 'https://steamcommunity.com/workshop/filedetails/?id=438924856', 'weapons'),
            ('TFA Base', 'https://steamcommunity.com/workshop/filedetails/?id=735611131', 'weapons'),
            ('gm_construct', 'https://steamcommunity.com/workshop/filedetails/?id=567890123', 'maps'),
            ('gm_bigcity', 'https://steamcommunity.com/workshop/filedetails/?id=456789012', 'maps'),
            ('HD Player Models', 'https://steamcommunity.com/workshop/filedetails/?id=345678901', 'skins'),
            ('Wiremod', 'https://steamcommunity.com/workshop/filedetails/?id=160250458', 'tools'),
            ('HL2: Update', 'https://steamcommunity.com/workshop/filedetails/?id=654321987', 'hl2'),
            ('ULX Admin Mod', 'https://steamcommunity.com/workshop/filedetails/?id=234567890', 'gmod'),
            ('TF2 Classic Weapons', 'https://steamcommunity.com/workshop/filedetails/?id=123456789', 'tf2')
        ]
        
        for name, link, category in initial_mods:
            add_mod(name, link, category, '@DurovDachshund')
        print("✅ Начальные моды добавлены")
    
    # Запускаем бота в отдельном потоке
    bot_thread = threading.Thread(target=run_bot, daemon=True)
    bot_thread.start()
    
    # Запускаем Flask сервер
    port = int(os.environ.get('PORT', 10000))
    print(f"🌐 Flask сервер запущен на порту {port}")
    app.run(host='0.0.0.0', port=port)