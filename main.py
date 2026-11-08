TOKEN = "9058026090:AAFN5A9AICNkJgzogpu3BVILh1ttANbpoSQ"
AUTHORIZED_USERS_IDS = [7908626131]
import asyncio
import sqlite3
from aiogram import Bot, Dispatcher, F, types
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    KeyboardButton,
    ReplyKeyboardMarkup,
)

# === 1. TOKENINGIZNI VA ASOSIY ADMIN ID RAQAMINGIZNI YOZING ===
TOKEN = "9058026090:AAFN5A9AICNkJgzogpu3BVILh1ttANbpoSQ"
AUTHORIZED_USERS_IDS = [7908626131]  # O'z Telegram ID raqamingizni yozing

bot = Bot(token=TOKEN)
dp = Dispatcher()


# Bazani yaratish
def init_db():
  conn = sqlite3.connect("edu_center.db")
  cursor = conn.cursor()
  cursor.execute(
      """
        CREATE TABLE IF NOT EXISTS groups (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT,
            chat_id INTEGER UNIQUE
        )
    """
  )
  cursor.execute(
      """
        CREATE TABLE IF NOT EXISTS students (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            full_name TEXT,
            group_id INTEGER,
            debt INTEGER DEFAULT 0,
            FOREIGN KEY (group_id) REFERENCES groups(id) ON DELETE CASCADE
        )
    """
  )
  cursor.execute(
      """
        CREATE TABLE IF NOT EXISTS teachers (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE
        )
    """
  )
  conn.commit()
  conn.close()


init_db()


# Foydalanuvchi ruxsatini tekshirish
def is_authorized(user_id: int, username: str) -> bool:
  if user_id in AUTHORIZED_USERS_IDS:
    return True
  if username:
    conn = sqlite3.connect("edu_center.db")
    cursor = conn.cursor()
    clean_username = username.lstrip("@").lower()
    cursor.execute("SELECT id FROM teachers WHERE LOWER(username) = ?", (clean_username,))
    result = cursor.fetchone()
    conn.close()
    if result:
      return True
  return False


def get_main_menu():
  return ReplyKeyboardMarkup(
      keyboard=[
          [KeyboardButton(text="👥 Guruhlar"), KeyboardButton(text="➕ Guruh qo'shish")],
          [KeyboardButton(text="❌ Guruhni o'chirish")],
          [KeyboardButton(text="👤 O'quvchi qo'shish"), KeyboardButton(text="⚠️ Jarima yozish")],
          [KeyboardButton(text="🧹 Qarzni kamaytirish"), KeyboardButton(text="📢 Ogohlantirish yuborish")],
          [KeyboardButton(text="👨‍🏫 Ustozlar boshqaruvi")],
      ],
      resize_keyboard=True,
      input_field_placeholder="Kerakli amalni tanlang...",
  )


class GroupState(StatesGroup):
  name = State()
  chat_id = State()


class StudentState(StatesGroup):
  name = State()


class TeacherState(StatesGroup):
  username = State()


@dp.message(Command("start"))
async def cmd_start(message: types.Message):
  if message.chat.type in ["group", "supergroup"]:
    await message.answer(
        "Salom! Bot guruhda ishlamoqda. Guruhni ulash uchun /guruhni_ulash buyrug'ini yuboring."
    )
    return

  if is_authorized(message.from_user.id, message.from_user.username):
    await message.answer(
        "Assalomu alaykum! O'quv markazi boshqaruv paneliga xush kelibsiz.",
        reply_markup=get_main_menu(),
    )
  else:
    await message.answer("⛔ Kechirasiz, sizda bu botdan foydalanish huquqi yo'q.")


