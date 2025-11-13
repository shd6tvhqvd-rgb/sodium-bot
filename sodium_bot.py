import telebot
import numpy as np
import matplotlib.pyplot as plt
from io import BytesIO

API_TOKEN = '8442638085:AAFMsxnCFkmEg04cHIVmUDFAQulpeP2OMgo'
bot = telebot.TeleBot(API_TOKEN)

user_data = {}
CALIBRATION_LEVELS = [0.1, 1, 2, 3, 4, 5, 6]
CALIBRATION_NAMES = ['0.1 мг/кг', '1 мг/кг', '2 мг/кг', '3 мг/кг', '4 мг/кг', '5 мг/кг', '6 мг/кг']

class CalibrationData:
    def __init__(self):
        self.levels = {level: [] for level in CALIBRATION_LEVELS}
        self.current_level_index = 0
        self.is_calibrating = False
        self.calibration_curve = None

    def add_measurement(self, level, values):
        if level in self.levels:
            self.levels[level].extend(values)

    def get_averages(self):
        averages = {}
        for level, values in self.levels.items():
            if values:
                averages[level] = np.mean(values)
        return averages

    def clear_data(self):
        self.levels = {level: [] for level in CALIBRATION_LEVELS}
        self.current_level_index = 0
        self.is_calibrating = False

def get_user_data(chat_id):
    if chat_id not in user_data:
        user_data[chat_id] = CalibrationData()
    return user_data[chat_id]

@bot.message_handler(commands=['start'])
def send_welcome(message):
    markup = telebot.types.ReplyKeyboardMarkup(resize_keyboard=True, row_width=2)
    btn1 = telebot.types.KeyboardButton('📊 Заполнить уровни')
    btn2 = telebot.types.KeyboardButton('🔍 Проверить уровни')
    btn3 = telebot.types.KeyboardButton('📈 Построить график')
    btn4 = telebot.types.KeyboardButton('🧪 Измерить пробу')
    btn5 = telebot.types.KeyboardButton('🔄 Сбросить')
    markup.add(btn1, btn2, btn3, btn4, btn5)

    bot.send_message(message.chat.id,
                    "👋 Бот для анализа ионов натрия!\n"
                    "⚠️ Результат умножается на 15 (разбавление пробы)\n"
                    "Выберите действие:",
                    reply_markup=markup)

@bot.message_handler(func=lambda message: message.text == '📊 Заполнить уровни')
def start_calibration(message):
    user_data_obj = get_user_data(message.chat.id)
    user_data_obj.clear_data()
    user_data_obj.is_calibrating = True
    user_data_obj.current_level_index = 0
    bot.send_message(message.chat.id, f"Введите значения для {CALIBRATION_NAMES[0]} (через запятую):")

@bot.message_handler(func=lambda message: get_user_data(message.chat.id).is_calibrating)
def handle_calibration_input(message):
    user_data_obj = get_user_data(message.chat.id)
    try:
        values = [float(x.strip()) for x in message.text.split(',')]
        current_level = CALIBRATION_LEVELS[user_data_obj.current_level_index]
        user_data_obj.add_measurement(current_level, values)
        user_data_obj.current_level_index += 1

        if user_data_obj.current_level_index < len(CALIBRATION_LEVELS):
            next_level_name = CALIBRATION_NAMES[user_data_obj.current_level_index]
            bot.send_message(message.chat.id, f"✅ Сохранено! Введите значения для {next_level_name}:")
        else:
            user_data_obj.is_calibrating = False
            bot.send_message(message.chat.id, "🎉 Все уровни заполнены!")
    except:
        bot.send_message(message.chat.id, "❌ Ошибка! Введите числа через запятую.")

@bot.message_handler(func=lambda message: message.text == '🔍 Проверить уровни')
def check_calibration(message):
    user_data_obj = get_user_data(message.chat.id)
    averages = user_data_obj.get_averages()
    if not averages:
        bot.send_message(message.chat.id, "❓ Данные не заполнены!")
        return
    response = "📋 Градуировочные уровни:\n"
    for level, avg in averages.items():
        response += f"• {level} мг/кг: {avg:.2f}\n"
    bot.send_message(message.chat.id, response)

@bot.message_handler(func=lambda message: message.text == '📈 Построить график')
def build_calibration_curve(message):
    user_data_obj = get_user_data(message.chat.id)
    averages = user_data_obj.get_averages()
    if len(averages) < 2:
        bot.send_message(message.chat.id, "❌ Недостаточно данных!")
        return
    try:
        x = np.array(list(averages.keys()))
        y = np.array(list(averages.values()))
        coefficients = np.polyfit(y, x, 1)
        user_data_obj.calibration_curve = np.poly1d(coefficients)

        plt.figure(figsize=(10, 6))
        plt.scatter(y, x, color='blue', s=50)
        y_fit = np.linspace(min(y), max(y), 100)
        x_fit = user_data_obj.calibration_curve(y_fit)
        plt.plot(y_fit, x_fit, 'r-')
        plt.xlabel('Показания прибора')
        plt.ylabel('Концентрация Na⁺ (мг/кг)')
        plt.title('Градуировочная зависимость для ионов натрия')
        plt.grid(True)

        buf = BytesIO()
        plt.savefig(buf, format='png', dpi=150)
        buf.seek(0)
        plt.close()

        bot.send_photo(message.chat.id, buf, caption="✅ Зависимость построена!")
    except Exception as e:
        bot.send_message(message.chat.id, f"❌ Ошибка: {e}")

@bot.message_handler(func=lambda message: message.text == '🧪 Измерить пробу')
def ask_sample_measurement(message):
    user_data_obj = get_user_data(message.chat.id)
    if user_data_obj.calibration_curve is None:
        bot.send_message(message.chat.id, "❌ Сначала постройте градуировочную зависимость!")
        return
    bot.send_message(message.chat.id, "🔬 Введите значения с прибора (через запятую):")

@bot.message_handler(func=lambda message: message.text == '🔄 Сбросить')
def reset_data(message):
    user_data_obj = get_user_data(message.chat.id)
    user_data_obj.clear_data()
    bot.send_message(message.chat.id, "✅ Все данные сброшены!")

@bot.message_handler(func=lambda message: True)
def handle_sample_measurement(message):
    user_data_obj = get_user_data(message.chat.id)
    if user_data_obj.calibration_curve is None:
        return
    try:
        values = [float(x.strip()) for x in message.text.split(',')]
        avg = np.mean(values)
        concentration = user_data_obj.calibration_curve(avg)
        final_concentration = concentration * 15

        bot.send_message(message.chat.id,
                        f"📊 Результаты анализа:\n\n"
                        f"• Измерения прибора: {values}\n"
                        f"• Среднее значение: {avg:.2f}\n"
                        f"• Концентрация в растворе: {concentration:.2f} мг/кг\n"
                        f"• С учетом разбавления (×15): {final_concentration:.2f} мг/кг\n\n"
                        f"✅ Na⁺ = {final_concentration:.2f} мг/кг")
    except:
        pass

print("Бот запущен...")
bot.polling()