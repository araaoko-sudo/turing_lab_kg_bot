import os
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
import html
import io
import itertools
import random
import re
import qrcode
import telebot
from telebot import types
from PIL import Image, ImageDraw, ImageFont

# @BotFather'дан алган токениңизди ушул жерге коюңуз
BOT_TOKEN = os.environ.get("BOT_TOKEN", "")

bot = telebot.TeleBot(BOT_TOKEN)

MENU_BUTTONS = {
    "📊 Сорттоо GIF",
    "🕵️ Сүрөткө текст катуу",
    "🔓 Сүрөттөн текст окуу",
    "🧮 Чындык таблицасы",
    "🔢 Сан системасы",
    "📱 QR-код жасоо",
}

# Убактылуу маалыматтарды сактоочу сөздүктөр
user_arrays = {}
stego_wait_text = {}
wifi_temp = {}


# ==========================================
# 1. ГРАФИКА ЖАНА ШРИФТ ЖАРДАМЧЫСЫ
# ==========================================
def get_font(size=18):
    try:
        return ImageFont.load_default(size=size)
    except TypeError:
        return ImageFont.load_default()


# ==========================================
# 2. АЛГОРИТМДЕРДИ GIF КЫЛЫП ВИЗУАЛДАШТЫРУУ
# ==========================================
def draw_sort_frame(arr, title, step_info, highlight_a=-1, highlight_b=-1, sorted_indices=None):
    if sorted_indices is None:
        sorted_indices = set()

    width, height = 640, 380
    img = Image.new("RGB", (width, height), "#1e1e2e")
    draw = ImageDraw.Draw(img)

    font_title = get_font(20)
    font_sub = get_font(15)
    font_num = get_font(14)

    draw.text((25, 18), title, fill="#cdd6f4", font=font_title)
    draw.text((25, 48), step_info, fill="#a6adc8", font=font_sub)

    n = len(arr)
    max_val = max(arr) if max(arr) > 0 else 1
    margin_x = 30
    area_w = width - 2 * margin_x
    bar_step = area_w / n
    bar_w = max(10, int(bar_step * 0.75))
    max_bar_h = 220
    base_y = 330

    for i, val in enumerate(arr):
        bar_h = max(15, int((val / max_val) * max_bar_h))
        x0 = int(margin_x + i * bar_step + (bar_step - bar_w) / 2)
        y0 = base_y - bar_h
        x1 = x0 + bar_w
        y1 = base_y

        if i == highlight_a or i == highlight_b:
            color = "#f38ba8"
        elif i in sorted_indices:
            color = "#a6e3a1"
        else:
            color = "#89b4fa"

        draw.rectangle([x0, y0, x1, y1], fill=color, outline="#11111b", width=1)
        draw.text((x0 + bar_w // 4, base_y + 8), str(val), fill="#cdd6f4", font=font_num)

    return img


def generate_sorting_gif(arr, algo_type):
    arr = arr.copy()
    n = len(arr)
    frames = []
    comparisons = 0
    swaps = 0
    sorted_idx = set()

    algo_names = {
        "bubble": "Bubble Sort (Көбүкчө ыкмасы) | O(n²)",
        "selection": "Selection Sort (Тандоо ыкмасы) | O(n²)",
        "insertion": "Insertion Sort (Кыстаруу ыкмасы) | O(n²)",
    }
    title = algo_names.get(algo_type, "Sorting")

    frames.append(draw_sort_frame(arr, title, "Баштапкы абал"))

    if algo_type == "bubble":
        for i in range(n):
            swapped = False
            for j in range(0, n - i - 1):
                comparisons += 1
                frames.append(
                    draw_sort_frame(
                        arr, title,
                        f"Салыштыруу: {comparisons} | Алмаштыруу: {swaps}",
                        j, j + 1, sorted_idx
                    )
                )
                if arr[j] > arr[j + 1]:
                    arr[j], arr[j + 1] = arr[j + 1], arr[j]
                    swaps += 1
                    swapped = True
                    frames.append(
                        draw_sort_frame(
                            arr, title,
                            f"Алмаштырылды! Салыштыруу: {comparisons} | Алмаштыруу: {swaps}",
                            j, j + 1, sorted_idx
                        )
                    )
            sorted_idx.add(n - i - 1)
            if not swapped:
                sorted_idx.update(range(n))
                break

    elif algo_type == "selection":
        for i in range(n):
            min_idx = i
            for j in range(i + 1, n):
                comparisons += 1
                frames.append(
                    draw_sort_frame(
                        arr, title,
                        f"Эң кичине изделүүдө... Салыштыруу: {comparisons} | Алмаштыруу: {swaps}",
                        min_idx, j, sorted_idx
                    )
                )
                if arr[j] < arr[min_idx]:
                    min_idx = j
            if min_idx != i:
                arr[i], arr[min_idx] = arr[min_idx], arr[i]
                swaps += 1
            sorted_idx.add(i)
            frames.append(
                draw_sort_frame(
                    arr, title,
                    f"Салыштыруу: {comparisons} | Алмаштыруу: {swaps}",
                    i, min_idx, sorted_idx
                )
            )

    elif algo_type == "insertion":
        sorted_idx.add(0)
        for i in range(1, n):
            key = arr[i]
            j = i - 1
            while j >= 0:
                comparisons += 1
                frames.append(
                    draw_sort_frame(
                        arr, title,
                        f"Салыштыруу: {comparisons} | Жылдыруу: {swaps}",
                        j, j + 1, sorted_idx
                    )
                )
                if arr[j] > key:
                    arr[j + 1] = arr[j]
                    swaps += 1
                    j -= 1
                else:
                    break
            arr[j + 1] = key
            sorted_idx.add(i)

    final_frame = draw_sort_frame(
        arr, title,
        f"ДАЯР! Жалпы салыштыруу: {comparisons} | Алмаштыруу: {swaps}",
        sorted_indices=set(range(n))
    )
    for _ in range(6):
        frames.append(final_frame)

    bio = io.BytesIO()
    frames[0].save(
        bio, format="GIF", save_all=True,
        append_images=frames[1:], duration=220, loop=0
    )
    bio.seek(0)
    bio.name = "sorting_visualization.gif"
    return bio, comparisons, swaps


# ==========================================
# 3. СТЕГАНОГРАФИЯ (LSB АЛГОРИТМИ)
# ==========================================
def hide_text_in_image(img_bytes: bytes, secret_text: str) -> io.BytesIO:
    img = Image.open(io.BytesIO(img_bytes)).convert("RGB")
    data = secret_text.encode("utf-8")
    payload = len(data).to_bytes(4, "big") + data
    bits = "".join(f"{byte:08b}" for byte in payload)

    pixels = list(img.getdata())
    if len(bits) > len(pixels) * 3:
        raise ValueError("Сүрөт өтө кичинекей! Мынча текст батпайт.")

    total_bits = len(bits)
    needed_pixels = (total_bits + 2) // 3
    bit_idx = 0

    for i in range(needed_pixels):
        r, g, b = pixels[i]
        if bit_idx < total_bits:
            r = (r & ~1) | int(bits[bit_idx])
            bit_idx += 1
        if bit_idx < total_bits:
            g = (g & ~1) | int(bits[bit_idx])
            bit_idx += 1
        if bit_idx < total_bits:
            b = (b & ~1) | int(bits[bit_idx])
            bit_idx += 1
        pixels[i] = (r, g, b)

    out_img = Image.new("RGB", img.size)
    out_img.putdata(pixels)

    output = io.BytesIO()
    out_img.save(output, format="PNG")
    output.seek(0)
    output.name = "secret_image.png"
    return output


def extract_text_from_image(img_bytes: bytes) -> str:
    img = Image.open(io.BytesIO(img_bytes)).convert("RGB")
    pixels = list(img.getdata())
    if len(pixels) < 12:
        raise ValueError("Сүрөт өтө кичинекей.")

    header_bits = []
    for i in range(11):
        r, g, b = pixels[i]
        header_bits.extend([r & 1, g & 1, b & 1])

    msg_len = int("".join(str(b) for b in header_bits[:32]), 2)
    max_bytes = (len(pixels) * 3 - 32) // 8

    if msg_len == 0 or msg_len > max_bytes:
        raise ValueError("Бул сүрөттөн жашыруун текст табылган жок.")

    total_bits_needed = 32 + msg_len * 8
    needed_pixels = (total_bits_needed + 2) // 3

    all_bits = []
    for i in range(needed_pixels):
        r, g, b = pixels[i]
        all_bits.extend([r & 1, g & 1, b & 1])

    msg_bits = "".join(str(b) for b in all_bits[32:total_bits_needed])
    msg_bytes = bytes(int(msg_bits[i:i + 8], 2) for i in range(0, len(msg_bits), 8))
    return msg_bytes.decode("utf-8")


# ==========================================
# 4. ЧЫНДЫК ТАБЛИЦАСЫ, САН СИСТЕМАСЫ ЖАНА QR-КОД
# ==========================================
def build_truth_table(expr: str) -> str:
    cleaned = re.sub(r"\b(and|or|not)\b", " ", expr)
    if re.search(r"[A-Z]{2,}", cleaned) or not re.fullmatch(r"[A-Z\s\(\)\^]+", cleaned):
        raise ValueError(
            "Туура эмес формат!\nЧоң тамгаларды (A, B, C...) жана and, or, not, ^ операторлорун гана колдонуңуз.\n"
            "Мисалы: A and (B or not C)"
        )

    vars_list = sorted(set(re.findall(r"\b[A-Z]\b", expr)))
    if not vars_list:
        raise ValueError("Кеминде бир өзгөрмө жазыңыз (мисалы: A and B).")
    if len(vars_list) > 4:
        raise ValueError("Өзгөрмөлөрдүн саны 4төн ашпашы керек (A, B, C, D).")

    header = " | ".join(vars_list) + " | Жыйынтык"
    sep = "-" * len(header)
    rows = [header, sep]

    for combo in itertools.product([0, 1], repeat=len(vars_list)):
        env = {var: bool(val) for var, val in zip(vars_list, combo)}
        res = int(bool(eval(expr, {"__builtins__": {}}, env)))
        row_str = " | ".join(str(v) for v in combo) + f" |    {res}"
        rows.append(row_str)

    return "\n".join(rows)


def step_by_step_convert(num: int) -> str:
    if num == 0:
        return "0 саны бардык системаларда 0 болот."

    bin_steps = []
    temp = num
    while temp > 0:
        bin_steps.append(f"{temp} ÷ 2 = {temp // 2}  (калдык: {temp % 2})")
        temp //= 2

    hex_chars = "0123456789ABCDEF"
    hex_steps = []
    temp = num
    while temp > 0:
        rem = temp % 16
        rem_str = f"{rem} ({hex_chars[rem]})" if rem >= 10 else str(rem)
        hex_steps.append(f"{temp} ÷ 16 = {temp // 16}  (калдык: {rem_str})")
        temp //= 16

    return (
        f"🔢 <b>Сан: {num}</b>\n\n"
        f"📌 <b>2-лик (Binary):</b> <code>{bin(num)[2:]}</code>\n"
        f"📌 <b>8-дик (Octal):</b> <code>{oct(num)[2:]}</code>\n"
        f"📌 <b>16-лык (Hex):</b> <code>{hex(num)[2:].upper()}</code>\n\n"
        f"📝 <b>Экиликке өткөрүү кадамдары (төмөндөн жогору окулат):</b>\n"
        f"<pre>{chr(10).join(bin_steps)}</pre>\n\n"
        f"📝 <b>16-лыкка өткөрүү кадамдары:</b>\n"
        f"<pre>{chr(10).join(hex_steps)}</pre>"
    )


def create_qr_image(data: str) -> io.BytesIO:
    # ERROR_CORRECT_H -> 30% га чейин чийилсе же бузулса да окуй алат (Рид-Соломон коду)
    qr = qrcode.QRCode(
        version=None,
        error_correction=qrcode.constants.ERROR_CORRECT_H,
        box_size=12,
        border=4,
    )
    qr.add_data(data)
    qr.make(fit=True)

    img = qr.make_image(fill_color="#1e1e2e", back_color="#ffffff").convert("RGB")
    bio = io.BytesIO()
    img.save(bio, format="PNG")
    bio.seek(0)
    bio.name = "qrcode.png"
    return bio


def escape_wifi(text: str) -> str:
    return re.sub(r'([\\;,:"])', r'\\\1', text)


# ==========================================
# 5. ТЕЛЕГРАМ БӨЛҮГҮ (МЕНЮ ЖАНА БУЙРУКТАР)
# ==========================================
def main_menu():
    markup = types.ReplyKeyboardMarkup(resize_keyboard=True, row_width=2)
    markup.add(
        types.KeyboardButton("📊 Сорттоо GIF"),
        types.KeyboardButton("📱 QR-код жасоо"),
        types.KeyboardButton("🕵️ Сүрөткө текст катуу"),
        types.KeyboardButton("🔓 Сүрөттөн текст окуу"),
        types.KeyboardButton("🧮 Чындык таблицасы"),
        types.KeyboardButton("🔢 Сан системасы")
    )
    return markup


@bot.message_handler(commands=["start", "help"])
def send_welcome(message):
    text = (
        "👋 Салам! Мен <b>CS-Lab (Информатика Лабораториясы)</b> ботумун.\n\n"
        "Төмөнкү бөлүмдөрдүн бирин тандаңыз:\n"
        "• 📊 <b>Сорттоо GIF</b> — алгоритмдердин иштешин анимация кылып көрсөтөт.\n"
        "• 📱 <b>QR-код жасоо</b> — текст, шилтеме же Wi-Fi үчүн QR-код жасайт.\n"
        "• 🕵️ <b>Сүрөткө текст катуу</b> — LSB стеганографиясы менен сүрөткө жашыруун маалымат катат.\n"
        "• 🔓 <b>Сүрөттөн текст окуу</b> — жашырылган текстти сууруп чыгат.\n"
        "• 🧮 <b>Чындык таблицасы</b> — логикалык туюнтманын таблицасын түзөт.\n"
        "• 🔢 <b>Сан системасы</b> — 2, 8, 16-лык системаларга кадамдап которот."
    )
    bot.send_message(message.chat.id, text, parse_mode="HTML", reply_markup=main_menu())


# --- СОРТТОО ---
@bot.message_handler(func=lambda m: m.text == "📊 Сорттоо GIF")
def ask_sort_numbers(message):
    msg = bot.send_message(
        message.chat.id,
        "Боштук аркылуу сандарды жазыңыз (эң көп 15 сан).\n"
        "Мисалы: <code>45 12 88 5 33 19</code>\n\n"
        "Же жөн эле <b>random</b> деп жазыңыз, өзүм туш келди сан берем.",
        parse_mode="HTML"
    )
    bot.register_next_step_handler(msg, process_sort_numbers)


def process_sort_numbers(message):
    if message.text in MENU_BUTTONS:
        return bot.process_new_messages([message])

    try:
        if message.text.strip().lower() == "random":
            arr = [random.randint(5, 99) for _ in range(10)]
        else:
            arr = [int(x) for x in message.text.strip().split()]
            if not (2 <= len(arr) <= 15):
                raise ValueError()
    except Exception:
        bot.send_message(message.chat.id, "❌ Туура эмес! Мисалы: <code>10 5 8 2</code> деп жазыңыз.", parse_mode="HTML")
        return

    user_arrays[message.chat.id] = arr
    inline = types.InlineKeyboardMarkup(row_width=1)
    inline.add(
        types.InlineKeyboardButton("🫧 Bubble Sort (Көбүкчө)", callback_data="sort_bubble"),
        types.InlineKeyboardButton("🎯 Selection Sort (Тандоо)", callback_data="sort_selection"),
        types.InlineKeyboardButton("📥 Insertion Sort (Кыстаруу)", callback_data="sort_insertion"),
    )
    bot.send_message(
        message.chat.id,
        f"Массив кабыл алынды: <code>{arr}</code>\nАлгоритмди тандаңыз:",
        parse_mode="HTML",
        reply_markup=inline
    )


@bot.callback_query_handler(func=lambda call: call.data.startswith("sort_"))
def run_sort_gif(call):
    arr = user_arrays.get(call.message.chat.id)
    if not arr:
        bot.answer_callback_query(call.id, "Эски маалымат өчүп калды, кайра баштаңыз.")
        return

    algo = call.data.split("_")[1]
    bot.answer_callback_query(call.id, "Анимация жасалууда...")
    wait_msg = bot.send_message(call.message.chat.id, "⏳ Кадрлар чийилип, GIF жасалууда...")

    gif_bio, comps, swaps = generate_sorting_gif(arr, algo)
    bot.delete_message(call.message.chat.id, wait_msg.message_id)
    bot.send_animation(
        call.message.chat.id,
        animation=gif_bio,
        caption=f"✅ Иреттөө аяктады!\n📊 Салыштыруу: {comps} | Алмаштыруу: {swaps}"
    )


# --- QR-КОД ЖАСОО ---
@bot.message_handler(func=lambda m: m.text == "📱 QR-код жасоо")
def ask_qr_type(message):
    inline = types.InlineKeyboardMarkup(row_width=1)
    inline.add(
        types.InlineKeyboardButton("🔗 Текст же шилтеме (URL)", callback_data="qr_text"),
        types.InlineKeyboardButton("📶 Wi-Fi үчүн QR-код", callback_data="qr_wifi"),
    )
    bot.send_message(
        message.chat.id,
        "Кандай QR-код жасайбыз?",
        reply_markup=inline
    )


@bot.callback_query_handler(func=lambda call: call.data.startswith("qr_"))
def handle_qr_choice(call):
    bot.answer_callback_query(call.id)
    if call.data == "qr_text":
        msg = bot.send_message(
            call.message.chat.id,
            "QR-кодго айландыруучу <b>текстти же шилтемени</b> жазыңыз:",
            parse_mode="HTML"
        )
        bot.register_next_step_handler(msg, process_qr_text)
    elif call.data == "qr_wifi":
        msg = bot.send_message(
            call.message.chat.id,
            "1-кадам: <b>Wi-Fi түйүнүнүн атын (SSID)</b> жазыңыз:",
            parse_mode="HTML"
        )
        bot.register_next_step_handler(msg, process_qr_wifi_ssid)


def process_qr_text(message):
    if message.text in MENU_BUTTONS:
        return bot.process_new_messages([message])
    if not message.text:
        bot.send_message(message.chat.id, "❌ Текст жазыңыз.")
        return

    qr_bio = create_qr_image(message.text.strip())
    bot.send_photo(
        message.chat.id,
        photo=qr_bio,
        caption=(
            "✅ <b>QR-код даяр!</b>\n"
            "🛡️ Коргоо деңгээли: <code>HIGH (30% Рид-Соломон коррекциясы)</code>"
        ),
        parse_mode="HTML"
    )


def process_qr_wifi_ssid(message):
    if message.text in MENU_BUTTONS:
        return bot.process_new_messages([message])
    if not message.text:
        bot.send_message(message.chat.id, "❌ Wi-Fi атын жазыңыз.")
        return

    wifi_temp[message.chat.id] = message.text.strip()
    msg = bot.send_message(
        message.chat.id,
        "2-кадам: Эми <b>Wi-Fi паролун</b> жазыңыз:",
        parse_mode="HTML"
    )
    bot.register_next_step_handler(msg, process_qr_wifi_pass)


def process_qr_wifi_pass(message):
    if message.text in MENU_BUTTONS:
        return bot.process_new_messages([message])
    ssid = wifi_temp.pop(message.chat.id, None)
    if not ssid or not message.text:
        return

    password = message.text.strip()
    wifi_payload = f"WIFI:T:WPA;S:{escape_wifi(ssid)};P:{escape_wifi(password)};;"
    qr_bio = create_qr_image(wifi_payload)

    bot.send_photo(
        message.chat.id,
        photo=qr_bio,
        caption=(
            f"📶 <b>Wi-Fi QR-код даяр!</b>\n"
            f"Түйүн: <code>{html.escape(ssid)}</code>\n"
            f"Камера менен сканерлесеңиз, автоматтык түрдө туташат."
        ),
        parse_mode="HTML"
    )


# --- СТЕГАНОГРАФИЯ: КАТУУ ---
@bot.message_handler(func=lambda m: m.text == "🕵️ Сүрөткө текст катуу")
def ask_secret_text(message):
    msg = bot.send_message(
        message.chat.id,
        "1-кадам: Сүрөттүн ичине ката турган <b>жашыруун текстти</b> жазыңыз:",
        parse_mode="HTML"
    )
    bot.register_next_step_handler(msg, get_secret_text)


def get_secret_text(message):
    if message.text in MENU_BUTTONS:
        return bot.process_new_messages([message])
    if not message.text:
        bot.send_message(message.chat.id, "❌ Текст жөнөтүңүз.")
        return

    stego_wait_text[message.chat.id] = message.text
    msg = bot.send_message(
        message.chat.id,
        "2-кадам: Эми каалаган <b>сүрөттү</b> жөнөтүңүз:",
        parse_mode="HTML"
    )
    bot.register_next_step_handler(msg, process_hide_photo)


def process_hide_photo(message):
    if message.text in MENU_BUTTONS:
        return bot.process_new_messages([message])

    secret = stego_wait_text.pop(message.chat.id, None)
    if not secret:
        return

    try:
        if message.photo:
            file_id = message.photo[-1].file_id
        elif message.document and message.document.mime_type.startswith("image/"):
            file_id = message.document.file_id
        else:
            bot.send_message(message.chat.id, "❌ Сураныч, сүрөт жөнөтүңүз!")
            return

        file_info = bot.get_file(file_id)
        downloaded = bot.download_file(file_info.file_path)
        result_png = hide_text_in_image(downloaded, secret)

        bot.send_document(
            message.chat.id,
            document=result_png,
            caption=(
                "🔐 <b>Текст пикселдердин LSB биттерине ийгиликтүү катылды!</b>\n\n"
                "⚠️ <i>Эскертүү:</i> Telegram сүрөттү кысып (JPEG) жибергенде биттер бузулбашы үчүн "
                "бул сүрөт сизге PNG <b>файл (документ)</b> түрүндө берилди. "
                "Текстти окутуу үчүн да файл түрүндө кайра жөнөтүңүз."
            ),
            parse_mode="HTML"
        )
    except Exception as e:
        bot.send_message(message.chat.id, f"❌ Ката кетти: {e}")


# --- СТЕГАНОГРАФИЯ: ОКУУ ---
@bot.message_handler(func=lambda m: m.text == "🔓 Сүрөттөн текст окуу")
def ask_stego_file(message):
    msg = bot.send_message(
        message.chat.id,
        "Жашыруун текст катылган PNG сүрөттү <b>Файл (Document)</b> түрүндө жөнөтүңүз:",
        parse_mode="HTML"
    )
    bot.register_next_step_handler(msg, process_extract_photo)


def process_extract_photo(message):
    if message.text in MENU_BUTTONS:
        return bot.process_new_messages([message])

    if message.photo:
        bot.send_message(
            message.chat.id,
            "⚠️ Сиз сүрөттү кадимки фото кылып жөнөттүңүз. Telegram фотолорду JPEG форматында кысып салат, "
            "андыктан пикселдеги LSB биттер жоголот.\nСураныч, <b>Файл (Документ)</b> түрүндө жөнөтүңүз!",
            parse_mode="HTML"
        )
        return

    if not message.document:
        bot.send_message(message.chat.id, "❌ PNG файл жөнөтүңүз.")
        return

    try:
        file_info = bot.get_file(message.document.file_id)
        downloaded = bot.download_file(file_info.file_path)
        hidden_text = extract_text_from_image(downloaded)
        bot.send_message(
            message.chat.id,
            f"🔓 <b>Табылган жашыруун текст:</b>\n\n<code>{html.escape(hidden_text)}</code>",
            parse_mode="HTML"
        )
    except Exception as e:
        bot.send_message(message.chat.id, f"❌ Окууга мүмкүн болбоду: {e}")


# --- ЧЫНДЫК ТАБЛИЦАСЫ ---
@bot.message_handler(func=lambda m: m.text == "🧮 Чындык таблицасы")
def ask_logic_expr(message):
    msg = bot.send_message(
        message.chat.id,
        "Логикалык туюнтманы жазыңыз (чоң тамгалар A, B, C, D жана <code>and, or, not, ^</code>).\n"
        "Мисалы: <code>A and (B or not C)</code>",
        parse_mode="HTML"
    )
    bot.register_next_step_handler(msg, process_logic_expr)


def process_logic_expr(message):
    if message.text in MENU_BUTTONS:
        return bot.process_new_messages([message])
    try:
        table = build_truth_table(message.text.strip())
        bot.send_message(
            message.chat.id,
            f"🧮 <b>Туюнтма:</b> <code>{html.escape(message.text)}</code>\n\n<pre>{html.escape(table)}</pre>",
            parse_mode="HTML"
        )
    except Exception as e:
        bot.send_message(message.chat.id, f"❌ {e}")


# --- САН СИСТЕМАСЫ ---
@bot.message_handler(func=lambda m: m.text == "🔢 Сан системасы")
def ask_number_base(message):
    msg = bot.send_message(
        message.chat.id,
        "Ондук системадагы оң бүтүн сан жазыңыз (мисалы: <code>42</code>):",
        parse_mode="HTML"
    )
    bot.register_next_step_handler(msg, process_number_base)


def process_number_base(message):
    if message.text in MENU_BUTTONS:
        return bot.process_new_messages([message])
    try:
        num = int(message.text.strip())
        if num < 0 or num > 10**9:
            raise ValueError()
        res = step_by_step_convert(num)
        bot.send_message(message.chat.id, res, parse_mode="HTML")
    except Exception:
        bot.send_message(message.chat.id, "❌ 0дөн чоң бүтүн сан жазыңыз (мисалы: 42).")


print("CS-Lab бот иштеп баштады...")
class HealthHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"CS-Lab Bot is running!")

    def do_HEAD(self):
        self.send_response(200)
        self.end_headers()

def run_web_server():
    port = int(os.environ.get("PORT", 10000))
    HTTPServer(("0.0.0.0", port), HealthHandler).serve_forever()

threading.Thread(target=run_web_server, daemon=True).start()
bot.infinity_polling()