# --- TELEGRAM GURUHNING O'ZIDAN AVTOMATIK ULASH ---
@dp.message(Command("guruhni_ulash"))
async def connect_group_automatically(message: types.Message):
  if message.chat.type in ["group", "supergroup"]:
    chat_id = message.chat.id
    group_name = message.chat.title

    conn = sqlite3.connect("edu_center.db")
    cursor = conn.cursor()
    try:
      cursor.execute(
          """
                INSERT INTO groups (name, chat_id) VALUES (?, ?)
                ON CONFLICT(chat_id) DO UPDATE SET name=excluded.name
            """,
          (group_name, chat_id),
      )
      conn.commit()
      await message.answer(
          f"✅ **{group_name}** guruhi botga muvaffaqiyatli ulandi!\n"
          f"Endi asosiy botingiz orqali ushbu guruhga ogohlantirishingiz mumkin."
      )
    except Exception as e:
      await message.answer(f"❌ Xatolik yuz berdi: {e}")
    finally:
      conn.close()
  else:
    await message.answer("❌ Bu buyruqni faqat o'quvchilar turgan **Telegram guruhining o'zida** yozishingiz kerak!")


# --- USTOZLAR BOSHQARUVI (USERNAME ORQALI QO'SHISH VA O'CHIRISH) ---
@dp.message(F.text == "👨‍🏫 Ustozlar boshqaruvi")
async def teachers_menu(message: types.Message):
  if not is_authorized(message.from_user.id, message.from_user.username):
    return

  conn = sqlite3.connect("edu_center.db")
  cursor = conn.cursor()
  cursor.execute("SELECT id, username FROM teachers")
  teachers = cursor.fetchall()
  conn.close()

  text = "👨‍🏫 **Ruxsat berilgan ustozlar ro'yxati:**\n\n"
  if not teachers:
    text += "Hozircha qo'shimcha ustozlar yo'q.\n\n"
  else:
    for t_id, t_uname in teachers:
      text += f"▪️ @{t_uname}\n"

  kb = InlineKeyboardMarkup(
      inline_keyboard=[
          [InlineKeyboardButton(text="➕ Ustoz qo'shish", callback_data="add_teacher")],
          [InlineKeyboardButton(text="❌ Ustozni o'chirish", callback_data="del_teacher_list")],
      ]
  )
  await message.answer(text, reply_markup=kb)


@dp.callback_query(F.data == "add_teacher")
async def add_teacher_start(call: types.CallbackQuery, state: FSMContext):
  await state.set_state(TeacherState.username)
  await call.message.edit_text("Yangi ustozning Telegram yuserneymini kiriting (Masalan: `ustoz_ism` yoki `@ustoz_ism`):")
  await call.answer()


@dp.message(TeacherState.username)
async def add_teacher_save(message: types.Message, state: FSMContext):
  raw_username = message.text.strip().lstrip("@").lower()
  if not raw_username:
    await message.answer("❌ Noto'g'ri yuserneym kiritildi. Qaytadan kiriting:")
    return

  try:
    conn = sqlite3.connect("edu_center.db")
    cursor = conn.cursor()
    cursor.execute("INSERT INTO teachers (username) VALUES (?)", (raw_username,))
    conn.commit()
    conn.close()
    await state.clear()
    await message.answer(f"✅ @{raw_username} muvaffaqiyatli ustozlar ro'yxatiga qo'shildi!", reply_markup=get_main_menu())
  except sqlite3.IntegrityError:
    await state.clear()
    await message.answer(f"⚠️ Bu yuserneym (@{raw_username}) allaqachon ro'yxatda bor!", reply_markup=get_main_menu())


@dp.callback_query(F.data == "del_teacher_list")
async def del_teacher_list(call: types.CallbackQuery):
  conn = sqlite3.connect("edu_center.db")
  cursor = conn.cursor()
  cursor.execute("SELECT id, username FROM teachers")
  teachers = cursor.fetchall()
  conn.close()

  if not teachers:
    await call.answer("⚠️ O'chirish uchun ustozlar mavjud emas!", show_alert=True)
    return

  # Username larni ko'rsatib, tanlab o'chirish tugmalari
  kb = InlineKeyboardMarkup(
      inline_keyboard=[
          [InlineKeyboardButton(text=f"❌ O'chirish: @{t_uname}", callback_data=f"del_tch_{t_id}")] for t_id, t_uname in teachers
      ]
  )
  kb.inline_keyboard.append([InlineKeyboardButton(text="🔙 Orqaga", callback_data="back_to_teachers")])
  await call.message.edit_text("🗑 O'chirmoqchi bo'lgan ustozni tanlang:", reply_markup=kb)
  await call.answer()


