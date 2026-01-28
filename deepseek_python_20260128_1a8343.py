import asyncio
import threading
from tkinter import *
from tkinter import ttk, messagebox, scrolledtext
import json
import os
from datetime import datetime
import time
import sys
import subprocess
import atexit

# Для автозапуска при запуске системы
try:
    import winreg  # Windows registry
    import platform
    WINDOWS = platform.system() == "Windows"
except:
    WINDOWS = False

# Попробуем импортировать twitchio с обработкой ошибок
try:
    import twitchio
    from twitchio.ext import commands
    TWITCHIO_AVAILABLE = True
except ImportError:
    TWITCHIO_AVAILABLE = False
    print("Библиотека twitchio не установлена. Установите ее: pip install twitchio==2.6.0")
except Exception as e:
    TWITCHIO_AVAILABLE = False
    print(f"Ошибка импорта twitchio: {e}")


class BotGUI:
    def __init__(self, root):
        self.root = root
        self.root.title("Twitch Bot Controller + Чат")
        self.root.geometry("1200x700")
        self.root.configure(bg='#1a1a2e')
        
        # Переменные для бота
        self.bot = None
        self.bot_thread = None
        self.bot_running = False
        self.loop = None
        self.chat_messages = []
        self.bot_enabled = True  # Флаг включения/выключения бота
        
        # Настройки по умолчанию
        self.settings = {
            "token": "oauth:ваш_токен_здесь",
            "prefix": "!",
            "channel": "prost_dany",
            "bot_nickname": "bot",
            "allowed_users": ["bot", "prost_dany", "prost_megatem41lc", "prost_volodya_1907"],
            "spam_prefixes": {},
            "max_spam": 10,
            "delay_fast": 0.1,
            "delay_normal": 1.0,
            "delay_slow": 3.0,
            "current_delay": 1.0,
            "chat_protected": True,
            "auto_scroll": True,
            "show_timestamps": True,
            "auto_start": False,  # Автозапуск при старте системы
            "auto_reconnect": True  # Автопереподключение
        }
        
        self.load_settings()
        
        # Проверяем автозапуск через аргументы командной строки
        self.minimized_mode = "--minimized" in sys.argv
        
        # Регистрируем обработчик закрытия окна
        self.root.protocol("WM_DELETE_WINDOW", self.on_closing)
        
        if not TWITCHIO_AVAILABLE:
            messagebox.showerror("Ошибка", 
                "Библиотека twitchio не установлена!\n"
                "Установите ее командой:\n"
                "pip install twitchio==2.6.0")
        
        self.create_widgets()
        self.center_settings()
        
        # Если запущен в minimized режиме, скрываем окно
        if self.minimized_mode:
            self.root.iconify()  # Сворачиваем в панель задач
            self.log("Запуск в фоновом режиме...")
        
        # Автозапуск бота если включена опция
        if self.settings.get("auto_start", False):
            self.root.after(2000, self.auto_start_bot)  # Запуск через 2 секунды
    
    def auto_start_bot(self):
        """Автозапуск бота при старте программы"""
        if not self.bot_running:
            self.log("Автозапуск бота...")
            self.start_bot()
    
    def on_closing(self):
        """Обработчик закрытия окна"""
        if self.bot_running:
            response = messagebox.askyesno(
                "Выход", 
                "Бот все еще работает. Вы уверены, что хотите выйти?"
            )
            if not response:
                return
        
        # Сохраняем настройки перед выходом
        self.save_settings()
        
        # Останавливаем бота
        if self.bot_running:
            self.stop_bot()
            time.sleep(1)
        
        self.root.destroy()
        sys.exit(0)
    
    def create_widgets(self):
        # Верхняя панель управления
        control_frame = Frame(self.root, bg='#1a1a2e')
        control_frame.pack(fill=X, padx=10, pady=5)
        
        # Кнопка включения/выключения бота
        self.enable_btn = Button(control_frame, text="✅ Вкл", 
                                command=self.toggle_bot, bg="#4CAF50", fg="white",
                                font=("Arial", 10, "bold"), relief=RAISED, bd=2,
                                activebackground="#45a049", activeforeground="white")
        self.enable_btn.pack(side=LEFT, padx=5)
        
        self.start_btn = Button(control_frame, text="▶ Старт", 
                               command=self.start_bot, bg="#6a11cb", fg="white",
                               font=("Arial", 10, "bold"), relief=RAISED, bd=2,
                               activebackground="#2575fc", activeforeground="white")
        self.start_btn.pack(side=LEFT, padx=5)
        
        self.stop_btn = Button(control_frame, text="⏹ Стоп", 
                              command=self.stop_bot, bg="#ff416c", fg="white", 
                              state=DISABLED, font=("Arial", 10, "bold"), relief=RAISED, bd=2,
                              activebackground="#ff4b2b", activeforeground="white")
        self.stop_btn.pack(side=LEFT, padx=5)
        
        Button(control_frame, text="🔄 Рестарт", command=self.restart_bot,
              bg="#FF9800", fg="white", font=("Arial", 10, "bold"), relief=RAISED, bd=2,
              activebackground="#F57C00", activeforeground="white").pack(side=LEFT, padx=5)
        
        Button(control_frame, text="⚙ Настройки", command=self.open_settings,
              bg="#2575fc", fg="white", font=("Arial", 10, "bold"), relief=RAISED, bd=2,
              activebackground="#6a11cb", activeforeground="white").pack(side=LEFT, padx=5)
        
        Button(control_frame, text="📝 Отпр.", 
               command=self.send_custom_message, bg="#8a2be2", fg="white",
               font=("Arial", 10, "bold"), relief=RAISED, bd=2,
               activebackground="#9370db", activeforeground="white").pack(side=LEFT, padx=5)
        
        # Панель состояния
        status_frame = Frame(control_frame, bg='#1a1a2e')
        status_frame.pack(side=LEFT, padx=20)
        
        Label(status_frame, text="Статус:", bg='#1a1a2e', fg='white', 
              font=("Arial", 10)).pack(side=LEFT)
        
        self.status_label = Label(status_frame, text="Выкл", 
                                 font=("Arial", 10, "bold"), bg='#ff416c', fg='white',
                                 width=10, relief=SUNKEN)
        self.status_label.pack(side=LEFT, padx=5)
        
        # Панель управления задержкой
        delay_frame = Frame(control_frame, bg='#1a1a2e')
        delay_frame.pack(side=LEFT, padx=20)
        
        Label(delay_frame, text="Задержка:", bg='#1a1a2e', fg='white', 
              font=("Arial", 10)).pack(side=LEFT)
        
        self.delay_fast_btn = Button(delay_frame, text="Быстро", 
                                    command=lambda: self.set_delay("fast"),
                                    bg="#9370db", fg="black", width=8,
                                    font=("Arial", 9, "bold"),
                                    activebackground="#8a2be2", activeforeground="white")
        self.delay_fast_btn.pack(side=LEFT, padx=2)
        
        self.delay_normal_btn = Button(delay_frame, text="Норма", 
                                      command=lambda: self.set_delay("normal"),
                                      bg="#6495ed", fg="black", width=8,
                                      font=("Arial", 9, "bold"),
                                      activebackground="#4169e1", activeforeground="white")
        self.delay_normal_btn.pack(side=LEFT, padx=2)
        
        self.delay_slow_btn = Button(delay_frame, text="Медленно", 
                                    command=lambda: self.set_delay("slow"),
                                    bg="#ba55d3", fg="black", width=8,
                                    font=("Arial", 9, "bold"),
                                    activebackground="#9932cc", activeforeground="white")
        self.delay_slow_btn.pack(side=LEFT, padx=2)
        
        # Показываем текущую задержку
        self.delay_label = Label(delay_frame, text=f"{self.settings['current_delay']}с", 
                                font=("Arial", 9, "bold"), bg='#1a1a2e', fg='#ffd700')
        self.delay_label.pack(side=LEFT, padx=5)
        
        self.update_delay_buttons()
        
        # Основной фрейм
        main_frame = PanedWindow(self.root, orient=HORIZONTAL, sashrelief=RAISED, 
                               sashwidth=5, bg='#16213e')
        main_frame.pack(fill=BOTH, expand=True, padx=10, pady=5)
        
        # Чат Twitch
        chat_frame = LabelFrame(main_frame, text=f"Чат Twitch: {self.settings['channel']}", 
                               padx=10, pady=10, bg='#1a1a2e', fg='#ffd700',
                               font=("Arial", 10, "bold"))
        main_frame.add(chat_frame, width=600, height=500)
        
        # Фрейм для чата Twitch
        chat_iframe_frame = Frame(chat_frame, bg='#1a1a2e')
        chat_iframe_frame.pack(fill=BOTH, expand=True, pady=(0, 5))
        
        # Панель для отправки сообщений напрямую в чат
        send_frame = Frame(chat_frame, bg='#1a1a2e')
        send_frame.pack(fill=X, pady=(5, 0))
        
        Label(send_frame, text="Сообщение:", bg='#1a1a2e', fg='white',
              font=("Arial", 10)).pack(side=LEFT, padx=(0, 5))
        
        self.message_entry = Entry(send_frame, font=("Arial", 10), bg='#0f3460', 
                                  fg='white', insertbackground='white', bd=2, relief=SUNKEN)
        self.message_entry.pack(side=LEFT, fill=X, expand=True, padx=(0, 5))
        self.message_entry.bind("<Return>", lambda e: self.send_chat_message())
        
        Button(send_frame, text="Отправить", 
               command=self.send_chat_message, bg="#6a11cb", fg="white",
               font=("Arial", 10, "bold"),
               activebackground="#2575fc", activeforeground="white").pack(side=RIGHT)
        
        # Лог бота
        log_frame = LabelFrame(main_frame, text="Лог бота", padx=10, pady=10, 
                              bg='#1a1a2e', fg='#ffd700', font=("Arial", 10, "bold"))
        main_frame.add(log_frame, width=400, height=500)
        
        self.log_text = scrolledtext.ScrolledText(
            log_frame, 
            height=25, 
            font=("Courier", 9),
            wrap=WORD,
            bg='#0f3460',
            fg='#00ffff',
            insertbackground='white'
        )
        self.log_text.pack(fill=BOTH, expand=True)
        
        # Информационная панель
        info_frame = LabelFrame(self.root, text="Информация", padx=10, pady=5,
                               bg='#1a1a2e', fg='#ffd700', font=("Arial", 10, "bold"))
        info_frame.pack(fill=X, padx=10, pady=(5, 10))
        
        self.info_label = Label(info_frame, text="", justify=LEFT, bg='#1a1a2e', 
                               fg='white', font=("Arial", 9))
        self.info_label.pack(anchor=W)
        self.update_info()
    
    def toggle_bot(self):
        """Включить/выключить бота"""
        if self.bot_enabled:
            # Выключаем
            self.bot_enabled = False
            self.enable_btn.config(text="⭕ Выкл", bg="#f44336")
            self.status_label.config(text="Выкл", bg="#ff416c")
            self.log("Бот выключен")
            
            # Останавливаем если работает
            if self.bot_running:
                self.stop_bot()
        else:
            # Включаем
            self.bot_enabled = True
            self.enable_btn.config(text="✅ Вкл", bg="#4CAF50")
            self.status_label.config(text="Стоп", bg="#ffd700")
            self.log("Бот включен")
    
    def restart_bot(self):
        """Перезапустить бота"""
        if self.bot_running:
            self.log("Перезапуск бота...")
            self.stop_bot()
            self.root.after(2000, self.start_bot)
        else:
            self.start_bot()
    
    def update_status(self):
        """Обновить статус"""
        if self.bot_running:
            self.status_label.config(text="Работает", bg="#4CAF50")
        else:
            if self.bot_enabled:
                self.status_label.config(text="Стоп", bg="#ffd700")
            else:
                self.status_label.config(text="Выкл", bg="#ff416c")
    
    def send_custom_message(self):
        """Окно для отправки произвольного сообщения"""
        message_window = Toplevel(self.root)
        message_window.title("Отправка сообщения")
        message_window.geometry("400x200")
        message_window.configure(bg='#1a1a2e')
        message_window.transient(self.root)
        message_window.grab_set()
        
        message_window.update_idletasks()
        width = message_window.winfo_width()
        height = message_window.winfo_height()
        x = (message_window.winfo_screenwidth() // 2) - (width // 2)
        y = (message_window.winfo_screenheight() // 2) - (height // 2)
        message_window.geometry(f'{width}x{height}+{x}+{y}')
        
        Label(message_window, text="Текст сообщения:", bg='#1a1a2e', fg='white',
              font=("Arial", 10)).pack(pady=(10, 5))
        
        message_entry = Entry(message_window, font=("Arial", 12), bg='#0f3460', 
                             fg='white', insertbackground='white', width=40)
        message_entry.pack(pady=5)
        
        Label(message_window, text="Количество повторений:", bg='#1a1a2e', fg='white',
              font=("Arial", 10)).pack(pady=(10, 5))
        
        repeat_frame = Frame(message_window, bg='#1a1a2e')
        repeat_frame.pack()
        
        repeat_var = StringVar(value="1")
        Spinbox(repeat_frame, from_=1, to=100, textvariable=repeat_var, 
                width=10, bg='#0f3460', fg='white',
                buttonbackground='#6a11cb').pack(side=LEFT, padx=5)
        
        def send_message():
            message = message_entry.get().strip()
            if not message:
                messagebox.showerror("Ошибка", "Введите текст сообщения!")
                return
            
            try:
                repeat = int(repeat_var.get())
                if repeat < 1:
                    repeat = 1
            except:
                repeat = 1
            
            if self.bot_running and self.bot:
                self.log(f"[СООБЩЕНИЕ] Отправка: '{message}' x{repeat}")
                threading.Thread(
                    target=self.send_message_with_repeat,
                    args=(message, repeat),
                    daemon=True
                ).start()
                message_window.destroy()
            else:
                messagebox.showerror("Ошибка", "Бот не запущен!")
        
        button_frame = Frame(message_window, bg='#1a1a2e')
        button_frame.pack(pady=20)
        
        Button(button_frame, text="Отправить", command=send_message,
               bg="#6a11cb", fg="white", font=("Arial", 10, "bold"),
               activebackground="#2575fc", activeforeground="white").pack(side=LEFT, padx=10)
        
        Button(button_frame, text="Отмена", command=message_window.destroy,
               bg="#ff416c", fg="white", font=("Arial", 10, "bold"),
               activebackground="#ff4b2b", activeforeground="white").pack(side=LEFT, padx=10)
        
        message_entry.focus()
    
    def send_message_with_repeat(self, message, repeat_count):
        """Отправить сообщение несколько раз"""
        if not self.bot_running or not self.bot:
            return
        
        delay = self.settings["current_delay"]
        
        for i in range(repeat_count):
            try:
                # Используем новый метод отправки сообщений
                if self.loop and not self.loop.is_closed():
                    asyncio.run_coroutine_threadsafe(
                        self.bot.send_channel_message(self.settings["channel"], message),
                        self.loop
                    )
                
                self.root.after(0, lambda i=i: self.log(
                    f"[ОТПРАВКА] {i+1}/{repeat_count}: {message}"
                ))
                
                if i < repeat_count - 1:
                    time.sleep(delay)
                    
            except Exception as e:
                self.root.after(0, lambda e=e: self.log(f"Ошибка отправки: {e}"))
                break
        
        self.root.after(0, lambda: self.log(
            f"[ЗАВЕРШЕНО] Сообщение отправлено {repeat_count} раз"
        ))
    
    def set_delay(self, delay_type):
        """Установить тип задержки"""
        if delay_type == "fast":
            self.settings["current_delay"] = self.settings["delay_fast"]
        elif delay_type == "normal":
            self.settings["current_delay"] = self.settings["delay_normal"]
        elif delay_type == "slow":
            self.settings["current_delay"] = self.settings["delay_slow"]
        
        self.delay_label.config(text=f"{self.settings['current_delay']}с")
        self.update_delay_buttons()
        
        delay_names = {
            "fast": "Быстрая",
            "normal": "Нормальная",
            "slow": "Медленная"
        }
        self.log(f"Задержка установлена: {delay_names[delay_type]} ({self.settings['current_delay']} сек)")
    
    def update_delay_buttons(self):
        """Обновить состояние кнопок задержки"""
        self.delay_fast_btn.config(bg="#9370db")
        self.delay_normal_btn.config(bg="#6495ed")
        self.delay_slow_btn.config(bg="#ba55d3")
        
        if self.settings["current_delay"] == self.settings["delay_fast"]:
            self.delay_fast_btn.config(bg="#6a11cb", fg="white")
        elif self.settings["current_delay"] == self.settings["delay_normal"]:
            self.delay_normal_btn.config(bg="#2575fc", fg="white")
        elif self.settings["current_delay"] == self.settings["delay_slow"]:
            self.delay_slow_btn.config(bg="#8a2be2", fg="white")
    
    def send_chat_message(self):
        """Отправить сообщение в чат"""
        message = self.message_entry.get().strip()
        if message:
            self.log(f"[ЧАТ] Отправка сообщения: {message}")
            
            if self.bot_running and self.bot and self.loop and not self.loop.is_closed():
                threading.Thread(
                    target=self.send_single_message,
                    args=(message,),
                    daemon=True
                ).start()
            else:
                self.log("Ошибка: Бот не запущен или соединение закрыто!")
            
            self.message_entry.delete(0, END)
    
    def send_single_message(self, message):
        """Отправить одно сообщение"""
        try:
            if self.bot_running and self.bot and self.loop and not self.loop.is_closed():
                # Используем метод бота для отправки сообщений
                future = asyncio.run_coroutine_threadsafe(
                    self.bot.send_channel_message(self.settings["channel"], message),
                    self.loop
                )
                future.result(timeout=5)
                self.root.after(0, lambda: self.log(f"[УСПЕХ] Сообщение отправлено: {message}"))
            else:
                self.root.after(0, lambda: self.log("Ошибка: Бот не запущен или соединение закрыто"))
        except Exception as e:
            self.root.after(0, lambda e=e: self.log(f"Ошибка отправки: {e}"))
    
    def log(self, message):
        """Добавить сообщение в лог"""
        timestamp = datetime.now().strftime("%H:%M:%S")
        self.log_text.insert(END, f"[{timestamp}] {message}\n")
        self.log_text.see(END)
        self.root.update_idletasks()
    
    def update_info(self):
        """Обновить информационную панель"""
        info_text = f"""Канал: {self.settings['channel']} | Префикс: {self.settings['prefix']}
Логин бота: {self.settings['bot_nickname']} | Пользователей: {len(self.settings['allowed_users'])}
Макс. спам: {self.settings['max_spam']} | Команд: {len(self.settings['spam_prefixes'])}
Задержка: {self.settings['current_delay']}с | Состояние: {'Вкл' if self.bot_enabled else 'Выкл'}"""
        self.info_label.config(text=info_text)
    
    def start_bot(self):
        """Запустить бота"""
        if not TWITCHIO_AVAILABLE:
            messagebox.showerror("Ошибка", 
                "Библиотека twitchio не установлена!\n"
                "Установите ее командой:\n"
                "pip install twitchio==2.6.0")
            return
        
        if not self.bot_enabled:
            messagebox.showwarning("Внимание", "Бот выключен! Включите его перед запуском.")
            return
        
        if self.bot_running:
            messagebox.showwarning("Внимание", "Бот уже запущен!")
            return
        
        if (self.settings["token"] == "oauth:ваш_токен_здесь" or 
            not self.settings["bot_nickname"]):
            messagebox.showerror("Ошибка", 
                "Пожалуйста, настройте параметры бота перед запуском!\n"
                "1. OAuth токен\n"
                "2. Логин бота\n\n"
                "Нажмите 'Настройки' для настройки параметров.")
            return
        
        try:
            self.log("=" * 50)
            self.log("Запускаем бота...")
            self.log(f"Канал: {self.settings['channel']}")
            self.log(f"Логин бота: {self.settings['bot_nickname']}")
            self.log(f"Префикс: {self.settings['prefix']}")
            self.log(f"Текущая задержка: {self.settings['current_delay']}с")
            self.log("=" * 50)
            
            self.bot_running = True
            self.start_btn.config(state=DISABLED)
            self.stop_btn.config(state=NORMAL)
            self.update_status()
            
            self.bot_thread = threading.Thread(target=self.run_bot, daemon=True)
            self.bot_thread.start()
            
        except Exception as e:
            self.log(f"Ошибка при запуске: {e}")
            self.bot_running = False
            self.start_btn.config(state=NORMAL)
            self.stop_btn.config(state=DISABLED)
            self.update_status()
    
    def run_bot(self):
        """Запустить бота в потоке"""
        try:
            self.loop = asyncio.new_event_loop()
            asyncio.set_event_loop(self.loop)
            
            self.bot = LegacyTwitchBot(
                token=self.settings["token"],
                prefix=self.settings["prefix"],
                initial_channels=[self.settings["channel"]],
                nick=self.settings["bot_nickname"],
                settings=self.settings,
                log_callback=self.log,
                update_users_callback=self.update_users_list,
                update_settings_callback=self.update_bot_settings,
                gui_instance=self
            )
            
            self.loop.run_until_complete(self.bot.start())
        except Exception as e:
            self.log(f"Ошибка в работе бота: {e}")
            self.root.after(0, self.on_bot_stopped)
        finally:
            if self.loop and not self.loop.is_closed():
                self.loop.close()
    
    def update_users_list(self, users_list):
        """Обновить список пользователей"""
        self.settings["allowed_users"] = users_list
        self.save_settings()
        self.update_info()
        self.log(f"[СПИСОК ПОЛЬЗОВАТЕЛЕЙ] Обновлен: {len(users_list)} пользователей")
    
    def update_bot_settings(self, settings):
        """Обновить настройки бота"""
        self.settings.update(settings)
        self.save_settings()
        self.update_info()
        self.log("[НАСТРОЙКИ] Настройки обновлены")
    
    def on_bot_stopped(self):
        """Остановка бота"""
        self.bot_running = False
        self.start_btn.config(state=NORMAL)
        self.stop_btn.config(state=DISABLED)
        self.update_status()
        self.log("Бот остановлен")
    
    def stop_bot(self):
        """Остановить бота"""
        if not self.bot_running:
            return
        
        self.log("Останавливаем бота...")
        self.update_status()
        
        if self.loop and self.loop.is_running():
            # Аккуратно останавливаем цикл событий
            self.loop.call_soon_threadsafe(lambda: asyncio.create_task(self.bot.close()))
        
        self.root.after(1000, self.on_bot_stopped)
    
    def open_settings(self):
        """Открыть настройки"""
        settings_window = Toplevel(self.root)
        settings_window.title("Настройки бота")
        settings_window.geometry("650x600")
        settings_window.transient(self.root)
        settings_window.grab_set()
        settings_window.configure(bg='#1a1a2e')
        
        settings_window.update_idletasks()
        width = settings_window.winfo_width()
        height = settings_window.winfo_height()
        x = (settings_window.winfo_screenwidth() // 2) - (width // 2)
        y = (settings_window.winfo_screenheight() // 2) - (height // 2)
        settings_window.geometry(f'{width}x{height}+{x}+{y}')
        
        notebook = ttk.Notebook(settings_window)
        notebook.pack(fill=BOTH, expand=True, padx=10, pady=10)
        
        style = ttk.Style()
        style.theme_use('clam')
        style.configure('TNotebook', background='#1a1a2e', borderwidth=0)
        style.configure('TNotebook.Tab', background='#0f3460', foreground='white', padding=[10, 5])
        style.map('TNotebook.Tab', background=[('selected', '#6a11cb')])
        
        # Авторизация
        auth_frame = Frame(notebook, bg='#1a1a2e')
        notebook.add(auth_frame, text="Авторизация")
        
        Label(auth_frame, text="OAuth Токен:", bg='#1a1a2e', fg='white').grid(row=0, column=0, sticky=W, padx=10, pady=5)
        token_entry = Entry(auth_frame, width=50, show="*", bg='#0f3460', fg='white', 
                          insertbackground='white')
        token_entry.insert(0, self.settings["token"])
        token_entry.grid(row=0, column=1, padx=10, pady=5)
        
        Button(auth_frame, text="Показать", bg='#6a11cb', fg='white',
               command=lambda: self.toggle_token_visibility(token_entry),
               activebackground="#2575fc", activeforeground="white").grid(row=0, column=2, padx=5)
        
        Label(auth_frame, text="Логин бота:", bg='#1a1a2e', fg='white').grid(row=1, column=0, sticky=W, padx=10, pady=5)
        bot_nickname_entry = Entry(auth_frame, width=30, bg='#0f3460', fg='white',
                                 insertbackground='white')
        bot_nickname_entry.insert(0, self.settings["bot_nickname"])
        bot_nickname_entry.grid(row=1, column=1, padx=10, pady=5, sticky=W)
        
        Label(auth_frame, text="Канал:", bg='#1a1a2e', fg='white').grid(row=2, column=0, sticky=W, padx=10, pady=5)
        channel_entry = Entry(auth_frame, width=30, bg='#0f3460', fg='white',
                            insertbackground='white')
        channel_entry.insert(0, self.settings["channel"])
        channel_entry.grid(row=2, column=1, padx=10, pady=5, sticky=W)
        
        # Основные
        basic_frame = Frame(notebook, bg='#1a1a2e')
        notebook.add(basic_frame, text="Основные")
        
        Label(basic_frame, text="Префикс команд:", bg='#1a1a2e', fg='white').grid(row=0, column=0, sticky=W, padx=10, pady=5)
        prefix_entry = Entry(basic_frame, width=10, bg='#0f3460', fg='white',
                           insertbackground='white')
        prefix_entry.insert(0, self.settings["prefix"])
        prefix_entry.grid(row=0, column=1, padx=10, pady=5, sticky=W)
        
        Label(basic_frame, text="Макс. спам:", bg='#1a1a2e', fg='white').grid(row=1, column=0, sticky=W, padx=10, pady=5)
        max_spam_spinbox = Spinbox(basic_frame, from_=1, to=100, width=10, bg='#0f3460', fg='white',
                                 buttonbackground='#6a11cb')
        max_spam_spinbox.delete(0, END)
        max_spam_spinbox.insert(0, self.settings["max_spam"])
        max_spam_spinbox.grid(row=1, column=1, padx=10, pady=5, sticky=W)
        
        # Настройки задержки
        delay_frame = Frame(notebook, bg='#1a1a2e')
        notebook.add(delay_frame, text="Задержка")
        
        Label(delay_frame, text="Быстрая задержка (сек):", bg='#1a1a2e', fg='white').grid(row=0, column=0, sticky=W, padx=10, pady=5)
        fast_delay_spinbox = Spinbox(delay_frame, from_=0.1, to=10.0, increment=0.1, width=10, 
                                   format="%.1f", bg='#0f3460', fg='white',
                                   buttonbackground='#6a11cb')
        fast_delay_spinbox.delete(0, END)
        fast_delay_spinbox.insert(0, self.settings["delay_fast"])
        fast_delay_spinbox.grid(row=0, column=1, padx=10, pady=5, sticky=W)
        
        Label(delay_frame, text="Нормальная задержка (сек):", bg='#1a1a2e', fg='white').grid(row=1, column=0, sticky=W, padx=10, pady=5)
        normal_delay_spinbox = Spinbox(delay_frame, from_=0.5, to=30.0, increment=0.5, width=10, 
                                     format="%.1f", bg='#0f3460', fg='white',
                                     buttonbackground='#6a11cb')
        normal_delay_spinbox.delete(0, END)
        normal_delay_spinbox.insert(0, self.settings["delay_normal"])
        normal_delay_spinbox.grid(row=1, column=1, padx=10, pady=5, sticky=W)
        
        Label(delay_frame, text="Медленная задержка (сек):", bg='#1a1a2e', fg='white').grid(row=2, column=0, sticky=W, padx=10, pady=5)
        slow_delay_spinbox = Spinbox(delay_frame, from_=1.0, to=60.0, increment=1.0, width=10, 
                                   format="%.1f", bg='#0f3460', fg='white',
                                   buttonbackground='#6a11cb')
        slow_delay_spinbox.delete(0, END)
        slow_delay_spinbox.insert(0, self.settings["delay_slow"])
        slow_delay_spinbox.grid(row=2, column=1, padx=10, pady=5, sticky=W)
        
        # Пользователи
        users_frame = Frame(notebook, bg='#1a1a2e')
        notebook.add(users_frame, text="Пользователи")
        
        users_text = scrolledtext.ScrolledText(users_frame, height=10, bg='#0f3460', fg='white')
        users_text.pack(fill=BOTH, expand=True, padx=10, pady=5)
        current_users = self.settings["allowed_users"]
        if len(current_users) == 1 and current_users[0] == "*":
            users_text.insert(END, "*")
        else:
            users_text.insert(END, "\n".join(current_users))
        
        # Команды
        commands_frame = Frame(notebook, bg='#1a1a2e')
        notebook.add(commands_frame, text="Команды")
        
        Label(commands_frame, text="Команды (команда=текст):", bg='#1a1a2e', fg='white').pack(anchor=W, padx=10, pady=5)
        commands_text = scrolledtext.ScrolledText(commands_frame, height=10, bg='#0f3460', fg='white')
        commands_text.pack(fill=BOTH, expand=True, padx=10, pady=5)
        
        commands_list = []
        for prefix, text in self.settings["spam_prefixes"].items():
            commands_list.append(f"{prefix}={text}")
        commands_text.insert(END, "\n".join(commands_list))
        
        # Настройки автозапуска
        autostart_frame = Frame(notebook, bg='#1a1a2e')
        notebook.add(autostart_frame, text="Автозапуск")
        
        self.auto_start_var = BooleanVar(value=self.settings.get("auto_start", False))
        auto_start_check = Checkbutton(autostart_frame, text="Запускать при старте Windows",
                                       variable=self.auto_start_var, bg='#1a1a2e', fg='white',
                                       selectcolor='#0f3460', activebackground='#1a1a2e',
                                       activeforeground='white')
        auto_start_check.grid(row=0, column=0, sticky=W, padx=10, pady=10)
        
        self.auto_reconnect_var = BooleanVar(value=self.settings.get("auto_reconnect", True))
        auto_reconnect_check = Checkbutton(autostart_frame, text="Автопереподключение при обрыве",
                                          variable=self.auto_reconnect_var, bg='#1a1a2e', fg='white',
                                          selectcolor='#0f3460', activebackground='#1a1a2e',
                                          activeforeground='white')
        auto_reconnect_check.grid(row=1, column=0, sticky=W, padx=10, pady=10)
        
        # Кнопка для автозапуска
        Button(autostart_frame, text="Настроить автозапуск сейчас",
               command=lambda: self.setup_autostart(self.auto_start_var.get()),
               bg="#6a11cb", fg="white",
               activebackground="#2575fc", activeforeground="white").grid(row=2, column=0, padx=10, pady=10, sticky=W)
        
        Label(autostart_frame, text="Примечание: Автозапуск работает только на Windows",
              bg='#1a1a2e', fg='#ffd700', font=("Arial", 9)).grid(row=3, column=0, padx=10, pady=5, sticky=W)
        
        def save_settings():
            """Сохранить настройки"""
            self.settings["token"] = token_entry.get()
            self.settings["bot_nickname"] = bot_nickname_entry.get()
            self.settings["channel"] = channel_entry.get()
            self.settings["prefix"] = prefix_entry.get()
            self.settings["max_spam"] = int(max_spam_spinbox.get())
            
            self.settings["delay_fast"] = float(fast_delay_spinbox.get())
            self.settings["delay_normal"] = float(normal_delay_spinbox.get())
            self.settings["delay_slow"] = float(slow_delay_spinbox.get())
            
            # Обновляем текущую задержку
            if self.settings["current_delay"] == self.settings.get("old_delay_fast", 0):
                self.settings["current_delay"] = self.settings["delay_fast"]
            elif self.settings["current_delay"] == self.settings.get("old_delay_normal", 1):
                self.settings["current_delay"] = self.settings["delay_normal"]
            elif self.settings["current_delay"] == self.settings.get("old_delay_slow", 3):
                self.settings["current_delay"] = self.settings["delay_slow"]
            else:
                self.settings["current_delay"] = self.settings["delay_normal"]
            
            users_text_content = users_text.get("1.0", END).strip()
            if users_text_content == "*":
                self.settings["allowed_users"] = ["*"]
            else:
                self.settings["allowed_users"] = [
                    user.strip() for user in users_text_content.split("\n") 
                    if user.strip()
                ]
            
            self.settings["spam_prefixes"] = {}
            for line in commands_text.get("1.0", END).split("\n"):
                if "=" in line:
                    prefix, text = line.split("=", 1)
                    self.settings["spam_prefixes"][prefix.strip()] = text.strip()
            
            # Сохраняем новые настройки
            self.settings["auto_start"] = self.auto_start_var.get()
            self.settings["auto_reconnect"] = self.auto_reconnect_var.get()
            
            self.save_settings()
            
            # Настраиваем автозапуск если нужно
            if WINDOWS and self.auto_start_var.get():
                self.setup_autostart(True)
            
            settings_window.destroy()
            messagebox.showinfo("Успех", "Настройки сохранены!")
            
            self.update_info()
            self.delay_label.config(text=f"{self.settings['current_delay']}с")
            self.update_delay_buttons()
            
            for widget in self.root.winfo_children():
                if isinstance(widget, PanedWindow):
                    for subwidget in widget.winfo_children():
                        if isinstance(subwidget, LabelFrame) and "Чат Twitch" in subwidget.cget("text"):
                            subwidget.config(text=f"Чат Twitch: {self.settings['channel']}")
                            break
                    break
        
        # Сохраняем старые значения задержек
        self.settings["old_delay_fast"] = self.settings["delay_fast"]
        self.settings["old_delay_normal"] = self.settings["delay_normal"]
        self.settings["old_delay_slow"] = self.settings["delay_slow"]
        
        button_frame = Frame(settings_window, bg='#1a1a2e')
        button_frame.pack(fill=X, padx=10, pady=10)
        
        Button(button_frame, text="Сохранить", command=save_settings, 
              bg="#6a11cb", fg="white", font=("Arial", 10, "bold"),
              activebackground="#2575fc", activeforeground="white").pack(side=RIGHT, padx=5)
        Button(button_frame, text="Отмена", command=settings_window.destroy,
              bg="#ff416c", fg="white", font=("Arial", 10, "bold"),
              activebackground="#ff4b2b", activeforeground="white").pack(side=RIGHT, padx=5)
    
    def setup_autostart(self, enable):
        """Настроить автозапуск"""
        if not WINDOWS:
            messagebox.showinfo("Информация", "Автозапуск поддерживается только на Windows")
            return
        
        try:
            key = winreg.HKEY_CURRENT_USER
            key_path = r"Software\Microsoft\Windows\CurrentVersion\Run"
            
            with winreg.OpenKey(key, key_path, 0, winreg.KEY_ALL_ACCESS) as registry_key:
                app_name = "TwitchBotController"
                app_path = f'"{sys.executable}" "{os.path.abspath(__file__)}" --minimized'
                
                if enable:
                    winreg.SetValueEx(registry_key, app_name, 0, winreg.REG_SZ, app_path)
                    self.log("✅ Автозапуск включен в реестре Windows")
                    messagebox.showinfo("Успех", 
                        "Автозапуск настроен!\n\n"
                        "Программа будет автоматически запускаться при включении компьютера.\n"
                        "Окно будет свернуто в панель задач.")
                else:
                    try:
                        winreg.DeleteValue(registry_key, app_name)
                        self.log("❌ Автозапуск отключен в реестре Windows")
                        messagebox.showinfo("Успех", "Автозапуск отключен")
                    except FileNotFoundError:
                        pass
                        
        except Exception as e:
            self.log(f"Ошибка настройки автозапуска: {e}")
            messagebox.showerror("Ошибка", f"Не удалось настроить автозапуск: {e}")
    
    def toggle_token_visibility(self, entry):
        """Переключить видимость токена"""
        if entry.cget('show') == '*':
            entry.config(show='')
        else:
            entry.config(show='*')
    
    def load_settings(self):
        """Загрузить настройки"""
        try:
            if os.path.exists("bot_settings.json"):
                with open("bot_settings.json", "r", encoding="utf-8") as f:
                    loaded_settings = json.load(f)
                    self.settings.update(loaded_settings)
        except Exception as e:
            self.log(f"Ошибка загрузки настроек: {e}")
    
    def save_settings(self):
        """Сохранить настройки"""
        try:
            with open("bot_settings.json", "w", encoding="utf-8") as f:
                json.dump(self.settings, f, ensure_ascii=False, indent=2)
        except Exception as e:
            self.log(f"Ошибка сохранения настроек: {e}")
    
    def center_settings(self):
        """Центрировать окно настроек при открытии"""
        self.root.update_idletasks()
        width = self.root.winfo_width()
        height = self.root.winfo_height()
        x = (self.root.winfo_screenwidth() // 2) - (width // 2)
        y = (self.root.winfo_screenheight() // 2) - (height // 2)
        self.root.geometry(f'{width}x{height}+{x}+{y}')


class LegacyTwitchBot(commands.Bot):
    """Класс бота для старой версии twitchio с командами управления"""
    
    def __init__(self, token, prefix, initial_channels, nick, settings, log_callback, update_users_callback, update_settings_callback, gui_instance=None):
        super().__init__(
            token=token,
            prefix=prefix,
            initial_channels=initial_channels,
            nick=nick
        )
        self.settings = settings
        self.log_callback = log_callback
        self.update_users_callback = update_users_callback
        self.update_settings_callback = update_settings_callback
        self.gui_instance = gui_instance
        self.last_command_time = {}
    
    async def event_ready(self):
        msg = f'Бот запущен как {self.nick}'
        self.log_callback(msg)
        self.log_callback(f"Подключен к каналу: {self.settings['channel']}")
        self.log_callback("Ожидание сообщений...")
        self.log_callback("Доступные команды: !reset !д@ !у@")
        self.log_callback(f"Разрешенные пользователи: {self.settings['allowed_users']}")
        
        # Приветственное сообщение в чат
        for channel in self.connected_channels:
            await channel.send("Бот запущен!")
    
    async def event_message(self, message):
        if message.echo:
            return

        content = message.content.strip()
        author_name = message.author.name.lower()
        author_display_name = message.author.display_name.lower() if message.author.display_name else author_name
        
        # Детальная отладка информации о пользователе
        self.log_callback(f"🔍 [DEBUG] Имя пользователя: {author_name}")
        self.log_callback(f"🔍 [DEBUG] Display имя: {author_display_name}")
        self.log_callback(f"🔍 [DEBUG] Badges: {message.author.badges}")
        self.log_callback(f"🔍 [DEBUG] Является модератором: {message.author.is_mod}")
        self.log_callback(f"🔍 [DEBUG] Является вещателем: {message.author.is_broadcaster}")
        self.log_callback(f"📨 Сообщение: {author_name}: {content}")
        
        # Проверяем авторизацию - ДВА способа проверки!
        allowed_users = self.settings["allowed_users"]
        
        # Способ 1: Проверяем точное совпадение в нижнем регистре
        allowed_users_lower = [user.lower() for user in allowed_users]
        is_authorized_by_name = "*" in allowed_users or author_name in allowed_users_lower
        
        # Способ 2: Проверяем display_name (может отличаться)
        is_authorized_by_display = "*" in allowed_users or author_display_name in allowed_users_lower
        
        # Способ 3: Проверяем модераторов и вещателя
        is_mod_or_broadcaster = message.author.is_mod or message.author.is_broadcaster
        
        # Итоговая проверка авторизации
        is_authorized = (
            is_authorized_by_name or 
            is_authorized_by_display or 
            is_mod_or_broadcaster or
            "*" in allowed_users
        )
        
        self.log_callback(f"✅ [AUTH] Итоговая авторизация: {is_authorized}")
        self.log_callback(f"✅ [AUTH] По имени: {is_authorized_by_name}")
        self.log_callback(f"✅ [AUTH] По display: {is_authorized_by_display}")
        self.log_callback(f"✅ [AUTH] Мод/Вещатель: {is_mod_or_broadcaster}")
        
        # Обработка команды !reset - ДЛЯ ВСЕХ АВТОРИЗОВАННЫХ
        if content.lower() == "!reset" and is_authorized:
            self.log_callback(f"🎯 [RESET] Команда получена от {author_name}")
            await self.handle_reset(message, author_name)
            return  # После обработки reset, не обрабатываем дальше
        
        # Если не авторизован для !reset, остальные команды тоже не будут работать
        if not is_authorized:
            self.log_callback(f"❌ [AUTH] Пользователь {author_name} не авторизован для команд")
            return
        
        # Проверяем состояние бота
        if self.gui_instance and not self.gui_instance.bot_enabled:
            self.log_callback(f"⏸️ [STATE] Бот выключен, игнорируем команды от {author_name}")
            return
        
        # Обработка команды добавления пользователя !д@
        if content.startswith("!д@"):
            self.log_callback(f"➕ [ADD_USER] Команда от {author_name}")
            target_user = content[3:].strip().lower()
            if target_user and target_user not in allowed_users_lower:
                self.settings["allowed_users"].append(target_user)
                await message.channel.send(f"✅ Пользователь {target_user} добавлен!")
                self.log_callback(f"[ДОБАВЛЕНИЕ] {author_name} добавил {target_user}")
                self.log_callback(f"📋 Новый список: {self.settings['allowed_users']}")
                self.update_users_callback(self.settings["allowed_users"])
        
        # Обработка команды удаления пользователя !у@
        elif content.startswith("!у@"):
            self.log_callback(f"➖ [REMOVE_USER] Команда от {author_name}")
            target_user = content[3:].strip().lower()
            if target_user:
                user_to_remove = None
                for user in self.settings["allowed_users"]:
                    if user.lower() == target_user:
                        user_to_remove = user
                        break
                
                if user_to_remove:
                    self.settings["allowed_users"].remove(user_to_remove)
                    await message.channel.send(f"❌ Пользователь {target_user} удален!")
                    self.log_callback(f"[УДАЛЕНИЕ] {author_name} удалил {target_user}")
                    self.log_callback(f"📋 Новый список: {self.settings['allowed_users']}")
                    self.update_users_callback(self.settings["allowed_users"])
        
        # Обработка команд спама
        for prefix, text in self.settings["spam_prefixes"].items():
            if content.startswith(prefix):
                self.log_callback(f"🔄 [SPAM] Команда {prefix} от {author_name}")
                try:
                    count_str = content[len(prefix):].strip()
                    if count_str.isdigit():
                        count = min(int(count_str), self.settings["max_spam"])
                        delay = self.settings["current_delay"]
                        
                        self.log_callback(f"📤 [SPAM] Отправка {count} раз: '{text}'")
                        
                        for i in range(count):
                            await message.channel.send(text)
                            if i < count - 1:
                                await asyncio.sleep(delay)
                        
                        self.log_callback(f"✅ Отправлено {count}x: {prefix}")
                except Exception as e:
                    self.log_callback(f"❌ Ошибка спама: {e}")
    
    async def handle_reset(self, message, author_name):
        """Обработка команды !reset"""
        self.log_callback(f"🔄 [ПЕРЕЗАПУСК] Запрошен пользователем {author_name}")
        await message.channel.send("🔄 Перезапуск бота...")
        
        # Перезапуск через GUI с автоматическим включением
        if self.gui_instance:
            # Включаем бота если он выключен
            if not self.gui_instance.bot_enabled:
                self.gui_instance.bot_enabled = True
                self.gui_instance.enable_btn.config(text="✅ Вкл", bg="#4CAF50")
                self.gui_instance.update_status()
                self.gui_instance.log("Бот автоматически включен после команды !reset")
            
            # Перезапускаем бота
            self.gui_instance.log("🔄 Перезапуск бота по команде из чата...")
            self.gui_instance.root.after(0, self.gui_instance.restart_bot)
    
    async def send_channel_message(self, channel_name, message):
        """Метод для отправки сообщений в канал"""
        channel = self.get_channel(channel_name)
        if channel:
            await channel.send(message)


def main():
    root = Tk()
    app = BotGUI(root)
    root.mainloop()


if __name__ == "__main__":
    # Создаем ярлык для автозапуска
    if len(sys.argv) > 1 and sys.argv[1] == "--create-shortcut" and WINDOWS:
        try:
            import winshell
            from win32com.client import Dispatch
            
            desktop = winshell.desktop()
            path = os.path.join(desktop, "Twitch Bot.lnk")
            
            shell = Dispatch('WScript.Shell')
            shortcut = shell.CreateShortCut(path)
            shortcut.Targetpath = sys.executable
            shortcut.Arguments = f'"{os.path.abspath(__file__)}" --minimized'
            shortcut.WorkingDirectory = os.path.dirname(os.path.abspath(__file__))
            shortcut.IconLocation = sys.executable
            shortcut.save()
            
            print(f"Ярлык создан: {path}")
        except:
            print("Не удалось создать ярлык")
    
    main()