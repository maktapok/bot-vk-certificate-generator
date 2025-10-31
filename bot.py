import signal
import sys
import os
import json
import tempfile
from datetime import datetime
from PIL import Image, ImageDraw, ImageFont
from psd_tools import PSDImage
import vk_api
from vk_api.bot_longpoll import VkBotLongPoll, VkBotEventType
from dotenv import load_dotenv

load_dotenv()

class CertificateGenerator:
    def __init__(self):
        self.template_path = "template.psd"
        self.fonts = {
            'name': "fonts/Miss Katherine Cyrillic.ttf",
            'main_black': "fonts/Montserrat-Black.ttf",
            'acogessic': "fonts/acogessic.ttf"
        }
        
    def auto_font_size(self, draw, text, font_path, max_width, max_height, start_size=120, min_size=40):
        """Автоподбор размера шрифта чтобы текст влезал"""
        for size in range(start_size, min_size-1, -2):
            font = ImageFont.truetype(font_path, size)
            bbox = draw.textbbox((0, 0), text, font=font)
            text_width = bbox[2] - bbox[0]
            text_height = bbox[3] - bbox[1]
            
            if text_width <= max_width and text_height <= max_height:
                return font, text_width, text_height
        return ImageFont.truetype(font_path, min_size), 0, 0
        
    def generate_certificate(self, student_data, common_date, common_year):
        """Генерация одной грамоты"""
        try:
            # Открываем PSD шаблон (3508x4961)
            psd = PSDImage.open(self.template_path)
            image = psd.composite()
            draw = ImageDraw.Draw(image)
            
            # Цвет текста #d8d8d8 в RGB
            text_color = (216, 216, 216)
            
            # Коэффициент преобразования pt в px
            PT_TO_PX = 4.0
            
            # --- ИМЯ И ФАМИЛИЯ (оригинальный размер ~180pt) ---
            full_name = f"{student_data['first_name']} {student_data['last_name']}"
            
            # Начинаем с большого размера и уменьшаем пока не влезет
            name_font_size = int(180 * PT_TO_PX)  # ~720px - начинаем с очень крупного
            name_font = ImageFont.truetype(self.fonts['name'], name_font_size)
            name_bbox = draw.textbbox((0, 0), full_name, font=name_font)
            name_width = name_bbox[2] - name_bbox[0]
            
            # Уменьшаем шрифт пока текст не влезет в ширину 1942px
            while name_width > 1942 and name_font_size > 100:  # Минимум 100px
                name_font_size -= 10
                name_font = ImageFont.truetype(self.fonts['name'], name_font_size)
                name_bbox = draw.textbbox((0, 0), full_name, font=name_font)
                name_width = name_bbox[2] - name_bbox[0]
            
            name_x = 1782 - name_width // 2
            name_y = 2322 - (name_bbox[3] - name_bbox[1]) // 2
            draw.text((name_x, name_y), full_name, font=name_font, fill=text_color)
            print(f"Имя: '{full_name}', шрифт {name_font_size}px, ширина {name_width}px")
            
            # --- ОСНОВНОЙ ТЕКСТ (оригинальный размер ~24pt) ---
            status = "УЧЕНИК" if student_data['gender'] == 'male' else "УЧЕНИЦА"
            
            # Разбиваем на строки как в оригинале - ВСЕ В ЛАПСЛОКОМ
            lines = [
                f"{status} {student_data['course']} КУРСА",
                f"ФАКУЛЬТЕТА {student_data['faculty'].upper()}",
                "за победу в номинации", 
                f"\"{student_data['nomination'].upper()}\""
            ]
            
            main_font_size = int(24 * PT_TO_PX)  # ~96px
            main_font = ImageFont.truetype(self.fonts['main_black'], main_font_size)
            
            # Вычисляем общую высоту текста
            total_height = 0
            line_heights = []
            line_widths = []
            
            for line in lines:
                line_bbox = draw.textbbox((0, 0), line, font=main_font)
                line_height = line_bbox[3] - line_bbox[1]
                line_width = line_bbox[2] - line_bbox[0]
                line_heights.append(line_height)
                line_widths.append(line_width)
                total_height += line_height
            
            # Проверяем, влезает ли самый широкий текст
            max_line_width = max(line_widths)
            if max_line_width > 1764:
                # Уменьшаем шрифт если не влезает
                scale_factor = 1764 / max_line_width
                main_font_size = int(main_font_size * scale_factor)
                main_font = ImageFont.truetype(self.fonts['main_black'], main_font_size)
                print(f"Уменьшен шрифт основного текста до {main_font_size}px")
            
            # Пересчитываем высоты с новым шрифтом
            line_heights = []
            for line in lines:
                line_bbox = draw.textbbox((0, 0), line, font=main_font)
                line_heights.append(line_bbox[3] - line_bbox[1])
            
            # Начинаем рисовать с верха области "Инфа"
            start_y = 2875  # Верх области "Инфа"
            
            for i, line in enumerate(lines):
                line_bbox = draw.textbbox((0, 0), line, font=main_font)
                line_width = line_bbox[2] - line_bbox[0]
                line_x = 1754 - line_width // 2  # Центр области "Инфа"
                line_y = start_y
                
                draw.text((line_x, line_y), line, font=main_font, fill=text_color)
                start_y += line_heights[i] + int(10 * PT_TO_PX)  # Межстрочный интервал
            
            print(f"Основной текст: шрифт {main_font_size}px")
            
            # --- ДАТА И ГОД (оригинальный размер ~36pt) ---
            date_font_size = int(36 * PT_TO_PX)  # ~144px
            date_font = ImageFont.truetype(self.fonts['acogessic'], date_font_size)
            
            # Дата
            date_bbox = draw.textbbox((0, 0), common_date, font=date_font)
            date_width = date_bbox[2] - date_bbox[0]
            date_height = date_bbox[3] - date_bbox[1]
            date_x = 1027 - date_width // 2
            date_y = 3721 - date_height // 2
            draw.text((date_x, date_y), common_date, font=date_font, fill=text_color)
            
            # Год
            year_bbox = draw.textbbox((0, 0), common_year, font=date_font)
            year_width = year_bbox[2] - year_bbox[0]
            year_height = year_bbox[3] - year_bbox[1]
            year_x = 2496 - year_width // 2
            year_y = 3704 - year_height // 2
            draw.text((year_x, year_y), common_year, font=date_font, fill=text_color)
            
            print(f"Дата/год: шрифт {date_font_size}px")
            
            return image
            
        except Exception as e:
            print(f"Ошибка генерации грамоты для {student_data['first_name']}: {e}")
            import traceback
            traceback.print_exc()
            return None

    def generate_batch(self, students_list, common_date, common_year):
        """Генерация пачки грамот"""
        output_files = []
        os.makedirs('output', exist_ok=True)
        
        for i, student in enumerate(students_list):
            cert_image = self.generate_certificate(student, common_date, common_year)
            if cert_image:
                filename = f"output/cert_{i}_{student['first_name']}_{student['last_name']}.png"
                cert_image.save(filename)
                output_files.append(filename)
                
                # Склоняем для вывода в консоль
                current_count = i + 1
                if current_count == 1:
                    count_text = "1 грамоты"
                elif 2 <= current_count <= 4:
                    count_text = f"{current_count} грамоты"
                else:
                    count_text = f"{current_count} грамот"
                
                print(f"Создана {count_text}: {filename}")
        
        return output_files