@dp.callback_query(F.data.startswith("del_tch_"))
async def delete_teacher(call: types.CallbackQuery):
  t_id = int(call.data.split("_")[2])
  conn = sqlite3.connect("edu_center.db")
  cursor = conn.cursor()
  cursor.execute("DELETE FROM teachers WHERE id = ?", (t_id,))
  conn.commit()
  conn.close()

  await call.message.edit_text("✅ Ustoz bazadan va yuserneymlar ro'yxatidan muvaffaqiyatli o'chirildi!")
  await call.answer("O'chirildi!")


@dp.callback_query(F.data == "back_to_teachers")
async def back_to_teachers(call: types.CallbackQuery):
  conn = sqlite3.connect("edu_center.db")
  cursor = conn.cursor()
  cursor.execute("SELECT id, username FROM teachers")
  teachers = cursor.fetchall()
  conn.close()

  text = "👨‍🏫 **Ruxsat berilgan ustozlar ro'yxati:**\n\n"
  if not teachers:
    text += "Hozircha qo'shimcha ustozlar yo'q.\n\n"
  else:
    for t_id, t_uname in teachers:
      text += f"▪️ @{t_uname}\n"

  kb = InlineKeyboardMarkup(
      inline_keyboard=[
          [InlineKeyboardButton(text="➕ Ustoz qo'shish", callback_data="add_teacher")],
          [InlineKeyboardButton(text="❌ Ustozni o'chirish", callback_data="del_teacher_list")],
      ]
  )
  await call.message.edit_text(text, reply_markup=kb)
  await call.answer()


# --- GURUHLARNI O'CHIRISH ---
@dp.message(F.text == "❌ Guruhni o'chirish")
async def delete_group_menu(message: types.Message):
  if not is_authorized(message.from_user.id, message.from_user.username):
    return

  conn = sqlite3.connect("edu_center.db")
  cursor = conn.cursor()
  cursor.execute("SELECT id, name FROM groups")
  groups = cursor.fetchall()
  conn.close()

  if not groups:
    await message.answer("⚠️ Hozircha o'chirish uchun guruhlar mavjud emas.")
    return

  kb = InlineKeyboardMarkup(
      inline_keyboard=[
          [InlineKeyboardButton(text=f"❌ O'chirish: {g_name}", callback_data=f"del_grp_{g_id}")] for g_id, g_name in groups
      ]
  )
  await message.answer("🗑 O'chirmoqchi bo'lgan guruhni tanlang (Diqqat: Guruh ichidagi barcha o'quvchilar ham o'chib ketadi):", reply_markup=kb)


@dp.callback_query(F.data.startswith("del_grp_"))
async def delete_group_action(call: types.CallbackQuery):
  g_id = int(call.data.split("_")[2])

  conn = sqlite3.connect("edu_center.db")
  cursor = conn.cursor()
  cursor.execute("DELETE FROM groups WHERE id = ?", (g_id,))
  conn.commit()
  conn.close()

  await call.message.edit_text("✅ Guruh va uning o'quvchilari bazadan muvaffaqiyatli o'chirildi!")
  await call.answer("Guruh o'chirildi!")


# --- GURUHLAR VA O'QUVCHILARNI BOSHQARISH / O'CHIRISH ---
@dp.message(F.text == "👥 Guruhlar")
async def show_groups(message: types.Message):
  if not is_authorized(message.from_user.id, message.from_user.username):
    return
  conn = sqlite3.connect("edu_center.db")
  cursor = conn.cursor()
  cursor.execute("SELECT id, name FROM groups")
  groups = cursor.fetchall()
  conn.close()

  if not groups:
    await message.answer("📁 Hozircha guruhlar mavjud emas.\n(Guruhni ulash uchun o'sha guruhga botni qo'shib /guruhni_ulash deb yozing)")
    return

  kb = InlineKeyboardMarkup(
      inline_keyboard=[[InlineKeyboardButton(text=g_name, callback_data=f"grp_detail_{g_id}")] for g_id, g_name in groups]
  )
  await message.answer("📁 Guruhni tanlang (o'quvchilarni ko'rish va o'chirish uchun):", reply_markup=kb)


@dp.callback_query(F.data.startswith("grp_detail_"))
async def group_detail_selected(call: types.CallbackQuery):
  g_id = int(call.data.split("_")[2])
  conn = sqlite3.connect("edu_center.db")
  cursor = conn.cursor()
  cursor.execute("SELECT name FROM groups WHERE id = ?", (g_id,))
  group = cursor.fetchone()

  cursor.execute("SELECT id, full_name, debt FROM students WHERE group_id = ?", (g_id,))
  students = cursor.fetchall()
  conn.close()

  if not group:
    await call.message.edit_text("⚠️ Guruh topilmadi.")
    await call.answer()
    return

  g_name = group[0]
  text = f"📁 **{g_name}** guruhidagi o'quvchilar:\n\n"

  kb_buttons = []
  if not students:
    text += "Hozircha bu guruhda o'quvchilar yo'q."
  else:
    for s_id, s_name, s_debt in students:
      text += f"▪️ {s_name} — **{s_debt:,} so'm**\n"
      kb_buttons.append([InlineKeyboardButton(text=f"❌ O'chirish: {s_name}", callback_data=f"del_stu_{s_id}_{g_id}")])

  kb_buttons.append([InlineKeyboardButton(text="🔙 Guruhlarga qaytish", callback_data="back_to_groups")])
  kb = InlineKeyboardMarkup(inline_keyboard=kb_buttons)

  await call.message.edit_text(text, reply_markup=kb)
  await call.answer()


@dp.callback_query(F.data.startswith("del_stu_"))
async def delete_student(call: types.CallbackQuery):
  parts = call.data.split("_")
  s_id = int(parts[2])
  g_id = int(parts[3])

  conn = sqlite3.connect("edu_center.db")
  cursor = conn.cursor()
  cursor.execute("DELETE FROM students WHERE id = ?", (s_id,))
  conn.commit()

  cursor.execute("SELECT name FROM groups WHERE id = ?", (g_id,))
  group = cursor.fetchone()
  cursor.execute("SELECT id, full_name, debt FROM students WHERE group_id = ?", (g_id,))
  students = cursor.fetchall()
  conn.close()

  g_name = group[0] if group else "Guruh"
  text = f"📁 **{g_name}** guruhidagi o'quvchilar:\n\n"

  kb_buttons = []
  if not students:
    text += "Hozircha bu guruhda o'quvchilar yo'q."
  else:
    for s_id, s_name, s_debt in students:
      text += f"▪️ {s_name} — **{s_debt:,} so'm**\n"
      kb_buttons.append([InlineKeyboardButton(text=f"❌ O'chirish: {s_name}", callback_data=f"del_stu_{s_id}_{g_id}")])

  kb_buttons.append([InlineKeyboardButton(text="🔙 Guruhlarga qaytish", callback_data="back_to_groups")])
  kb = InlineKeyboardMarkup(inline_keyboard=kb_buttons)

  await call.message.edit_text(text, reply_markup=kb)
  await call.answer("✅ O'quvchi bazadan o'chirildi!")


@dp.callback_query(F.data == "back_to_groups")
async def back_to_groups(call: types.CallbackQuery):
  conn = sqlite3.connect("edu_center.db")
  cursor = conn.cursor()
  cursor.execute("SELECT id, name FROM groups")
  groups = cursor.fetchall()
  conn.close()

  if not groups:
    await call.message.edit_text("📁 Hozircha guruhlar mavjud emas.")
    await call.answer()
    return

  kb = InlineKeyboardMarkup(
      inline_keyboard=[[InlineKeyboardButton(text=g_name, callback_data=f"grp_detail_{g_id}")] for g_id, g_name in groups]
  )
  await call.message.edit_text("📁 Guruhni tanlang:", reply_markup=kb)
  await call.answer()


# --- GURUH QO'SHISH ---
@dp.message(F.text == "➕ Guruh qo'shish")
async def add_group_start(message: types.Message, state: FSMContext):
  if not is_authorized(message.from_user.id, message.from_user.username):
    return
  await state.set_state(GroupState.name)
  await message.answer(
      "Yangi guruh nomini kiriting (Yoki oddiygina o'sha Telegram guruhiga botni qo'shib **/guruhni_ulash** deb yozishingiz ham mumkin):\n\nGuruh nomini yuboring:"
  )