class VKBot:
    def __init__(self, token, group_id):
        self.vk_session = vk_api.VkApi(token=token)
        self.longpoll = VkBotLongPoll(self.vk_session, group_id)
        self.vk = self.vk_session.get_api()
        self.generator = CertificateGenerator()
        self.running = True
        
        # Обработка сигналов для graceful shutdown
        signal.signal(signal.SIGINT, self.signal_handler)
        signal.signal(signal.SIGTERM, self.signal_handler)
    
    def signal_handler(self, signum, frame):
        """Обработчик сигналов для graceful shutdown"""
        print(f"\nПолучен сигнал {signum}. Завершаем работу...")
        self.running = False
        sys.exit(0)
    
    def send_message(self, user_id, message, attachment=None):
        """Отправка сообщения пользователю"""
        try:
            params = {
                'user_id': user_id,
                'message': message,
                'random_id': 0
            }
            if attachment:
                params['attachment'] = attachment
                
            self.vk.messages.send(**params)
            return True
        except Exception as e:
            print(f"Ошибка отправки сообщения: {e}")
            return False
    
    def upload_photos(self, photo_paths):
        """Загрузка фото на сервер VK с разбивкой на группы по 10"""
        try:
            upload_url = self.vk.photos.getMessagesUploadServer()['upload_url']
            all_attachments = []
            
            # Разбиваем на группы по 10 фото
            for i in range(0, len(photo_paths), 10):
                chunk = photo_paths[i:i+10]
                chunk_attachments = []
                
                for photo_path in chunk:
                    with open(photo_path, 'rb') as photo_file:
                        files = {'photo': photo_file}
                        response = self.vk_session.http.post(upload_url, files=files).json()
                        
                    save_result = self.vk.photos.saveMessagesPhoto(
                        photo=response['photo'],
                        server=response['server'],
                        hash=response['hash']
                    )[0]
                    
                    chunk_attachments.append(f"photo{save_result['owner_id']}_{save_result['id']}")
                
                all_attachments.append(chunk_attachments)
                
            return all_attachments
        except Exception as e:
            print(f"Ошибка загрузки фото: {e}")
            return []
    def parse_student_line(self, line):
        """Парсинг одной строки с данными студента в разных форматах"""
        try:
            # Определяем факультет по эмодзи
            faculty = ""  # значение по умолчанию
            
            if line.startswith('🦁'):
                faculty = "Гриффиндор"
                cleaned_line = line[1:].strip()  # Убираем эмодзи льва
            elif line.startswith('🐍'):
                faculty = "Слизерин"
                cleaned_line = line[1:].strip()  # Убираем эмодзи змеи
            elif line.startswith('🦅'):
                faculty = "Когтевран"
                cleaned_line = line[1:].strip()  # Убираем эмодзи орла
            elif line.startswith('🦡'):
                faculty = "Пуффендуй"
                cleaned_line = line[1:].strip()  # Убираем эмодзи барсука
            else:
                cleaned_line = line.lstrip('🔹•➡️ ')  # Убираем другие служебные символы
            
            # Формат 1: "Вестер Рэйлисс, ж, 1 курс — Вестер руки-книжица"
            # Формат 2: "Вестер Рэйлисс, ж, 1, Гриффиндор, Вестер руки-книжица" 
            # Формат 3: "Вестер Рэйлисс ж 1 Гриффиндор Вестер руки-книжица" (через пробелы)
            
            # Сначала пробуем разделить по запятым
            if ',' in cleaned_line:
                parts = [part.strip() for part in cleaned_line.split(',')]
            else:
                # Если запятых нет, разделяем по пробелам
                parts = cleaned_line.split()
            
            if len(parts) < 3:
                return None
                
            # Извлекаем имя и фамилию из первой части
            name_parts = parts[0].split()
            if len(name_parts) < 2:
                return None
                
            first_name = name_parts[0]
            last_name = name_parts[1]
            
            # Определяем пол
            gender_str = parts[1].lower()
            gender = "female" if gender_str in ['ж', 'жен', 'female', 'f'] else "male"
            
            # Ищем курс (может быть с словом "курс" или без)
            course_str = parts[2].lower()
            course = 1  # значение по умолчанию
            
            if 'курс' in course_str:
                # Извлекаем цифру из "1 курс"
                import re
                numbers = re.findall(r'\d+', course_str)
                if numbers:
                    course = int(numbers[0])
            else:
                # Пробуем преобразовать в число
                try:
                    course = int(course_str)
                except ValueError:
                    pass
            
            # Ищем номинацию
            nomination = ""
            
            # Если формат с факультетом в тексте (минимум 5 частей при разделении запятыми)
            if len(parts) >= 5:
                # parts[3] может быть факультет, но мы уже определили по эмодзи
                nomination = ' '.join(parts[4:])
            # Если формат без факультета в тексте (минимум 4 частей при разделении запятыми)
            elif len(parts) >= 4:
                nomination = ' '.join(parts[3:])
            # Если разделение через пробелы
            elif len(parts) >= 5 and ' ' in cleaned_line and ',' not in cleaned_line:
                # parts[3] может быть факультет, но мы уже определили по эмодзи
                nomination = ' '.join(parts[4:])
            else:
                # Если формат минимальный, ищем номинацию после разделителя
                if '—' in cleaned_line:
                    nomination = cleaned_line.split('—', 1)[1].strip()
                elif '-' in cleaned_line:
                    nomination = cleaned_line.split('-', 1)[1].strip()
                else:
                    nomination = ' '.join(parts[3:]) if len(parts) > 3 else "Номинация не указана"
            
            # Если номинация пустая, устанавливаем значение по умолчанию
            if not nomination:
                nomination = "Номинация не указана"
            
            student = {
                'first_name': first_name,
                'last_name': last_name,
                'gender': gender,
                'course': course,
                'faculty': faculty,  # Используем факультет из эмодзи
                'nomination': nomination
            }
            
            return student
            
        except Exception as e:
            print(f"Ошибка парсинга строки '{line}': {e}")
            return None

    def parse_students_data(self, text):
        """Парсинг данных студентов из текста с поддержкой нескольких форматов"""
        try:
            # Ищем JSON данные в сообщении
            json_start = text.find('[')
            json_end = text.rfind(']') + 1
            
            if json_start != -1 and json_end != 0:
                json_data = text[json_start:json_end]
                data = json.loads(json_data)
                if isinstance(data, list):
                    print(f"Найден JSON с {len(data)} студентами")
                    return data
            
            # Если JSON не найден, ищем структурированный текст
            lines = text.strip().split('\n')
            students = []
            
            for line in lines:
                line = line.strip()
                # Пропускаем служебные строки
                if any(line.startswith(prefix) for prefix in ['!сгенерировать', 'Дата:', 'Год:']):
                    continue
                    
                # Пропускаем пустые строки
                if not line:
                    continue
                    
                student_data = self.parse_student_line(line)
                if student_data:
                    students.append(student_data)
                    print(f"Распознан студент: {student_data['first_name']} {student_data['last_name']}")
            
            if students:
                print(f"Распознано {len(students)} студентов из текста")
                return students
                
        except Exception as e:
            print(f"Ошибка парсинга данных: {e}")
            import traceback
            traceback.print_exc()
        
        print("Не удалось распознать данные студентов")
        return []
            
    def is_user_admin(self, user_id):
        """Проверяет, является ли пользователь администратором или редактором группы"""
        try:
            # Получаем список руководителей группы
            managers = self.vk.groups.getMembers(
                group_id=GROUP_ID,
                filter='managers',
                fields='role'
            )
            
            # Проверяем есть ли пользователь среди руководителей
            for manager in managers.get('items', []):
                if manager.get('id') == user_id:
                    # Проверяем уровень прав
                    role = manager.get('role')
                    if role in ['admin', 'moderator', 'editor', 'administrator', 'creator', 'owner']:
                        print(f"Пользователь {user_id} имеет права: {role}")
                        return True
                    else:
                        print(f"Пользователь {user_id} найден, но роль '{role}' недостаточна")
            
            print(f"Пользователь {user_id} не найден среди руководителей")
            return False
            
        except Exception as e:
            print(f"Ошибка проверки прав пользователя {user_id}: {e}")
            # В случае ошибки разрешаем доступ для отладки
            return False

    def handle_message(self, event):
        """Обработка входящих сообщений"""
        try:
            user_id = event.object.message['from_id']
            text = event.object.message.get('text', '').strip()
            
            # Проверяем права доступа для команды генерации
            if text.lower().startswith('!сгенерировать'):
                if not self.is_user_admin(user_id):
                    self.send_message(user_id, "❌ У вас нет прав для использования этой команды. Только администраторы и редакторы сообщества могут генерировать грамоты.")
                    return
                
                print("Начинаем генерацию грамот...")
                
                # Парсим дату и год
                lines = text.split('\n')
                common_date = None
                common_year = None
                
                for line in lines:
                    if line.startswith('Дата:'):
                        common_date = line.split(':', 1)[1].strip()
                    elif line.startswith('Год:'):
                        common_year = line.split(':', 1)[1].strip()
                
                # Проверяем что дата и год указаны
                if not common_date or not common_year:
                    self.send_message(user_id, 
                        "❌ Укажите дату и год:\n"
                        "Дата: ДД.ММ.ГГ\nГод: ЧИСЛО\n\n"
                        "📋 Форматы ввода студентов:\n"
                        "🦁 Имя Фамилия, ж, 5 курс — Номинация\n"
                        "Имя Фамилия, м, 7, Слизерин, Номинация"
                    )
                    return
                
                # Парсим данные студентов
                students_list = self.parse_students_data(text)
                
                if not students_list:
                    self.send_message(user_id, "❌ Не удалось распознать данные студентов. Проверьте формат.")
                    return
                
                # Проверяем количество студентов
                if len(students_list) > 100:
                    self.send_message(user_id, "❌ Слишком много студентов для обработки. Максимум 100.")
                    return
                
                # Склоняем слово "грамота" в зависимости от количества
                count = len(students_list)
                if count == 1:
                    count_text = "1 грамоты"  # родительный падеж единственного числа
                elif 2 <= count <= 4:
                    count_text = f"{count} грамот"  # родительный падеж множественного числа
                else:
                    count_text = f"{count} грамот"  # родительный падеж множественного числа
                
                self.send_message(user_id, f"Начинаю генерацию {count_text}...")
                
                # Генерируем грамоты
                output_files = self.generator.generate_batch(students_list, common_date, common_year)
                
                if output_files:
                    # Склоняем для результата
                    result_count = len(output_files)
                    if result_count == 1:
                        result_text = "1 грамота"  # именительный падеж
                        created_text = "Создана"   # женский род для "грамота"
                    elif 2 <= result_count <= 4:
                        result_text = f"{result_count} грамоты"  # именительный падеж
                        created_text = "Созданы"   # множественное число
                    else:
                        result_text = f"{result_count} грамот"  # именительный падеж
                        created_text = "Создано"   # средний род для множественного числа
                    
                    # Загружаем и отправляем фото
                    attachments_groups = self.upload_photos(output_files)
                    if attachments_groups:
                        # Отправляем каждую группу отдельным сообщением
                        for i, attachments in enumerate(attachments_groups):
                            if i == 0:
                                # Первое сообщение с основным текстом
                                self.send_message(user_id, f"✅ {created_text} {result_text} (часть {i+1}/{len(attachments_groups)}):", ','.join(attachments))
                            else:
                                # Последующие сообщения только с вложениями
                                self.send_message(user_id, f"Продолжение (часть {i+1}/{len(attachments_groups)}):", ','.join(attachments))
                        # Финальное сообщение
                        if result_count == 1:
                            final_text = "1 грамота успешно сгенерирована и отправлена!"
                        elif 2 <= result_count <= 4:
                            final_text = f"{result_count} грамоты успешно сгенерированы и отправлены!"
                        else:
                            final_text = f"{result_count} грамот успешно сгенерировано и отправлено!"

                        self.send_message(user_id, f"✅ {final_text}")                        
                    else:
                        self.send_message(user_id, "❌ Ошибка при загрузке грамот в ВК")
                    
                    # Удаляем временные файлы
                    for file in output_files:
                        try:
                            os.remove(file)
                        except:
                            pass
                    print("Генерация завершена успешно!")
                else:
                    self.send_message(user_id, "❌ Ошибка при генерации грамот")
                    print("Ошибка при генерации грамот")
        
        except Exception as e:
            print(f"Ошибка обработки сообщения: {e}")
            import traceback
            traceback.print_exc()
            try:
                self.send_message(event.object.message['from_id'], "❌ Произошла ошибка при обработке запроса")
            except:
                pass
    
    def run(self):
        """Запуск бота"""
        print("Бот запущен...")
        print("Для остановки нажмите Ctrl+C")
        
        while self.running:
            try:
                for event in self.longpoll.listen():
                    if not self.running:
                        break
                    if event.type == VkBotEventType.MESSAGE_NEW:
                        self.handle_message(event)
            except KeyboardInterrupt:
                print("\nЗавершение работы по команде пользователя...")
                self.running = False
                break
            except Exception as e:
                print(f"Ошибка в основном цикле: {e}")
                continue
        
        print("Бот остановлен.")

# Запуск бота
if __name__ == "__main__":
    TOKEN = os.getenv('VK_TOKEN')
    GROUP_ID = os.getenv('VK_GROUP_ID')
    
    if not TOKEN or not GROUP_ID:
        print("VK_TOKEN и VK_GROUP_ID не настроены. Запустите с настройками VK для работы бота.")
    else:
        bot = VKBot(TOKEN, GROUP_ID)
        bot.run()