@dp.message(GroupState.name)
async def add_group_name(message: types.Message, state: FSMContext):
  await state.update_data(name=message.text)
  await state.set_state(GroupState.chat_id)
  await message.answer("Guruhning Telegram chat ID raqamini yuboring (Masalan: -100123456):")


@dp.message(GroupState.chat_id)
async def add_group_chat_id(message: types.Message, state: FSMContext):
  try:
    chat_id = int(message.text)
  except ValueError:
    await message.answer("❌ Chat ID faqat raqamlardan iborat bo'lishi kerak:")
    return
  data = await state.get_data()
  name = data["name"]
  conn = sqlite3.connect("edu_center.db")
  cursor = conn.cursor()
  try:
    cursor.execute(
        """
            INSERT INTO groups (name, chat_id) VALUES (?, ?)
            ON CONFLICT(chat_id) DO UPDATE SET name=excluded.name
        """,
        (name, chat_id),
    )
    conn.commit()
    await message.answer(f"✅ '{name}' guruhi qo'shildi!", reply_markup=get_main_menu())
  except Exception as e:
    await message.answer(f"⚠️ Xatolik: {e}", reply_markup=get_main_menu())
  finally:
    conn.close()
  await state.clear()


# --- O'QUVCHI QO'SHISH ---
@dp.message(F.text == "👤 O'quvchi qo'shish")
async def add_student_start(message: types.Message):
  if not is_authorized(message.from_user.id, message.from_user.username):
    return
  conn = sqlite3.connect("edu_center.db")
  cursor = conn.cursor()
  cursor.execute("SELECT id, name FROM groups")
  groups = cursor.fetchall()
  conn.close()
  if not groups:
    await message.answer("⚠️ Avval guruh qo'shishingiz kerak!")
    return
  kb = InlineKeyboardMarkup(
      inline_keyboard=[[InlineKeyboardButton(text=g_name, callback_data=f"addstu_grp_{g_id}")] for g_id, g_name in groups]
  )
  await message.answer("Guruhni tanlang:", reply_markup=kb)


@dp.callback_query(F.data.startswith("addstu_grp_"))
async def add_student_group_selected(call: types.CallbackQuery, state: FSMContext):
  g_id = int(call.data.split("_")[2])
  await state.update_data(group_id=g_id)
  await state.set_state(StudentState.name)
  await call.message.edit_text("O'quvchining F.I.Sh. (Ism Familiya) kiriting:")
  await call.answer()


@dp.message(StudentState.name)
async def add_student_save(message: types.Message, state: FSMContext):
  data = await state.get_data()
  g_id = data["group_id"]
  full_name = message.text
  conn = sqlite3.connect("edu_center.db")
  cursor = conn.cursor()
  cursor.execute("INSERT INTO students (full_name, group_id, debt) VALUES (?, ?, 0)", (full_name, g_id))
  conn.commit()
  conn.close()
  await state.clear()
  await message.answer(f"✅ O'quvchi **{full_name}** qo'shildi!", reply_markup=get_main_menu())


# --- JARIMA YOZISH ---
FINES = {
    "hw": {"name": "Uyga vazifa qilmadi", "amount": 15000},
    "vf": {"name": "Lug'atdan yiqildi", "amount": 15000},
    "vs": {"name": "Lug'at topshirmay ketdi", "amount": 15000},
    "abs": {"name": "Darsga kelmadi", "amount": 50000},
}


@dp.message(F.text == "⚠️ Jarima yozish")
async def fine_start(message: types.Message):
  if not is_authorized(message.from_user.id, message.from_user.username):
    return
  conn = sqlite3.connect("edu_center.db")
  cursor = conn.cursor()
  cursor.execute("SELECT id, name FROM groups")
  groups = cursor.fetchall()
  conn.close()
  if not groups:
    await message.answer("⚠️ Guruhlar yo'q!")
    return
  kb = InlineKeyboardMarkup(
      inline_keyboard=[[InlineKeyboardButton(text=g_name, callback_data=f"fine_grp_{g_id}")] for g_id, g_name in groups]
  )
  await message.answer("Guruhni tanlang:", reply_markup=kb)


@dp.callback_query(F.data.startswith("fine_grp_"))
async def fine_group_selected(call: types.CallbackQuery):
  g_id = int(call.data.split("_")[2])
  conn = sqlite3.connect("edu_center.db")
  cursor = conn.cursor()
  cursor.execute("SELECT id, full_name, debt FROM students WHERE group_id = ?", (g_id,))
  students = cursor.fetchall()
  conn.close()
  if not students:
    await call.message.edit_text("⚠️ Bu guruhda o'quvchilar yo'q.")
    await call.answer()
    return
  kb = InlineKeyboardMarkup(
      inline_keyboard=[
          [InlineKeyboardButton(text=f"{s_name} ({s_debt:,} so'm)", callback_data=f"fine_stu_{s_id}")]
          for s_id, s_name, s_debt in students
      ]
  )
  await call.message.edit_text("O'quvchini tanlang:", reply_markup=kb)
  await call.answer()


@dp.callback_query(F.data.startswith("fine_stu_"))
async def fine_student_selected(call: types.CallbackQuery):
  s_id = int(call.data.split("_")[2])
  kb = InlineKeyboardMarkup(
      inline_keyboard=[
          [InlineKeyboardButton(text=f"{info['name']} (-{info['amount']:,})", callback_data=f"fine_add_{s_id}_{key}")]
          for key, info in FINES.items()
      ]
  )
  await call.message.edit_text("Jarima turini tanlang:", reply_markup=kb)
  await call.answer()


@dp.callback_query(F.data.startswith("fine_add_"))
async def fine_applied(call: types.CallbackQuery):
  _, _, s_id, f_key = call.data.split("_")
  s_id = int(s_id)
  fine_info = FINES[f_key]
  amount = fine_info["amount"]
  conn = sqlite3.connect("edu_center.db")
  cursor = conn.cursor()
  cursor.execute("UPDATE students SET debt = debt + ? WHERE id = ?", (amount, s_id))
  cursor.execute("SELECT full_name, debt FROM students WHERE id = ?", (s_id,))
  s_name, new_debt = cursor.fetchone()
  conn.commit()
  conn.close()
  await call.message.edit_text(f"✅ **{s_name}** ga jarima: {fine_info['name']} (-{amount:,}). Jami: {new_debt:,}")
  await call.answer("Jarima qo'shildi!")


# --- QARZNI KAMAYTIRISH ---
@dp.message(F.text == "🧹 Qarzni kamaytirish")
async def reduce_start(message: types.Message):
  if not is_authorized(message.from_user.id, message.from_user.username):
    return
  conn = sqlite3.connect("edu_center.db")
  cursor = conn.cursor()
  cursor.execute("SELECT id, name FROM groups")
  groups = cursor.fetchall()
  conn.close()
  if not groups:
    await message.answer("⚠️ Guruhlar yo'q!")
    return
  kb = InlineKeyboardMarkup(
      inline_keyboard=[[InlineKeyboardButton(text=g_name, callback_data=f"red_grp_{g_id}")] for g_id, g_name in groups]
  )
  await message.answer("Guruhni tanlang:", reply_markup=kb)


@dp.callback_query(F.data.startswith("red_grp_"))
async def reduce_group_selected(call: types.CallbackQuery):
  g_id = int(call.data.split("_")[2])
  conn = sqlite3.connect("edu_center.db")
  cursor = conn.cursor()
  cursor.execute("SELECT id, full_name, debt FROM students WHERE group_id = ?", (g_id,))
  students = cursor.fetchall()
  conn.close()
  if not students:
    await call.message.edit_text("⚠️ O'quvchilar yo'q.")
    await call.answer()
    return
  kb = InlineKeyboardMarkup(
      inline_keyboard=[
          [InlineKeyboardButton(text=f"{s_name} ({s_debt:,})", callback_data=f"red_stu_{s_id}")]
          for s_id, s_name, s_debt in students
      ]
  )
  await call.message.edit_text("O'quvchini tanlang:", reply_markup=kb)
  await call.answer()


@dp.callback_query(F.data.startswith("red_stu_"))
async def reduce_student_selected(call: types.CallbackQuery):
  s_id = int(call.data.split("_")[2])
  kb = InlineKeyboardMarkup(
      inline_keyboard=[
          [
              InlineKeyboardButton(text="15 ming", callback_data=f"red_amt_{s_id}_15000"),
              InlineKeyboardButton(text="20 ming", callback_data=f"red_amt_{s_id}_20000"),
          ],
          [
              InlineKeyboardButton(text="30 ming", callback_data=f"red_amt_{s_id}_30000"),
              InlineKeyboardButton(text="40 ming", callback_data=f"red_amt_{s_id}_40000"),
          ],
          [InlineKeyboardButton(text="50 ming", callback_data=f"red_amt_{s_id}_50000")],
      ]
  )
  await call.message.edit_text("Summani tanlang:", reply_markup=kb)
  await call.answer()


@dp.callback_query(F.data.startswith("red_amt_"))
async def reduce_applied(call: types.CallbackQuery):
  _, _, s_id, amount = call.data.split("_")
  s_id, amount = int(s_id), int(amount)
  conn = sqlite3.connect("edu_center.db")
  cursor = conn.cursor()
  cursor.execute("UPDATE students SET debt = MAX(0, debt - ?) WHERE id = ?", (amount, s_id))
  cursor.execute("SELECT full_name, debt FROM students WHERE id = ?", (s_id,))
  s_name, new_debt = cursor.fetchone()
  conn.commit()
  conn.close()
  await call.message.edit_text(f"✅ **{s_name}** dan {amount:,} ayirildi. Qolgan: {new_debt:,}")
  await call.answer("Qarz kamaytirildi!")


# --- OGOHLANTIRISH YUBORISH ---
@dp.message(F.text == "📢 Ogohlantirish yuborish")
async def send_warnings_start(message: types.Message):
  if not is_authorized(message.from_user.id, message.from_user.username):
    return
  conn = sqlite3.connect("edu_center.db")
  cursor = conn.cursor()
  cursor.execute("SELECT id, name FROM groups")
  groups = cursor.fetchall()
  conn.close()

  if not groups:
    await message.answer("⚠️ Hozircha guruhlar mavjud emas!")
    return

  kb = InlineKeyboardMarkup(
      inline_keyboard=[[InlineKeyboardButton(text=g_name, callback_data=f"warn_grp_{g_id}")] for g_id, g_name in groups]
  )
  await message.answer("📢 Qaysi guruhga ogohlantirish yubormoqchisiz? (Faqat qarzi 50 mingdan oshganlar):", reply_markup=kb)


@dp.callback_query(F.data.startswith("warn_grp_"))
async def send_warning_to_group(call: types.CallbackQuery):
  g_id = int(call.data.split("_")[2])
  conn = sqlite3.connect("edu_center.db")
  cursor = conn.cursor()
  cursor.execute("SELECT name, chat_id FROM groups WHERE id = ?", (g_id,))
  group = cursor.fetchone()

  if not group:
    await call.message.edit_text("⚠️ Guruh topilmadi.")
    await call.answer()
    conn.close()
    return

  g_name, chat_id = group
  cursor.execute("SELECT full_name, debt FROM students WHERE group_id = ? AND debt >= 50000", (g_id,))
  debtors = cursor.fetchall()
  conn.close()

  if not debtors:
    await call.answer(f"⚠️ '{g_name}' guruhida qarzi 50,000 so'mdan oshgan o'quvchilar yo'q!", show_alert=True)
    return

  text = f"📢 **{g_name}** guruhi uchun ogohlantirish (Qarzi 50 mingdan oshganlar):\n\n"
  for name, debt in debtors:
    text += f"▪️ {name} — **{debt:,} so'm** qarz\n"
  text += "\n*Iltimos, darsgacha qarzlarni yoping yoki xona tozalab yuvib keting!*"

  try:
    await bot.send_message(chat_id=chat_id, text=text)
    await call.message.edit_text(f"✅ **{g_name}** guruhining chatiga qarzdorlar ro'yxati yuborildi!")
  except Exception as e:
    await call.message.edit_text(
        f"❌ Xatolik yuz berdi! \nBot o'sha guruhga qo'shilmagan yoki xabar yozish huquqi yo'q.\n\n"
        f"Xatolik tafsiloti: {e}"
    )

  await call.answer()


async def main():
  print("Bot ishga tushdi...")
  await dp.start_polling(bot)


if __name__ == "__main__":
  asyncio.run(main())